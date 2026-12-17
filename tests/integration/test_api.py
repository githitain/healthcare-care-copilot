from fastapi.testclient import TestClient

from healthcare_care_copilot.main import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] in ("ok", "degraded")


def test_match_json():
    r = client.post(
        "/v1/match",
        json={
            "complaint_text": "Knee pain sports injury",
            "pincode": "411057",
            "max_radius_km": 15,
            "budget_consult_min_inr": 300,
            "budget_consult_max_inr": 800,
            "insurer_code": "STAR",
            "preference": "balanced",
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data.get("providers")