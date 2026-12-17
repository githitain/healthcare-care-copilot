from io import BytesIO

import pdfplumber


def extract_pdf_text(file_bytes: bytes) -> str:
    parts: list[str] = []
    with pdfplumber.open(BytesIO(file_bytes)) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            parts.append(text)
    return "\n".join(parts).strip()