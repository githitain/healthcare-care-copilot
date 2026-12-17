from pydantic import BaseModel, Field

from fastapi import APIRouter

from healthcare_care_copilot.persistence.repositories import add_feedback

router = APIRouter(prefix="/feedback", tags=["feedback"])


class FeedbackBody(BaseModel):
    match_id: str
    accepted_rank: int | None = Field(default=None, ge=1)
    comment: str | None = None


@router.post("")
def post_feedback(body: FeedbackBody):
    fid = add_feedback(body.match_id, body.accepted_rank, body.comment)
    return {"feedback_id": fid}