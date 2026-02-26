"""Local filesystem storage service (Box-ready abstraction)."""

import shutil
from pathlib import Path

from fastapi import UploadFile


class StorageService:
    """File storage service backed by local filesystem.

    Designed as a Box-ready abstraction -- swap this implementation
    for a Box SDK adapter when moving to production.
    """

    def __init__(self, upload_dir: str = "data/uploads") -> None:
        self.upload_dir = Path(upload_dir)
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    async def save_file(self, file: UploadFile, document_id: str) -> str:
        """Save an uploaded file and return its path."""
        doc_dir = self.upload_dir / document_id
        doc_dir.mkdir(parents=True, exist_ok=True)

        dest = doc_dir / file.filename
        with open(dest, "wb") as buf:
            content = await file.read()
            buf.write(content)

        return str(dest)

    async def get_file_path(self, document_id: str, filename: str) -> Path:
        """Return the resolved path for a stored file."""
        return self.upload_dir / document_id / filename

    async def delete_file(self, document_id: str, filename: str) -> bool:
        """Delete a single file. Returns True if it existed."""
        path = self.upload_dir / document_id / filename
        if path.exists():
            path.unlink()
            return True
        return False

    async def list_files(self, document_id: str) -> list[str]:
        """List filenames stored for a given document."""
        doc_dir = self.upload_dir / document_id
        if not doc_dir.exists():
            return []
        return [f.name for f in doc_dir.iterdir() if f.is_file()]

    def get_file_type(self, filename: str) -> str:
        """Return the lowercase extension (e.g. '.pdf')."""
        return Path(filename).suffix.lower()
