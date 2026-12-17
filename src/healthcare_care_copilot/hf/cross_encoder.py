from healthcare_care_copilot.core.settings import get_settings

_model = None


def _get_model():
    global _model
    settings = get_settings()
    if not settings.enable_hf:
        return None
    if _model is not None:
        return _model
    name = settings.load_yaml("models.yaml")["cross_encoder"]["model"]
    from sentence_transformers import CrossEncoder

    _model = CrossEncoder(name)
    return _model


def score_pairs(complaint: str, texts: list[str]) -> list[float]:
    model = _get_model()
    if model is None or not texts:
        return [0.5] * len(texts)
    pairs = [(complaint, t) for t in texts]
    scores = model.predict(pairs)
    return [float(s) for s in scores]