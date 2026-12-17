import pandas as pd


def filter_consult_budget(
    providers: pd.DataFrame,
    budget_min: float,
    budget_max: float,
    strict: bool = True,
) -> pd.DataFrame:
    mask = (providers["consult_fee_inr"] >= budget_min) & (providers["consult_fee_inr"] <= budget_max)
    if strict:
        return providers[mask].copy()
    over = providers[~mask].copy()
    over = over[over["consult_fee_inr"] <= budget_max * 1.1]
    return pd.concat([providers[mask], over]).drop_duplicates("provider_id")


def price_fit_score(fee: float, budget_min: float, budget_max: float) -> float:
    if fee < budget_min:
        return 0.85
    if fee <= budget_max:
        return 1.0
    over = (fee - budget_max) / max(budget_max, 1)
    return max(0.0, 1.0 - over)