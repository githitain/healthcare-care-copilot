from healthcare_care_copilot.documents.pdf_digital import extract_pdf_text
from healthcare_care_copilot.documents.pipeline import process_document_bytes
from healthcare_care_copilot.schemas.documents import DocumentJobStatus


def test_process_minimal_pdf_bytes():
    # Minimal valid PDF with empty page (extraction may be short → needs_review or failed)
    minimal_pdf = (
        b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
    )
    text, extraction, status = process_document_bytes(
        minimal_pdf,
        "application/pdf",
        "referral.pdf",
    )
    assert status in (DocumentJobStatus.FAILED, DocumentJobStatus.NEEDS_REVIEW, DocumentJobStatus.COMPLETED)
    assert extraction.document_type == "referral_pdf"


def test_extract_pdf_text_empty_pages():
    assert isinstance(extract_pdf_text(minimal_pdf_like()), str)


def minimal_pdf_like() -> bytes:
    return b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"