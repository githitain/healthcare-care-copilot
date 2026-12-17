from healthcare_care_copilot.documents.pipeline import run_document_pipeline
from healthcare_care_copilot.workers.celery_app import get_celery_app

celery = get_celery_app()

if celery:

    @celery.task(name="healthcare_care_copilot.workers.tasks.process_document_job")
    def process_document_job(job_id: str) -> None:
        run_document_pipeline(job_id)