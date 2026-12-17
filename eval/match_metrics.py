import json
from pathlib import Path

from healthcare_care_copilot.domain.care_request import CareRequest, MatchPreference
from healthcare_care_copilot.match.pipeline import MatchPipeline


def run_golden(path: Path | None = None) -> dict:
    path = path or Path(__file__).parent / "golden_cases" / "match_cases.jsonl"
    pipeline = MatchPipeline()
    total = 0
    specialty_ok = 0
    violations = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        case = json.loads(line)
        total += 1
        inp = case["input"]
        req = CareRequest(
            complaint_text=inp["complaint_text"],
            pincode=inp["pincode"],
            max_radius_km=inp.get("max_radius_km", 15),
            budget_consult_min_inr=inp.get("budget_consult_min_inr", 0),
            budget_consult_max_inr=inp["budget_consult_max_inr"],
            insurer_code=inp.get("insurer_code"),
            preference=MatchPreference.balanced,
        )
        res = pipeline.run(req, "eval")
        if res.predicted_specialty == case["expect"].get("specialty"):
            specialty_ok += 1
        for p in res.providers:
            if p.consult_fee_inr > case["expect"].get("max_fee_inr", 1e9):
                violations += 1
            if p.distance_km > case["expect"].get("max_distance_km", 1e9):
                violations += 1
    return {
        "cases": total,
        "specialty_accuracy": specialty_ok / max(total, 1),
        "constraint_violations": violations,
    }


if __name__ == "__main__":
    print(run_golden())