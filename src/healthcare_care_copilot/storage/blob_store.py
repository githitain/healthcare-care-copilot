from functools import lru_cache
from pathlib import Path

from healthcare_care_copilot.core.settings import get_settings


class BlobStore:
    """S3-compatible (MinIO) or local filesystem fallback."""

    def __init__(self) -> None:
        self._settings = get_settings()
        docs = self._settings.load_yaml("documents.yaml")
        self._bucket = str(docs.get("default_bucket", "care-documents"))
        self._local_root = self._settings.data_dir.parent / "processed" / "uploads"
        self._local_root.mkdir(parents=True, exist_ok=True)
        self._s3 = None
        if self._settings.s3_endpoint:
            self._s3 = self._build_s3_client()

    def _build_s3_client(self):
        import boto3
        from botocore.client import Config

        return boto3.client(
            "s3",
            endpoint_url=self._settings.s3_endpoint,
            aws_access_key_id=self._settings.s3_access_key,
            aws_secret_access_key=self._settings.s3_secret_key,
            config=Config(signature_version="s3v4"),
            region_name=self._settings.s3_region,
        )

    def _ensure_bucket(self) -> None:
        if not self._s3:
            return
        try:
            self._s3.head_bucket(Bucket=self._bucket)
        except Exception:
            self._s3.create_bucket(Bucket=self._bucket)

    def put_bytes(self, key: str, data: bytes, content_type: str) -> str:
        if self._s3:
            self._ensure_bucket()
            self._s3.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
            )
            return f"s3://{self._bucket}/{key}"
        path = self._local_root / key.replace("/", "__")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return f"file://{path}"

    def get_bytes(self, key: str) -> bytes:
        if self._s3:
            obj = self._s3.get_object(Bucket=self._bucket, Key=key)
            return obj["Body"].read()
        path = self._local_root / key.replace("/", "__")
        return path.read_bytes()

    def resolve_key_from_uri(self, uri: str) -> str:
        if uri.startswith("s3://"):
            _, rest = uri.split("s3://", 1)
            _, key = rest.split("/", 1)
            return key
        if uri.startswith("file://"):
            path = Path(uri.removeprefix("file://"))
            for child in self._local_root.rglob("*"):
                if child.resolve() == path.resolve():
                    return child.name.replace("__", "/")
            return path.name.replace("__", "/")
        return uri


@lru_cache
def get_blob_store() -> BlobStore:
    return BlobStore()