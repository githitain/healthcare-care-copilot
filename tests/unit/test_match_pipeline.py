from healthcare_care_copilot.domain.care_request import CareRequest, MatchPreference
from healthcare_care_copilot.match.pipeline import MatchPipeline
from healthcare_care_copilot.nlp.safety_gate import evaluate_safety


def test_safety_blocks_emergency():
    r = evaluate_safety("severe chest pain and can't breathe")
    assert r.blocked
    assert r.label == "EMERGENCY"


def test_knee_match_orthopedics():
    req = CareRequest(
        complaint_text="Knee pain after sports injury",
        pincode="411057",
        max_radius_km=15,
        budget_consult_min_inr=300,
        budget_consult_max_inr=800,
        insurer_code="STAR",
        preference=MatchPreference.balanced,
    )
    res = MatchPipeline().run(req, snapshot_id="test")
    assert res.safety_label == "ROUTINE"
    assert res.predicted_specialty == "Orthopedics"
    assert res.providers
    for p in res.providers:
        assert p.distance_km <= 15
        assert p.consult_fee_inr <= 800