from abc import ABC, abstractmethod
import logging
from pathlib import Path

from fastapi import HTTPException, status
import httpx

from app.config import get_settings

logger = logging.getLogger("trustvault.storage")


class PrivateStorageService(ABC):
    """Abstract private storage backend (never exposes public URLs)."""

    @abstractmethod
    def upload_bytes(self, storage_path: str, content: bytes, mime_type: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def download_bytes(self, storage_path: str) -> bytes:
        raise NotImplementedError

    @abstractmethod
    def delete_object(self, storage_path: str) -> None:
        raise NotImplementedError


class LocalPrivateStorage(PrivateStorageService):
    """Private filesystem storage outside any static web root (offline dev/tests)."""

    def __init__(self, root_dir: str) -> None:
        self.root = Path(root_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _safe_resolve(self, storage_path: str) -> Path:
        target = (self.root / storage_path).resolve()
        try:
            target.relative_to(self.root)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid storage path",
            ) from exc
        return target

    def upload_bytes(self, storage_path: str, content: bytes, mime_type: str) -> None:
        target = self._safe_resolve(storage_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)

    def download_bytes(self, storage_path: str) -> bytes:
        target = self._safe_resolve(storage_path)
        if not target.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Stored document object not found",
            )
        return target.read_bytes()

    def delete_object(self, storage_path: str) -> None:
        target = self._safe_resolve(storage_path)
        if target.is_file():
            target.unlink()


class SupabasePrivateStorage(PrivateStorageService):
    """Private Supabase Storage bucket client using backend-only service-role auth."""

    def __init__(self, url: str, service_role_key: str, bucket: str) -> None:
        clean_url = url.strip().rstrip("/")
        clean_key = service_role_key.strip()
        clean_bucket = bucket.strip()
        if not clean_url or not clean_key or not clean_bucket:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Private storage is not configured on the server",
            )
        self.base_url = clean_url
        self.service_role_key = clean_key
        self.bucket = clean_bucket

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers: dict[str, str] = {"apikey": self.service_role_key}
        # Legacy JWT service_role keys (eyJ...) require Bearer auth; new opaque
        # sb_secret_ keys are not JWTs and fail with 400 Invalid JWT if sent as Bearer.
        if not self.service_role_key.startswith("sb_secret_"):
            headers["Authorization"] = f"Bearer {self.service_role_key}"
        if extra:
            headers.update(extra)
        return headers

    def _object_url(self, storage_path: str) -> str:
        clean_path = storage_path.lstrip("/")
        return f"{self.base_url}/storage/v1/object/{self.bucket}/{clean_path}"

    def upload_bytes(self, storage_path: str, content: bytes, mime_type: str) -> None:
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(
                    self._object_url(storage_path),
                    headers=self._headers(
                        {"Content-Type": mime_type, "x-upsert": "false"}
                    ),
                    content=content,
                )
        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Could not connect to private storage service",
            ) from exc
        if resp.status_code not in (200, 201):
            logger.error(
                "Supabase Storage upload failed: status=%s body=%s",
                resp.status_code,
                resp.text[:500],
            )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Private storage rejected upload (HTTP {resp.status_code}). Check bucket and service-role configuration.",
            )

    def download_bytes(self, storage_path: str) -> bytes:
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.get(
                    self._object_url(storage_path),
                    headers=self._headers(),
                )
        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Could not connect to private storage service",
            ) from exc
        if resp.status_code == 404:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Stored document object not found",
            )
        if resp.status_code != 200:
            logger.error(
                "Supabase Storage download failed: status=%s body=%s",
                resp.status_code,
                resp.text[:500],
            )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to retrieve document from private storage",
            )
        return resp.content

    def delete_object(self, storage_path: str) -> None:
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.delete(
                    self._object_url(storage_path),
                    headers=self._headers(),
                )
        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Could not connect to private storage service",
            ) from exc
        if resp.status_code not in (200, 204, 404):
            logger.error(
                "Supabase Storage delete failed: status=%s body=%s",
                resp.status_code,
                resp.text[:500],
            )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to delete document from private storage",
            )


def get_storage_service() -> PrivateStorageService:
    settings = get_settings()
    if settings.STORAGE_BACKEND == "supabase":
        return SupabasePrivateStorage(
            url=settings.SUPABASE_URL,
            service_role_key=settings.SUPABASE_SERVICE_ROLE_KEY,
            bucket=settings.SUPABASE_STORAGE_BUCKET,
        )
    return LocalPrivateStorage(settings.STORAGE_LOCAL_DIR)
