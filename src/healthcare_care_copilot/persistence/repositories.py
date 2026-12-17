import json

from healthcare_care_copilot.persistence.db import get_session_factory, init_db
from healthcare_care_copilot.persistence.models import (
    AuditEventModel,
    CareRequestModel,
    FeedbackModel,
    MatchResultModel,
    ProposalModel,
)
from healthcare_care_copilot.schemas.match import MatchResponse


def ensure_db():
    init_db()


def save_match_result(match: MatchResponse, care_request_id: str | None = None) -> None:
    ensure_db()
    factory = get_session_factory()
    with factory() as session:
        row = MatchResultModel(
            match_id=str(match.match_id),
            care_request_id=care_request_id,
            result_json=match.model_dump_json(),
        )
        session.add(row)
        session.commit()


def save_care_request(complaint_text: str, pincode: str, payload: dict) -> str:
    ensure_db()
    factory = get_session_factory()
    with factory() as session:
        row = CareRequestModel(
            complaint_text=complaint_text,
            pincode=pincode,
            status="submitted",
            payload_json=json.dumps(payload),
        )
        session.add(row)
        session.commit()
        return row.care_request_id


def save_proposal_record(proposal_id: str, match_id: str, md_path: str, pdf_path: str | None) -> None:
    ensure_db()
    factory = get_session_factory()
    with factory() as session:
        session.add(
            ProposalModel(
                proposal_id=proposal_id,
                match_id=match_id,
                markdown_path=md_path,
                pdf_path=pdf_path,
                status="draft",
            )
        )
        session.commit()


def approve_proposal(proposal_id: str, approved_by: str = "coordinator") -> bool:
    ensure_db()
    from datetime import datetime

    factory = get_session_factory()
    with factory() as session:
        row = session.get(ProposalModel, proposal_id)
        if not row:
            return False
        row.status = "approved"
        row.approved_by = approved_by
        row.approved_at = datetime.utcnow()
        session.add(
            AuditEventModel(
                entity_type="proposal",
                entity_id=proposal_id,
                event_type="approved",
                payload_json=json.dumps({"approved_by": approved_by}),
            )
        )
        session.commit()
        return True


def add_feedback(match_id: str, accepted_rank: int | None, comment: str | None) -> str:
    ensure_db()
    factory = get_session_factory()
    with factory() as session:
        row = FeedbackModel(match_id=match_id, accepted_rank=accepted_rank, comment=comment)
        session.add(row)
        session.commit()
        return row.feedback_id


def get_match_json(match_id: str) -> dict | None:
    ensure_db()
    factory = get_session_factory()
    with factory() as session:
        row = session.get(MatchResultModel, match_id)
        if not row:
            return None
        return json.loads(row.result_json)