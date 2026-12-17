from dataclasses import dataclass

from healthcare_care_copilot.core.settings import get_settings


@dataclass
class SafetyResult:
    label: str  # ROUTINE, EMERGENCY, CRISIS
    blocked: bool


KEYWORD_MAP = {
    "EMERGENCY": [],
    "CRISIS": [],
}


def _load_keywords() -> dict[str, list[str]]:
    cfg = get_settings().load_yaml("safety_keywords.yaml")
    return {
        "EMERGENCY": [k.lower() for k in cfg.get("emergency", [])],
        "CRISIS": [k.lower() for k in cfg.get("crisis", [])],
    }


def evaluate_safety(text: str) -> SafetyResult:
    t = text.lower()
    keywords = _load_keywords()
    for k in keywords["CRISIS"]:
        if k in t:
            return SafetyResult(label="CRISIS", blocked=True)
    for k in keywords["EMERGENCY"]:
        if k in t:
            return SafetyResult(label="EMERGENCY", blocked=True)
    return SafetyResult(label="ROUTINE", blocked=False)