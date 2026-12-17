from fastapi import APIRouter

from healthcare_care_copilot.core.infra import check_database, check_ollama, check_redis
from healthcare_care_copilot.core.settings import get_settings
from healthcare_care_copilot.match.data_store import get_store

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    settings = get_settings()
    data_status = {"ready_data": False, "provider_count": 0}
    try:
        store = get_store()
        data_status = {"ready_data": True, "provider_count": len(store.providers)}
    except Exception as exc:
        data_status["error"] = str(exc)

    db = check_database()
    redis = check_redis()
    ollama = check_ollama()

    status = "ok"
    if not db.get("ok") or not data_status.get("ready_data"):
        status = "degraded"
    if settings.redis_url and redis.get("configured") and not redis.get("ok"):
        status = "degraded"

    return {
        "status": status,
        "data_snapshot_id": settings.data_snapshot_id,
        "enable_hf": settings.enable_hf,
        "data": data_status,
        "database": db,
        "redis": redis,
        "ollama": ollama,
        "paths": {
            "data_dir": str(settings.data_dir),
            "proposals_dir": str(settings.proposals_dir),
            "indices_dir": str(settings.indices_dir),
            "hf_home": str(settings.hf_home),
        },
    }


@router.get("/ready")
def ready():
    h = health()
    if h.get("status") != "ok" or not h["database"].get("ok"):
        from fastapi import HTTPException

        raise HTTPException(status_code=503, detail=h)
    return h