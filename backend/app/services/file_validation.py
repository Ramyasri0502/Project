from dataclasses import dataclass
import io
import os
import re
import uuid
import zipfile

from fastapi import HTTPException, UploadFile, status

from app.config import get_settings

ALLOWED_MIME_BY_EXT: dict[str, set[str]] = {
    ".pdf": {"application/pdf"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    },
    ".xlsx": {
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    },
    ".txt": {"text/plain"},
    ".png": {"image/png"},
    ".jpg": {"image/jpeg"},
    ".jpeg": {"image/jpeg"},
    ".gif": {"image/gif"},
    ".webp": {"image/webp"},
}

CANONICAL_MIME_BY_EXT: dict[str, str] = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".txt": "text/plain; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
}


@dataclass(frozen=True)
class ValidatedUpload:
    original_filename: str
    extension: str
    mime_type: str
    storage_path: str
    content: bytes
    file_size: int


def sanitize_filename(raw_name: str | None) -> str:
    """Strip directory paths and unsafe header characters from uploaded filenames."""
    base = os.path.basename((raw_name or "").replace("\\", "/")).strip()
    cleaned = re.sub(r"[\x00-\x1f\x7f\"';/\\]", "_", base)
    if not cleaned or cleaned in {".", ".."}:
        return "document"
    return cleaned[:255]


def _verify_magic_bytes(ext: str, content: bytes) -> bool:
    if ext == ".pdf":
        return content.startswith(b"%PDF-")
    if ext == ".png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in {".jpg", ".jpeg"}:
        return content.startswith(b"\xff\xd8\xff")
    if ext == ".gif":
        return content.startswith(b"GIF87a") or content.startswith(b"GIF89a")
    if ext == ".webp":
        return len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP"
    if ext == ".txt":
        if b"\x00" in content:
            return False
        try:
            content.decode("utf-8")
            return True
        except UnicodeDecodeError:
            return False
    if ext in {".docx", ".xlsx"}:
        if not content.startswith(b"PK\x03\x04"):
            return False
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                names = set(zf.namelist())
                if ext == ".docx":
                    return "word/document.xml" in names
                return "xl/workbook.xml" in names
        except zipfile.BadZipFile:
            return False
    return False


async def validate_upload_file(upload: UploadFile) -> ValidatedUpload:
    """Validate extension, MIME type, magic bytes, and size limit; assign random storage key."""
    settings = get_settings()
    safe_name = sanitize_filename(upload.filename)
    _, ext = os.path.splitext(safe_name)
    ext = ext.lower()

    if ext not in ALLOWED_MIME_BY_EXT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file extension. Allowed: PDF, DOCX, XLSX, TXT, PNG, JPG, GIF, WEBP.",
        )

    declared_mime = (upload.content_type or "").split(";")[0].strip().lower()
    if declared_mime not in ALLOWED_MIME_BY_EXT[ext]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File MIME type does not match its extension.",
        )

    # Read up to MAX_FILE_SIZE_BYTES + 1 to detect oversized files without unbounded memory use.
    max_bytes = settings.MAX_FILE_SIZE_BYTES
    content = await upload.read(max_bytes + 1)
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Empty files cannot be uploaded.",
        )
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=getattr(status, "HTTP_413_CONTENT_TOO_LARGE", 413),
            detail=f"File exceeds the maximum allowed size of {max_bytes} bytes.",
        )

    if not _verify_magic_bytes(ext, content):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File signature does not match the declared document type.",
        )

    random_key = f"docs/{uuid.uuid4()}{ext}"
    return ValidatedUpload(
        original_filename=safe_name,
        extension=ext,
        mime_type=CANONICAL_MIME_BY_EXT[ext],
        storage_path=random_key,
        content=content,
        file_size=len(content),
    )
