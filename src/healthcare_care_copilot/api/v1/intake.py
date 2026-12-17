from fastapi import APIRouter, File, Form, UploadFile

from healthcare_care_copilot.agents.graph_care_match import run_care_graph
from healthcare_care_copilot.connectors.referral_upload import extract_pdf_text
from healthcare_care_copilot.hf.pii_detector import redact_pii
from healthcare_care_copilot.persistence.repositories import save_care_request
from healthcare_care_copilot.schemas.match import MatchRequest

router = APIRouter(prefix="/care-requests", tags=["intake"])


@router.post("")
async def create_care_request(
    complaint_text: str = Form(...),
    pincode: str = Form(...),
    max_radius_km: float = Form(15.0),
    budget_consult_min_inr: float = Form(0),
    budget_consult_max_inr: float = Form(1000),
    insurer_code: str | None = Form(None),
    preference: str = Form("balanced"),
    relax_consent: bool = Form(False),
    referral_pdf: UploadFile | None = File(None),
):
    referral_text = None
    if referral_pdf is not None:
        raw = await referral_pdf.read()
        referral_text = redact_pii(extract_pdf_text(raw))
        complaint_text = f"{complaint_text}\n{referral_text}"

    payload = {
        "complaint_text": complaint_text,
        "pincode": pincode,
        "max_radius_km": max_radius_km,
        "budget_consult_min_inr": budget_consult_min_inr,
        "budget_consult_max_inr": budget_consult_max_inr,
        "insurer_code": insurer_code,
        "preference": preference,
        "relax_consent": relax_consent,
        "referral_text": referral_text,
    }
    care_request_id = save_care_request(complaint_text, pincode, payload)
    req = MatchRequest(**payload)
    graph_out = run_care_graph(req, care_request_id=care_request_id)
    return {"care_request_id": care_request_id, "graph": graph_out}