import structlog

from healthcare_care_copilot.core.settings import get_settings
from healthcare_care_copilot.documents.classify import classify_document
from healthcare_care_copilot.documents.ocr.tesseract import extract_image_text
from healthcare_care_copilot.documents.pdf_digital import extract_pdf_text
from healthcare_care_copilot.hf.pii_detector import redact_pii
from healthcare_care_copilot.hf.referral_ner import extract_referral_entities
from healthcare_care_copilot.schemas.documents import DocumentJobStatus, ExtractionResult
from healthcare_care_copilot.validate.extraction_rules import build_extraction_result, needs_hitl_review

log = structlog.get_logger(__name__)


def process_document_bytes(
    file_bytes: bytes,
    content_type: str,
    filename: str,
) -> tuple[str, ExtractionResult, DocumentJobStatus]:
    """Extract text, entities, and final job status."""
    settings = get_settings()
    ocr_cfg = settings.load_yaml("ocr.yaml")
    doc_type = classify_document(content_type, filename)
    raw_text = ""

    try:
        if doc_type == "referral_pdf":
            raw_text = extract_pdf_text(file_bytes)
        elif doc_type == "referral_scan":
            lang = str(ocr_cfg.get("tesseract_langs", "eng"))
            raw_text = extract_image_text(file_bytes, lang=lang)
        else:
            raise ValueError(f"Unsupported document type: {content_type} ({filename})")
    except Exception as exc:
        log.warning("document_extract_failed", error=str(exc), filename=filename)
        empty = ExtractionResult(document_type=doc_type, text="", overall_confidence=0.0)
        return "", empty, DocumentJobStatus.FAILED

    redacted = redact_pii(raw_text)
    entities = [
        {"label": e.label, "text": e.text} for e in extract_referral_entities(redacted)
    ]
    extraction = build_extraction_result(raw_text, redacted, entities)
    status = (
        DocumentJobStatus.NEEDS_REVIEW
        if needs_hitl_review(extraction)
        else DocumentJobStatus.COMPLETED
    )
    min_chars = int(ocr_cfg.get("min_text_chars_for_success", 20))
    if len(redacted) < min_chars:
        status = DocumentJobStatus.NEEDS_REVIEW
    return redacted, extraction, status


def run_document_pipeline(job_id: str) -> None:
    from healthcare_care_copilot.persistence import document_jobs as job_repo

    job = job_repo.get_document_job(job_id)
    if not job:
        return
    job_repo.update_job_status(job_id, DocumentJobStatus.PROCESSING)
    store = job_repo.get_blob_store_for_job()
    try:
        data = store.get_bytes(job.storage_key)
        text, extraction, status = process_document_bytes(
            data,
            job.content_type,
            job.filename,
        )
        job_repo.complete_job(job_id, text, extraction, status)
    except Exception as exc:
        log.exception("document_pipeline_failed", job_id=job_id)
        job_repo.fail_job(job_id, str(exc))