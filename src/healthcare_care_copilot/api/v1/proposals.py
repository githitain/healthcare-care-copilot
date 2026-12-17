from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse

from healthcare_care_copilot.core.settings import get_settings
from healthcare_care_copilot.persistence.repositories import approve_proposal

router = APIRouter(prefix="/proposals", tags=["proposals"])


@router.get("/{proposal_id}/markdown", response_class=PlainTextResponse)
def get_proposal_markdown(proposal_id: str):
    path = get_settings().proposals_dir / f"{proposal_id}.md"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Proposal not found")
    return PlainTextResponse(path.read_text(encoding="utf-8"), media_type="text/markdown")


@router.get("/{proposal_id}/pdf")
def get_proposal_pdf(proposal_id: str):
    path = get_settings().proposals_dir / f"{proposal_id}.pdf"
    if not path.exists():
        raise HTTPException(status_code=404, detail="PDF not found")
    return FileResponse(path, media_type="application/pdf", filename=f"{proposal_id}.pdf")


@router.post("/{proposal_id}/approve")
def approve_proposal_endpoint(proposal_id: str, approved_by: str = "coordinator"):
    if not approve_proposal(proposal_id, approved_by=approved_by):
        raise HTTPException(status_code=404, detail="Proposal not found")
    return {"proposal_id": proposal_id, "status": "approved"}