import json
from datetime import datetime

from healthcare_care_copilot.persistence.db import get_session_factory, init_db
from healthcare_care_copilot.persistence.models import DocumentJobModel
from healthcare_care_copilot.schemas.documents import (
    DocumentJobResponse,
    DocumentJobStatus,
    ExtractionResult,
)
from healthcare_care_copilot.storage.blob_store import get_blob_store


def ensure_db() -> None:
    init_db()


def create_document_job(
    filename: str,
    content_type: str,
    storage_key: str,
    storage_uri: str,
) -> str:
    ensure_db()
    factory = get_session_factory()
    with factory() as session:
        row = DocumentJobModel(
            filename=filename,
            content_type=content_type,
            storage_key=storage_key,
            storage_uri=storage_uri,
            status=DocumentJobStatus.PENDING.value,
        )
        session.add(row)
        session.commit()
        return row.job_id


def get_document_job(job_id: str) -> DocumentJobModel | None:
    ensure_db()
    factory = get_session_factory()
    with factory() as session:
        return session.get(DocumentJobModel, job_id)


def job_to_response(row: DocumentJobModel) -> DocumentJobResponse:
    extraction = None
    if row.extraction_json:
        extraction = ExtractionResult.model_validate_json(row.extraction_json)
    return DocumentJobResponse(
        job_id=row.job_id,
        status=DocumentJobStatus(row.status),
        filename=row.filename,
        content_type=row.content_type,
        created_at=row.created_at,
        extracted_text=row.extracted_text,
        extraction=extraction,
        care_request_id=row.care_request_id,
        error_message=row.error_message,
    )


def update_job_status(job_id: str, status: DocumentJobStatus) -> None:
    ensure_db()
    factory = get_session_factory()
    with factory() as session:
        row = session.get(DocumentJobModel, job_id)
        if not row:
            return
        row.status = status.value
        row.updated_at = datetime.utcnow()
        session.commit()


def complete_job(
    job_id: str,
    text: str,
    extraction: ExtractionResult,
    status: DocumentJobStatus,
) -> None:
    ensure_db()
    factory = get_session_factory()
    with factory() as session:
        row = session.get(DocumentJobModel, job_id)
        if not row:
            return
        row.extracted_text = text
        row.extraction_json = extraction.model_dump_json()
        row.status = status.value
        row.updated_at = datetime.utcnow()
        session.commit()


def fail_job(job_id: str, message: str) -> None:
    ensure_db()
    factory = get_session_factory()
    with factory() as session:
        row = session.get(DocumentJobModel, job_id)
        if not row:
            return
        row.status = DocumentJobStatus.FAILED.value
        row.error_message = message
        row.updated_at = datetime.utcnow()
        session.commit()


def link_care_request(job_id: str, care_request_id: str) -> None:
    ensure_db()
    factory = get_session_factory()
    with factory() as session:
        row = session.get(DocumentJobModel, job_id)
        if not row:
            return
        row.care_request_id = care_request_id
        row.updated_at = datetime.utcnow()
        session.commit()


def patch_extraction(job_id: str, complaint_override: str | None, approved: bool) -> bool:
    ensure_db()
    factory = get_session_factory()
    with factory() as session:
        row = session.get(DocumentJobModel, job_id)
        if not row or not row.extraction_json:
            return False
        data = json.loads(row.extraction_json)
        if complaint_override:
            data["text"] = complaint_override
            row.extracted_text = complaint_override
        row.extraction_json = json.dumps(data)
        if approved:
            row.status = DocumentJobStatus.COMPLETED.value
        row.updated_at = datetime.utcnow()
        session.commit()
        return True


def get_blob_store_for_job():
    return get_blob_store()