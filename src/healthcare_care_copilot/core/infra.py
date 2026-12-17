"""Reachability checks for Redis and Ollama (Docker or local)."""

from __future__ import annotations

import httpx

from healthcare_care_copilot.core.settings import get_settings


def check_redis() -> dict:
    settings = get_settings()
    if not settings.redis_url:
        return {"configured": False, "ok": None}
    try:
        import redis

        client = redis.from_url(settings.redis_url, socket_connect_timeout=2)
        client.ping()
        return {"configured": True, "ok": True, "url": settings.redis_url}
    except Exception as exc:
        return {"configured": True, "ok": False, "error": str(exc)}


def check_ollama() -> dict:
    settings = get_settings()
    url = f"{settings.ollama_base_url.rstrip('/')}/api/tags"
    try:
        with httpx.Client(timeout=3.0) as client:
            r = client.get(url)
            ok = r.status_code == 200
            return {"ok": ok, "url": settings.ollama_base_url}
    except Exception as exc:
        return {"ok": False, "url": settings.ollama_base_url, "error": str(exc)}


def check_database() -> dict:
    settings = get_settings()
    url = settings.effective_database_url()
    try:
        from healthcare_care_copilot.persistence.db import get_engine
        from sqlalchemy import text

        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        safe = url.split("@")[-1] if "@" in url else url.replace("sqlite:///", "sqlite:")
        return {"ok": True, "dialect": "postgresql" if url.startswith("postgresql") else "sqlite", "target": safe}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}