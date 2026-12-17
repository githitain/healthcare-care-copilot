import pytest

from healthcare_care_copilot.match.data_store import get_store


@pytest.fixture(autouse=True)
def clear_store_cache():
    get_store.cache_clear()
    yield
    get_store.cache_clear()