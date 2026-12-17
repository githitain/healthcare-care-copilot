from healthcare_care_copilot.core.settings import get_settings
from healthcare_care_copilot.nlp.specialty_classifier import SpecialtyPrediction, predict_specialty_keywords

_pipeline = None


def _get_pipeline():
    global _pipeline
    settings = get_settings()
    if not settings.enable_hf:
        return None
    if _pipeline is not None:
        return _pipeline
    models = settings.load_yaml("models.yaml")
    model_name = models["zero_shot_specialty"]["model"]
    labels = models["zero_shot_specialty"]["candidate_labels"]
    from transformers import pipeline

    _pipeline = pipeline("zero-shot-classification", model=model_name)
    _pipeline._candidate_labels = labels  # type: ignore[attr-defined]
    return _pipeline


def predict_specialty_zero_shot(text: str) -> SpecialtyPrediction:
    settings = get_settings()
    if not settings.enable_hf:
        return predict_specialty_keywords(text)
    pipe = _get_pipeline()
    if pipe is None:
        return predict_specialty_keywords(text)
    labels = settings.load_yaml("models.yaml")["zero_shot_specialty"]["candidate_labels"]
    out = pipe(text, candidate_labels=labels, multi_label=False)
    specialty = out["labels"][0]
    conf = float(out["scores"][0])
    return SpecialtyPrediction(specialty=specialty, confidence=conf, source="hf-zero-shot")