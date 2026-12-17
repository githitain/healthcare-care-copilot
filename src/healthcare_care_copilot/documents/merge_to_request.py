from healthcare_care_copilot.schemas.documents import ExtractionResult


def merge_extraction_into_complaint(complaint_text: str, extraction: ExtractionResult) -> str:
    parts = [complaint_text.strip()]
    if extraction.text:
        parts.append(extraction.text.strip())
    for ent in extraction.entities:
        label = ent.get("label")
        text = ent.get("text")
        if label and text:
            parts.append(f"[{label}: {text}]")
    return "\n".join(p for p in parts if p)