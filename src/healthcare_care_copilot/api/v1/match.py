from fastapi import APIRouter, HTTPException

from healthcare_care_copilot.schemas.match import MatchRequest, MatchResponse
from healthcare_care_copilot.services.match_service import MatchService

router = APIRouter(prefix="/match", tags=["match"])
_service = MatchService()


@router.post("", response_model=MatchResponse)
def create_match(body: MatchRequest) -> MatchResponse:
    if body.budget_consult_max_inr < body.budget_consult_min_inr:
        raise HTTPException(status_code=400, detail="budget_consult_max must be >= min")
    return _service.create_match(body)

