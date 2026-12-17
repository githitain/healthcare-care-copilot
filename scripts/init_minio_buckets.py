#!/usr/bin/env python3
"""Create default MinIO bucket when S3_* env vars are set (optional local bootstrap)."""

from healthcare_care_copilot.storage.blob_store import get_blob_store


def main() -> None:
    store = get_blob_store()
    store._ensure_bucket()
    print("MinIO bucket ready.")


if __name__ == "__main__":
    main()