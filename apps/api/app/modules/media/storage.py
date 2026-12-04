"""MediaStorage protocol (A0) — Akash implements the real S3-compatible
adapter (MinIO/R2, presign, python-magic + Pillow EXIF stripping) behind
this interface in the `media` module. Until it lands, profiles fall back
to pasted external URLs (`portfolio_url`), so nothing in the product flow
is blocked (see WORK_ALLOCATION.md).
"""

import os
import uuid
from pathlib import Path
from typing import Protocol

from app.core.config import settings


class MediaStorage(Protocol):
    async def presign_upload(self, *, key: str, content_type: str) -> str:
        """Return a URL the client can PUT/POST the file bytes to directly."""
        ...

    async def presign_get(self, *, key: str, expires_in: int = 300) -> str:
        """Return a short-lived GET URL for a stored object (dispute/payment
        evidence must never be served from a permanently public URL)."""
        ...

    async def delete(self, *, key: str) -> None: ...

    def build_key(self, *, prefix: str, filename: str) -> str:
        """Deterministic, collision-free object key for a new upload."""
        suffix = Path(filename).suffix.lower()
        return f"{prefix}/{uuid.uuid4()}{suffix}"


class LocalMediaStorage:
    """Dev/CI stub: writes to a local directory and serves it back via a
    plain path — no presigning, no network. Enough for A3's happy path
    before Akash's MinIO/R2 adapter exists."""

    def __init__(self, base_path: str | None = None) -> None:
        self._base_path = Path(base_path or settings.MEDIA_LOCAL_PATH)
        self._base_path.mkdir(parents=True, exist_ok=True)

    async def presign_upload(self, *, key: str, content_type: str) -> str:
        return f"/media/{key}"

    async def presign_get(self, *, key: str, expires_in: int = 300) -> str:
        return f"/media/{key}"

    async def delete(self, *, key: str) -> None:
        path = self._base_path / key
        if path.exists():
            os.remove(path)

    def build_key(self, *, prefix: str, filename: str) -> str:
        suffix = Path(filename).suffix.lower()
        return f"{prefix}/{uuid.uuid4()}{suffix}"


def get_media_storage() -> MediaStorage:
    if settings.MEDIA_PROVIDER == "s3":
        raise NotImplementedError(
            "S3-compatible MediaStorage adapter (MinIO/R2) is owned by the "
            "`media` module — not landed yet. Fall back to MEDIA_PROVIDER=local."
        )
    return LocalMediaStorage()


__all__ = ["MediaStorage", "LocalMediaStorage", "get_media_storage"]
