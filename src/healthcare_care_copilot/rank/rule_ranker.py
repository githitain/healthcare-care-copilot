from healthcare_care_copilot.core.settings import get_settings
from healthcare_care_copilot.pricing.filters import price_fit_score


def distance_score(distance_km: float, max_radius_km: float) -> float:
    return max(0.0, 1.0 - min(1.0, distance_km / max_radius_km))


def load_weights(preference: str) -> dict[str, float]:
    cfg = get_settings().load_yaml("rank_weights.yaml")
    return cfg.get(preference, cfg["balanced"])


def combine_score(
    clinical_fit: float,
    cross_score: float,
    distance_km: float,
    max_radius_km: float,
    fee: float,
    budget_min: float,
    budget_max: float,
    in_network: bool,
    preference: str,
) -> float:
    w = load_weights(preference)
    dist = distance_score(distance_km, max_radius_km)
    price = price_fit_score(fee, budget_min, budget_max)
    net = 1.0 if in_network else 0.0
    return (
        w["w_fit"] * clinical_fit
        + w["w_cross"] * cross_score
        + w["w_dist"] * dist
        + w["w_price"] * price
        + w["w_net"] * net
    )