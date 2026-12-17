import math

import pandas as pd


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def add_distance_km(df: pd.DataFrame, patient_lat: float, patient_lon: float) -> pd.DataFrame:
    out = df.copy()
    out["distance_km"] = out.apply(
        lambda row: haversine_km(patient_lat, patient_lon, float(row["lat"]), float(row["lon"])),
        axis=1,
    )
    return out


def resolve_patient_location(
    pincode: str, pincodes: pd.DataFrame
) -> tuple[float, float, str | None]:
    row = pincodes[pincodes["pincode"].astype(str) == str(pincode)]
    if row.empty:
        raise ValueError(f"Unknown pincode: {pincode}")
    r = row.iloc[0]
    return float(r["lat"]), float(r["lon"]), str(r.get("city", ""))