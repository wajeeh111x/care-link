"""Private local file storage for synthetic-data development demonstrations."""

import hashlib
import re
from dataclasses import dataclass
from io import BytesIO
from os import replace
from pathlib import Path
from uuid import uuid4

import httpx
from pypdf import PdfReader

_KEY_PATTERN = re.compile(r"^[0-9a-f]{32}\.(?:pdf|jpg|png)$")
_PDF_MAGIC = b"%PDF-"
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_JPEG_MAGIC = b"\xff\xd8\xff"
MAX_PDF_PAGES = 100
MAX_EXTRACTED_CHARS = 100_000


class InvalidPatientUpload(ValueError):
    """The upload format or content does not satisfy the accepted file rules."""


@dataclass(frozen=True)
class ValidatedUpload:
    mime_type: str
    extension: str
    sha256: str
    extracted_text: str | None


def validate_patient_upload(content: bytes) -> ValidatedUpload:
    if content.startswith(_PDF_MAGIC):
        mime_type, extension = "application/pdf", "pdf"
        try:
            reader = PdfReader(BytesIO(content), strict=True)
            if reader.is_encrypted:
                raise InvalidPatientUpload("Encrypted PDFs are not supported")
            if len(reader.pages) > MAX_PDF_PAGES:
                raise InvalidPatientUpload("PDF page limit exceeded")
            extracted = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
        except InvalidPatientUpload:
            raise
        except Exception as exc:
            raise InvalidPatientUpload("Invalid PDF content") from exc
        return ValidatedUpload(
            mime_type=mime_type,
            extension=extension,
            sha256=hashlib.sha256(content).hexdigest(),
            extracted_text=extracted[:MAX_EXTRACTED_CHARS] or None,
        )
    if content.startswith(_PNG_MAGIC):
        mime_type, extension = "image/png", "png"
    elif content.startswith(_JPEG_MAGIC):
        mime_type, extension = "image/jpeg", "jpg"
    else:
        raise InvalidPatientUpload("Only PDF, JPEG and PNG files are supported")
    return ValidatedUpload(
        mime_type=mime_type,
        extension=extension,
        sha256=hashlib.sha256(content).hexdigest(),
        extracted_text=None,
    )


class LocalPrivateStorage:
    """Stores generated-key files outside the web root and never uses user paths."""

    def __init__(self, root: Path):
        self.root = root.resolve()

    @staticmethod
    def new_key(extension: str) -> str:
        if extension not in {"pdf", "jpg", "png"}:
            raise ValueError("Unsupported private file extension")
        return f"{uuid4().hex}.{extension}"

    def _path(self, file_key: str) -> Path:
        if not _KEY_PATTERN.fullmatch(file_key):
            raise ValueError("Invalid generated storage key")
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = (self.root / file_key).resolve()
        if path.parent != self.root:
            raise ValueError("Storage key escaped the private storage root")
        return path

    def store(self, file_key: str, content: bytes) -> Path:
        target = self._path(file_key)
        temporary = self.root / f".{uuid4().hex}.tmp"
        try:
            with temporary.open("xb") as file:
                file.write(content)
            replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
        return target

    def resolve(self, file_key: str) -> Path | None:
        path = self._path(file_key)
        return path if path.is_file() else None

    def read(self, file_key: str) -> bytes | None:
        path = self.resolve(file_key)
        return path.read_bytes() if path else None

    def delete(self, file_key: str) -> None:
        path = self._path(file_key)
        path.unlink(missing_ok=True)


class SupabasePrivateStorage:
    """Private Supabase Storage adapter using the server-only service key."""

    def __init__(self, url: str, service_key: str, bucket: str):
        if not url or not service_key or not bucket:
            raise ValueError("Supabase private storage is not configured")
        self.base = f"{url.rstrip('/')}/storage/v1/object/{bucket}"
        self.headers = {"Authorization": f"Bearer {service_key}", "apikey": service_key}

    @staticmethod
    def new_key(extension: str) -> str:
        return LocalPrivateStorage.new_key(extension)

    def store(self, file_key: str, content: bytes) -> None:
        response = httpx.post(
            f"{self.base}/{file_key}", content=content, headers=self.headers, timeout=30
        )
        response.raise_for_status()

    def read(self, file_key: str) -> bytes | None:
        response = httpx.get(
            f"{self.base}/{file_key}",
            headers={**self.headers, "Cache-Control": "no-cache"},
            timeout=30,
        )
        if response.status_code in (400, 404):
            return None
        response.raise_for_status()
        return response.content

    def delete(self, file_key: str) -> None:
        response = httpx.request(
            "DELETE",
            self.base,
            json={"prefixes": [file_key]},
            headers={**self.headers, "Content-Type": "application/json"},
            timeout=30,
        )
        if response.status_code not in (200, 204, 404):
            response.raise_for_status()


def private_storage(settings):
    if settings.storage_backend == "supabase":
        return SupabasePrivateStorage(
            settings.supabase_url,
            settings.supabase_service_key.get_secret_value(),
            settings.supabase_storage_bucket,
        )
    return LocalPrivateStorage(settings.private_storage_path)
