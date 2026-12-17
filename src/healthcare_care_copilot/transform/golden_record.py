import pandas as pd


def build_golden_record(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    providers = tables["providers"].copy()
    providers = providers[providers["active"].astype(bool)]

    fees = tables["provider_fees"].sort_values("effective_date").drop_duplicates(
        "provider_id", keep="last"
    )
    providers = providers.merge(fees[["provider_id", "consult_fee_inr", "tariff_version"]], on="provider_id", how="left")

    facilities = tables["facilities"].copy()
    packages = tables["facility_packages"].copy()
    network = tables["insurer_network"].copy()
    pincodes = tables["pincode_centroids"].copy()

    return {
        "providers": providers,
        "facilities": facilities,
        "facility_packages": packages,
        "insurer_network": network,
        "pincode_centroids": pincodes,
    }