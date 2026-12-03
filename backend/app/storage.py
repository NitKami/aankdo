"""Where uploaded business data lives.

Locally, files go under AANKDO_DATA_DIR. On Google Cloud, set AANKDO_BUCKET and files go to
Cloud Storage instead, so they survive restarts and are shared by every server instance.
Callers only ever deal in keys like "user_12/sales_ab12cd.csv".
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from .config import settings


@lru_cache(maxsize=1)
def _bucket():
    from google.cloud import storage

    return storage.Client().bucket(settings.bucket)


def _local(key: str) -> Path:
    p = Path(key)
    if p.is_absolute():  # rows written before keys were introduced
        return p
    path = settings.data_dir / key
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def write_bytes(key: str, data: bytes, content_type: str = "text/csv") -> None:
    if settings.bucket:
        _bucket().blob(key).upload_from_string(data, content_type=content_type)
    else:
        _local(key).write_bytes(data)


def read_bytes(key: str) -> bytes:
    if settings.bucket:
        return _bucket().blob(key).download_as_bytes()
    return _local(key).read_bytes()


def delete(key: str) -> None:
    if settings.bucket:
        blob = _bucket().blob(key)
        if blob.exists():
            blob.delete()
    else:
        _local(key).unlink(missing_ok=True)


def delete_prefix(prefix: str) -> None:
    """Remove every file under a user's folder."""
    if settings.bucket:
        for blob in _bucket().list_blobs(prefix=prefix):
            blob.delete()
    else:
        folder = settings.data_dir / prefix
        if folder.is_dir():
            for f in folder.iterdir():
                f.unlink(missing_ok=True)
            folder.rmdir()
