"""Repository pattern for document database operations."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..core import Document, DocumentStatus
from .database import DocumentRow


class DocumentRepository:
    """CRUD operations for documents backed by SQLAlchemy."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, document: Document) -> Document:
        """Persist a new document."""
        row = self._to_row(document)
        self.session.add(row)
        await self.session.commit()
        await self.session.refresh(row)
        return self._to_domain(row)

    async def get(self, document_id: str) -> Document | None:
        """Fetch a single document by ID."""
        stmt = select(DocumentRow).where(DocumentRow.id == document_id)
        result = await self.session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return None
        return self._to_domain(row)

    async def get_all(
        self,
        skip: int = 0,
        limit: int = 50,
        status: DocumentStatus | None = None,
        customer_id: str | None = None,
    ) -> list[Document]:
        """Return a paginated, optionally filtered list of documents."""
        stmt = select(DocumentRow)
        if status is not None:
            stmt = stmt.where(DocumentRow.status == status.value)
        if customer_id is not None:
            stmt = stmt.where(DocumentRow.customer_id == customer_id)
        stmt = stmt.order_by(DocumentRow.uploaded_at.desc()).offset(skip).limit(limit)

        result = await self.session.execute(stmt)
        return [self._to_domain(r) for r in result.scalars().all()]

    async def update(self, document: Document) -> Document:
        """Update an existing document."""
        stmt = select(DocumentRow).where(DocumentRow.id == document.id)
        result = await self.session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            raise ValueError(f"Document not found: {document.id}")

        row.filename = document.filename
        row.file_path = document.file_path
        row.file_type = document.file_type
        row.file_size = document.file_size
        row.status = document.status.value if isinstance(document.status, DocumentStatus) else document.status
        row.customer_id = document.customer_id
        row.updated_at = datetime.now(timezone.utc)
        row.parsing_result_json = (
            json.dumps(document.parsing_result) if document.parsing_result else None
        )
        row.classification_json = (
            json.dumps(document.classification.model_dump())
            if hasattr(document, "classification") and document.classification
            else None
        )
        row.extraction_json = (
            json.dumps(document.extraction.model_dump())
            if hasattr(document, "extraction") and document.extraction
            else None
        )
        row.chunk_count = len(document.chunks) if hasattr(document, "chunks") and document.chunks else 0
        row.metadata_json = (
            json.dumps(document.metadata) if hasattr(document, "metadata") and document.metadata else None
        )

        await self.session.commit()
        await self.session.refresh(row)
        return self._to_domain(row)

    async def delete(self, document_id: str) -> bool:
        """Delete a document. Returns True if it existed."""
        stmt = select(DocumentRow).where(DocumentRow.id == document_id)
        result = await self.session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self.session.delete(row)
        await self.session.commit()
        return True

    async def get_pending_reviews(self) -> list[Document]:
        """Return all documents with PENDING_REVIEW status."""
        return await self.get_all(
            limit=1000, status=DocumentStatus.PENDING_REVIEW,
        )

    async def count(self, status: DocumentStatus | None = None) -> int:
        """Return the total number of documents, optionally filtered by status."""
        stmt = select(func.count()).select_from(DocumentRow)
        if status is not None:
            stmt = stmt.where(DocumentRow.status == status.value)
        result = await self.session.execute(stmt)
        return result.scalar_one()

    # ------------------------------------------------------------------
    # Mapping helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _to_row(document: Document) -> DocumentRow:
        return DocumentRow(
            id=document.id,
            filename=document.filename,
            file_path=document.file_path,
            file_type=document.file_type,
            file_size=document.file_size,
            status=document.status.value if isinstance(document.status, DocumentStatus) else document.status,
            customer_id=getattr(document, "customer_id", None),
            uploaded_at=getattr(document, "uploaded_at", datetime.now(timezone.utc)),
            updated_at=datetime.now(timezone.utc),
            parsing_result_json=(
                json.dumps(document.parsing_result)
                if hasattr(document, "parsing_result") and document.parsing_result
                else None
            ),
            classification_json=(
                json.dumps(document.classification.model_dump())
                if hasattr(document, "classification") and document.classification
                else None
            ),
            extraction_json=(
                json.dumps(document.extraction.model_dump())
                if hasattr(document, "extraction") and document.extraction
                else None
            ),
            chunk_count=len(document.chunks) if hasattr(document, "chunks") and document.chunks else 0,
            metadata_json=(
                json.dumps(document.metadata)
                if hasattr(document, "metadata") and document.metadata
                else None
            ),
        )

    @staticmethod
    def _to_domain(row: DocumentRow) -> Document:
        return Document(
            id=row.id,
            filename=row.filename,
            file_path=row.file_path,
            file_type=row.file_type,
            file_size=row.file_size,
            status=DocumentStatus(row.status) if row.status else DocumentStatus.UPLOADED,
            customer_id=row.customer_id,
            uploaded_at=row.uploaded_at,
            updated_at=row.updated_at,
            parsing_result=json.loads(row.parsing_result_json) if row.parsing_result_json else None,
            chunk_count=row.chunk_count,
        )
