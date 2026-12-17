"""Prefect flow stub — run ingest + reindex on schedule in production."""

from healthcare_care_copilot.match.data_store import get_store
from healthcare_care_copilot.vectorstore.faiss_store import build_index


def nightly_ingest():
    get_store.cache_clear()
    build_index(force=True)
    return {"status": "ok"}


if __name__ == "__main__":
    print(nightly_ingest())