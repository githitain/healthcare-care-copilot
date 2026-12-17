from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from healthcare_care_copilot.agents.graph_care_match import run_care_graph
from healthcare_care_copilot.core.settings import get_settings
from healthcare_care_copilot.documents.merge_to_request import merge_extraction_into_complaint
from healthcare_care_copilot.persistence import document_jobs as job_repo
from healthcare_care_copilot.persistence.repositories import save_care_request
from healthcare_care_copilot.schemas.documents import (
    DocumentJobCreateResponse,
    DocumentJobResponse,
    DocumentJobStatus,
    ExtractionResult,
)
from healthcare_care_copilot.schemas.match import MatchRequest
from healthcare_care_copilot.storage.blob_store import get_blob_store
from healthcare_care_copilot.storage.keys import raw_object_key
from healthcare_care_copilot.workers.dispatch import dispatch_document_pipeline

router = APIRouter(prefix="/documents", tags=["documents"])


def _validate_upload(content_type: str, size: int) -> None:
    settings = get_settings()
    docs_cfg = settings.load_yaml("documents.yaml")
    allowed = set(docs_cfg.get("allowed_content_types") or [])
    max_bytes = int(docs_cfg.get("max_upload_bytes", 10_485_760))
    if content_type not in allowed:
        raise HTTPException(status_code=415, detail=f"Unsupported content type: {content_type}")
    if size > max_bytes:
        raise HTTPException(status_code=413, detail="File too large")


@router.post("", response_model=DocumentJobCreateResponse)
async def upload_document(
    file: UploadFile = File(...),
    async_process: bool = Form(False),
):
    raw = await file.read()
    content_type = file.content_type or "application/octet-stream"
    filename = file.filename or "upload.bin"
    _validate_upload(content_type, len(raw))

    key = raw_object_key(filename)
    store = get_blob_store()
    uri = store.put_bytes(key, raw, content_type)
    job_id = job_repo.create_document_job(filename, content_type, key, uri)

    settings = get_settings()
    use_async = async_process or settings.use_async_documents
    if use_async and dispatch_document_pipeline(job_id):
        return DocumentJobCreateResponse(
            job_id=job_id,
            status=DocumentJobStatus.PENDING,
            async_mode=True,
        )

    dispatch_document_pipeline(job_id)
    row = job_repo.get_document_job(job_id)
    status = DocumentJobStatus(row.status) if row else DocumentJobStatus.COMPLETED
    return DocumentJobCreateResponse(job_id=job_id, status=status, async_mode=False)


@router.get("/{job_id}", response_model=DocumentJobResponse)
def get_document(job_id: str):
    row = job_repo.get_document_job(job_id)
    if not row:
        raise HTTPException(status_code=404, detail="Document job not found")
    return job_repo.job_to_response(row)


@router.post("/{job_id}/process", response_model=DocumentJobResponse)
def reprocess_document(job_id: str):
    row = job_repo.get_document_job(job_id)
    if not row:
        raise HTTPException(status_code=404, detail="Document job not found")
    dispatch_document_pipeline(job_id)
    row = job_repo.get_document_job(job_id)
    return job_repo.job_to_response(row)


@router.post("/{job_id}/review")
def review_document(
    job_id: str,
    corrected_text: str | None = None,
    approve: bool = True,
):
    ok = job_repo.patch_extraction(job_id, corrected_text, approve)
    if not ok:
        raise HTTPException(status_code=404, detail="Document job not found")
    row = job_repo.get_document_job(job_id)
    return job_repo.job_to_response(row)


@router.post("/{job_id}/submit-care-request")
def submit_care_request_from_document(
    job_id: str,
    complaint_text: str = Form(...),
    pincode: str = Form(...),
    max_radius_km: float = Form(15.0),
    budget_consult_min_inr: float = Form(0),
    budget_consult_max_inr: float = Form(1000),
    insurer_code: str | None = Form(None),
    preference: str = Form("balanced"),
    relax_consent: bool = Form(False),
):
    row = job_repo.get_document_job(job_id)
    if not row:
        raise HTTPException(status_code=404, detail="Document job not found")
    if row.status == DocumentJobStatus.FAILED.value:
        raise HTTPException(status_code=422, detail=row.error_message or "Extraction failed")
    if row.status == DocumentJobStatus.PENDING.value:
        dispatch_document_pipeline(job_id)
        row = job_repo.get_document_job(job_id)

    extraction = (
        ExtractionResult.model_validate_json(row.extraction_json)
        if row.extraction_json
        else ExtractionResult()
    )
    merged_complaint = merge_extraction_into_complaint(complaint_text, extraction)
    payload = {
        "complaint_text": merged_complaint,
        "pincode": pincode,
        "max_radius_km": max_radius_km,
        "budget_consult_min_inr": budget_consult_min_inr,
        "budget_consult_max_inr": budget_consult_max_inr,
        "insurer_code": insurer_code,
        "preference": preference,
        "relax_consent": relax_consent,
        "referral_text": extraction.text,
        "document_job_id": job_id,
    }
    care_request_id = save_care_request(merged_complaint, pincode, payload)
    job_repo.link_care_request(job_id, care_request_id)
    req = MatchRequest(
        complaint_text=merged_complaint,
        pincode=pincode,
        max_radius_km=max_radius_km,
        budget_consult_min_inr=budget_consult_min_inr,
        budget_consult_max_inr=budget_consult_max_inr,
        insurer_code=insurer_code,
        preference=preference,
        relax_consent=relax_consent,
    )
    graph_out = run_care_graph(req, care_request_id=care_request_id)
    return {
        "care_request_id": care_request_id,
        "document_job_id": job_id,
        "document_status": row.status,
        "graph": graph_out,
    }