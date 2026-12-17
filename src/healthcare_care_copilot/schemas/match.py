from uuid import UUID

from pydantic import BaseModel, Field

from healthcare_care_copilot.domain.care_request import CareRequest, MatchPreference


class MatchRequest(CareRequest):
  pass


class RankedProvider(BaseModel):
    rank: int
    provider_id: str
    full_name: str
    specialty_primary: str
    consult_fee_inr: float
    distance_km: float
    in_network: bool
    scores: dict[str, float]
    why: str
    citations: list[str]


class RankedFacility(BaseModel):
    rank: int
    facility_id: str
    name: str
    facility_type: str
    package_min_inr: float | None = None
    package_max_inr: float | None = None
    distance_km: float
    in_network: bool
    scores: dict[str, float]
    why: str
    citations: list[str]


class MatchResponse(BaseModel):
    match_id: UUID
    status: str
    safety_label: str
    predicted_specialty: str
    specialty_confidence: float
    constraints: dict
    providers: list[RankedProvider]
    facilities: list[RankedFacility]
    proposal_id: UUID | None = None
    proposal_markdown_path: str | None = None
    relax_suggested: dict | None = None
    disclaimer: str = (
        "Care navigation only — not a medical diagnosis. Fees are estimates; confirm at billing."
    )
    data_snapshot_id: str