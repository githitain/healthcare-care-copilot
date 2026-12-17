from enum import Enum

from pydantic import BaseModel, Field


class MatchPreference(str, Enum):
    balanced = "balanced"
    cheapest = "cheapest"
    nearest = "nearest"


class CareRequest(BaseModel):
    complaint_text: str = Field(min_length=3)
    pincode: str = Field(min_length=5, max_length=6)
    max_radius_km: float = Field(gt=0, le=500)
    budget_consult_min_inr: float = Field(ge=0)
    budget_consult_max_inr: float = Field(gt=0)
    procedure_budget_max_inr: float | None = None
    insurer_code: str | None = None
    preference: MatchPreference = MatchPreference.balanced
    mode: str = "strict"
    hospital_group_id: str | None = None
    idempotency_key: str | None = None
    relax_consent: bool = False
    referral_text: str | None = None