from healthcare_care_copilot.core.settings import get_settings
from healthcare_care_copilot.match.data_store import get_store

if __name__ == "__main__":
    s = get_settings()
    store = get_store()
    print(f"data_dir={s.data_dir}")
    print(f"providers={len(store.providers)} facilities={len(store.facilities)}")