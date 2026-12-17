from healthcare_care_copilot.core.settings import get_settings
from healthcare_care_copilot.schemas.documents import ExtractionResult, FieldExtraction


def score_extraction(text: str, entity_count: int) -> float:
    settings = get_settings()
    ocr_cfg = settings.load_yaml("ocr.yaml")
    min_chars = int(ocr_cfg.get("min_text_chars_for_success", 20))
    if not text:
        return 0.0
    length_score = min(1.0, len(text) / max(min_chars * 3, 1))
    entity_boost = min(0.25, entity_count * 0.08)
    return round(min(1.0, 0.75 * length_score + entity_boost), 3)


def build_extraction_result(text: str, redacted_text: str, entities: list[dict]) -> ExtractionResult:
    confidence = score_extraction(redacted_text, len(entities))
    fields: list[FieldExtraction] = []
    for ent in entities:
        fields.append(
            FieldExtraction(
                name=str(ent.get("label", "entity")),
                value=str(ent.get("text", "")),
                confidence=confidence,
                source="referral_ner",
            )
        )
    return ExtractionResult(
        document_type="referral",
        text=redacted_text,
        fields=fields,
        entities=entities,
        overall_confidence=confidence,
    )


def needs_hitl_review(extraction: ExtractionResult) -> bool:
    settings = get_settings()
    hitl = settings.load_yaml("hitl.yaml")
    threshold = float(hitl.get("overall_confidence_threshold", 0.55))
    return extraction.overall_confidence < threshold