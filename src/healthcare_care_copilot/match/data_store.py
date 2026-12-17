from functools import lru_cache

import pandas as pd

from healthcare_care_copilot.core.settings import get_settings
from healthcare_care_copilot.ingest.loaders import load_all_tables
from healthcare_care_copilot.transform.golden_record import build_golden_record


class GoldenRecordStore:
    def __init__(self, tables: dict[str, pd.DataFrame]):
        self.tables = tables

    @property
    def providers(self) -> pd.DataFrame:
        return self.tables["providers"]

    @property
    def facilities(self) -> pd.DataFrame:
        return self.tables["facilities"]

    @property
    def facility_packages(self) -> pd.DataFrame:
        return self.tables["facility_packages"]

    @property
    def insurer_network(self) -> pd.DataFrame:
        return self.tables["insurer_network"]

    @property
    def pincode_centroids(self) -> pd.DataFrame:
        return self.tables["pincode_centroids"]


@lru_cache
def get_store() -> GoldenRecordStore:
    settings = get_settings()
    raw = load_all_tables(settings.data_dir)
    golden = build_golden_record(raw)
    return GoldenRecordStore(golden)