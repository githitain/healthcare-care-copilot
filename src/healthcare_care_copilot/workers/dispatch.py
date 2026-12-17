from healthcare_care_copilot.core.settings import get_settings
from healthcare_care_copilot.documents.pipeline import run_document_pipeline


def dispatch_document_pipeline(job_id: str) -> bool:
    """Return True if dispatched async (Celery), False if ran synchronously."""
    settings = get_settings()
    if settings.use_async_documents and settings.redis_url:
        try:
            from healthcare_care_copilot.workers.tasks import process_document_job

            process_document_job.delay(job_id)
            return True
        except Exception:
            pass
    run_document_pipeline(job_id)
    return False