import time
from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from healthcare_care_copilot.core.settings import get_settings


class Base(DeclarativeBase):
    pass


@lru_cache
def get_engine():
    settings = get_settings()
    url = settings.effective_database_url()
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(url, echo=False, pool_pre_ping=True, connect_args=connect_args)
    return engine


def get_session_factory():
    return sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)


def wait_for_database(max_attempts: int = 30, delay_sec: float = 1.0) -> None:
    """Wait until Postgres/SQLite is reachable (Docker startup)."""
    engine = get_engine()
    for attempt in range(max_attempts):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return
        except Exception:
            if attempt == max_attempts - 1:
                raise
            time.sleep(delay_sec)


def init_db():
    from healthcare_care_copilot.persistence import models  # noqa: F401

    wait_for_database()
    Base.metadata.create_all(bind=get_engine())