from healthcare_care_copilot.core.settings import get_settings

_celery = None


def get_celery_app():
    global _celery
    if _celery is not None:
        return _celery
    settings = get_settings()
    if not settings.redis_url:
        return None
    try:
        from celery import Celery
    except ImportError:
        return None

    _celery = Celery(
        "healthcare_care_copilot",
        broker=settings.redis_url,
        backend=settings.redis_url,
        include=["healthcare_care_copilot.workers.tasks"],
    )
    _celery.conf.task_routes = {"healthcare_care_copilot.workers.tasks.*": {"queue": "documents"}}
    return _celery