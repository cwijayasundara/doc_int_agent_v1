"""Document CRUD endpoints."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from fastapi.responses import FileResponse

from ....core import Document, DocumentStatus, DocumentNotFoundError
from ....db import get_session
from ....db.repository import DocumentRepository
from ...dependencies import get_storage_service, get_pipeline_service
from ....services import StorageService, PipelineService

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/upload", response_model=Document)
async def upload_document(
    file: UploadFile = File(...),
    customer_id: str | None = None,
    storage: StorageService = Depends(get_storage_service),
    session=Depends(get_session),
):
    """Upload a document for processing."""
    document_id = str(uuid.uuid4())

    file_path = await storage.save_file(file, document_id)
    file_type = storage.get_file_type(file.filename)

    document = Document(
        id=document_id,
        filename=file.filename,
        file_path=file_path,
        file_type=file_type,
        file_size=file.size or 0,
        status=DocumentStatus.UPLOADED,
        customer_id=customer_id,
        uploaded_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )

    repo = DocumentRepository(session)
    await repo.create(document)
    logger.info("Uploaded document %s (%s)", document_id, file.filename)
    return document


@router.get("/", response_model=list[Document])
async def list_documents(
    status: DocumentStatus | None = None,
    customer_id: str | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    session=Depends(get_session),
):
    """List documents with optional filters."""
    repo = DocumentRepository(session)
    filters = {}
    if status:
        filters["status"] = status
    if customer_id:
        filters["customer_id"] = customer_id
    return await repo.list(filters=filters, skip=skip, limit=limit)


@router.get("/stats")
async def document_stats(session=Depends(get_session)):
    """Return document counts by status."""
    repo = DocumentRepository(session)
    return await repo.count_by_status()


@router.get("/{document_id}", response_model=Document)
async def get_document(document_id: str, session=Depends(get_session)):
    """Get a single document by ID."""
    repo = DocumentRepository(session)
    doc = await repo.get(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@router.get("/{document_id}/file")
async def serve_document_file(
    document_id: str,
    storage: StorageService = Depends(get_storage_service),
    session=Depends(get_session),
):
    """Serve the original uploaded file."""
    repo = DocumentRepository(session)
    doc = await repo.get(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    file_path = await storage.get_file_path(document_id, doc.filename)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found on disk")

    return FileResponse(
        path=str(file_path),
        filename=doc.filename,
        media_type="application/octet-stream",
    )


@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    storage: StorageService = Depends(get_storage_service),
    pipeline: PipelineService = Depends(get_pipeline_service),
    session=Depends(get_session),
):
    """Delete a document, its vector chunks, and the stored file."""
    repo = DocumentRepository(session)
    doc = await repo.get(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    await pipeline.delete_document(document_id)
    await storage.delete_file(document_id, doc.filename)
    await repo.delete(document_id)

    logger.info("Deleted document %s", document_id)
    return {"status": "deleted", "document_id": document_id}
