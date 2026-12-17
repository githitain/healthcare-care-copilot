from healthcare_care_copilot.domain.care_request import CareRequest


def relaxed_request(req: CareRequest, *, budget: bool = False, radius: bool = False) -> CareRequest:
    data = req.model_dump()
    if budget:
        data["budget_consult_max_inr"] = req.budget_consult_max_inr * 1.1
    if radius:
        data["max_radius_km"] = req.max_radius_km + 5
    data["mode"] = "relaxed"
    data["relax_consent"] = False
    return CareRequest(**data)