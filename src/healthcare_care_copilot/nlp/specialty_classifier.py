import re
from dataclasses import dataclass

SPECIALTY_KEYWORDS: dict[str, list[str]] = {
    "Orthopedics": ["knee", "joint", "bone", "fracture", "arthroscopy", "shoulder", "spine"],
    "Cardiology": ["heart", "chest", "hypertension", "bp", "cardiac", "palpitation"],
    "Dermatology": ["skin", "rash", "acne", "itch", "dermatitis"],
    "ENT": ["ear", "nose", "throat", "sinus", "hearing"],
    "Oncology": ["chemo", "chemotherapy", "tumor", "cancer", "oncology"],
    "General Medicine": ["fever", "diabetes", "general", "weakness", "cold"],
}


@dataclass
class SpecialtyPrediction:
    specialty: str
    confidence: float
    source: str


def predict_specialty_keywords(text: str) -> SpecialtyPrediction:
    t = text.lower()
    best_name = "General Medicine"
    best_hits = 0
    for specialty, words in SPECIALTY_KEYWORDS.items():
        hits = sum(1 for w in words if re.search(rf"\b{re.escape(w)}\b", t))
        if hits > best_hits:
            best_hits = hits
            best_name = specialty
    conf = min(0.95, 0.35 + 0.15 * best_hits) if best_hits else 0.3
    return SpecialtyPrediction(specialty=best_name, confidence=conf, source="keywords")


def predict_specialty(text: str) -> SpecialtyPrediction:
    try:
        from healthcare_care_copilot.hf.zero_shot import predict_specialty_zero_shot

        return predict_specialty_zero_shot(text)
    except Exception:
        return predict_specialty_keywords(text)