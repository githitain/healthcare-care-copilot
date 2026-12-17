from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", ".env.local"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    data_dir: Path = Field(default=PROJECT_ROOT / "data" / "sample")
    configs_dir: Path = Field(default=PROJECT_ROOT / "configs")
    proposals_dir: Path = Field(default=PROJECT_ROOT / "data" / "processed" / "proposals")
    indices_dir: Path = Field(default=PROJECT_ROOT / "data" / "indices")
    hf_home: Path = Field(default=PROJECT_ROOT / "models" / "hf" / "hf_cache")
    enable_hf: bool = False
    ollama_base_url: str = "http://localhost:11434"
    database_url: str | None = None
    redis_url: str | None = None
    log_level: str = "INFO"
    data_snapshot_id: str = "sample-v1"
    # Object storage (MinIO / S3-compatible); empty endpoint => local data/processed/uploads
    s3_endpoint: str | None = None
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    s3_region: str = "us-east-1"
    use_async_documents: bool = False

    @field_validator("data_dir", "proposals_dir", "indices_dir", "hf_home", "configs_dir", mode="before")
    @classmethod
    def _expand_path(cls, v):
        if v is None:
            return v
        p = Path(v)
        if not p.is_absolute():
            return (PROJECT_ROOT / p).resolve()
        return p.resolve()

    def load_yaml(self, name: str) -> dict:
        path = self.configs_dir / name
        if not path.exists():
            return {}
        with path.open(encoding="utf-8") as f:
            return yaml.safe_load(f) or {}

    def effective_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        db_path = self.data_dir.parent / "processed" / "copilot.db"
        db_path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{db_path}"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    models = settings.load_yaml("models.yaml")
    settings.enable_hf = bool(models.get("enable_hf", False))
    app_cfg = settings.load_yaml("app.yaml")
    settings.data_snapshot_id = str(app_cfg.get("data_snapshot_id", settings.data_snapshot_id))
    settings.proposals_dir.mkdir(parents=True, exist_ok=True)
    settings.indices_dir.mkdir(parents=True, exist_ok=True)
    settings.hf_home.mkdir(parents=True, exist_ok=True)
    return settings