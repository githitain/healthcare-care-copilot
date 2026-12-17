from fastapi import APIRouter

from healthcare_care_copilot.match.data_store import get_store
from healthcare_care_copilot.vectorstore.faiss_store import build_index

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/reindex")
def reindex():
    get_store.cache_clear()
    idx = build_index(force=True)
    return {"status": "ok", "vectors": len(idx.metadata)}