from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class DocumentJobStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    NEEDS_REVIEW = "needs_review"
    FAILED = "failed"


class FieldExtraction(BaseModel):
    name: str
    value: str
    confidence: float = Field(ge=0.0, le=1.0)
    source: str = "rule"


class ExtractionResult(BaseModel):
    document_type: str = "referral"
    text: str = ""
    fields: list[FieldExtraction] = Field(default_factory=list)
    entities: list[dict] = Field(default_factory=list)
    overall_confidence: float = 0.0


class DocumentJobCreateResponse(BaseModel):
    job_id: str
    status: DocumentJobStatus
    async_mode: bool = False


class DocumentJobResponse(BaseModel):
    job_id: str
    status: DocumentJobStatus
    filename: str
    content_type: str
    created_at: datetime | None = None
    extracted_text: str | None = None
    extraction: ExtractionResult | None = None
    care_request_id: str | None = None
    error_message: str | None = None