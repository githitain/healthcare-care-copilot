from pathlib import Path

import pandas as pd

TABLE_FILES = {
    "providers": "providers.csv",
    "facilities": "facilities.csv",
    "provider_fees": "provider_fees.csv",
    "facility_packages": "facility_packages.csv",
    "insurer_network": "insurer_network.csv",
    "pincode_centroids": "pincode_centroids.csv",
}


def load_all_tables(data_dir: Path) -> dict[str, pd.DataFrame]:
    tables: dict[str, pd.DataFrame] = {}
    for name, filename in TABLE_FILES.items():
        path = data_dir / filename
        if not path.exists():
            raise FileNotFoundError(f"Missing data file: {path}")
        tables[name] = pd.read_csv(path)
    return tables