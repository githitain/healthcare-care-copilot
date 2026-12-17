import re
from dataclasses import dataclass


@dataclass
class ReferralEntity:
    label: str
    text: str


SPECIALTY_PATTERNS = [
    (r"cardio\w*", "Cardiology"),
    (r"orthop\w*|knee|joint", "Orthopedics"),
    (r"derma\w*|skin", "Dermatology"),
    (r"\bENT\b|ear|nose|throat", "ENT"),
    (r"oncology|chemo", "Oncology"),
]


def extract_referral_entities(text: str) -> list[ReferralEntity]:
    entities: list[ReferralEntity] = []
    low = text.lower()
    for pattern, label in SPECIALTY_PATTERNS:
        if re.search(pattern, low):
            entities.append(ReferralEntity(label="specialty_hint", text=label))
            break
    if "urgent" in low or "emergency" in low:
        entities.append(ReferralEntity(label="urgency_phrase", text="urgent"))
    return entities