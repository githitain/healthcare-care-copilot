from io import BytesIO

from fastapi.testclient import TestClient

from healthcare_care_copilot.main import app

client = TestClient(app)

MINIMAL_PDF = b"""%PDF-1.4
1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj
2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj
3 0 obj<</Type/Page/MediaBox[0 0 200 200]/Parent 2 0 R/Contents 4 0 R>>endobj
4 0 obj<</Length 44>>stream
BT /F1 12 Tf 50 150 Td (Orthopedics referral knee pain) Tj ET
endstream
endobj
xref
0 5
0000000000 65535 f
trailer<</Size 5/Root 1 0 R>>
startxref
0
%%EOF
"""


def test_document_upload_and_get():
    files = {"file": ("referral.pdf", BytesIO(MINIMAL_PDF), "application/pdf")}
    r = client.post("/v1/documents", files=files, data={"async_process": "false"})
    assert r.status_code == 200, r.text
    job_id = r.json()["job_id"]
    g = client.get(f"/v1/documents/{job_id}")
    assert g.status_code == 200
    body = g.json()
    assert body["job_id"] == job_id
    assert body["status"] in ("completed", "needs_review", "failed")