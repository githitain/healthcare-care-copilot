from typing import TypedDict


class CareGraphState(TypedDict, total=False):
    care_request_id: str | None
    intake: dict
    safety_label: str
    blocked: bool
    specialty: str
    specialty_confidence: float
    referral_entities: list[dict]
    match_result: dict | None
    proposal_id: str | None
    hitl_status: str
    errors: list[str]