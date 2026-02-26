"""Document processing endpoints -- parse, classify, extract, chunk, full pipeline."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ....core import (
    Document,
    DocumentStatus,
    ParsingResult,
    Classification,
    ExtractionResult,
    Chunk,
)
from ....db import get_session
from ....db.repository import DocumentRepository
from ...dependencies import (
    get_pipeline_service,
    get_classification_service,
    get_extraction_service,
    get_chunking_service,
)
from ....services import (
    PipelineService,
    ClassificationService,
    ExtractionService,
    ChunkingService,
)

logger = logging.getLogger(__name__)

router = APIRouter()


class ExtractRequest(BaseModel):
    schema_name: str | None = None


@router.post("/{document_id}/parse", response_model=ParsingResult)
async def parse_document(
    document_id: str,
    pipeline: PipelineService = Depends(get_pipeline_service),
    session=Depends(get_session),
):
    """Trigger parsing for a document. Returns result with confidence."""
    repo = DocumentRepository(session)
    doc = await repo.get(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    result = await pipeline.parse_document(document_id, session=session)
    logger.info("Parsed document %s (confidence: %.2f)", document_id, result.aggregate_confidence)
    return result


@router.post("/{document_id}/classify", response_model=Classification)
async def classify_document(
    document_id: str,
    classifier: ClassificationService = Depends(get_classification_service),
    session=Depends(get_session),
):
    """Classify document content into a PE document type."""
    repo = DocumentRepository(session)
    doc = await repo.get(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    content = ""
    if doc.parsing_result:
        content = doc.parsing_result.active_content
    if not content:
        raise HTTPException(status_code=400, detail="Document must be parsed before classification")

    result = await classifier.classify(content)
    logger.info("Classified document %s as %s", document_id, result.document_type)
    return result


@router.post("/{document_id}/extract", response_model=ExtractionResult)
async def extract_document(
    document_id: str,
    body: ExtractRequest | None = None,
    extractor: ExtractionService = Depends(get_extraction_service),
    session=Depends(get_session),
):
    """Extract structured data from document."""
    repo = DocumentRepository(session)
    doc = await repo.get(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    content = ""
    if doc.parsing_result:
        content = doc.parsing_result.active_content
    if not content:
        raise HTTPException(status_code=400, detail="Document must be parsed before extraction")

    schema_name = body.schema_name if body else None
    result = await extractor.extract(content, schema_name=schema_name)
    logger.info("Extracted document %s (schema: %s)", document_id, schema_name)
    return result


@router.post("/{document_id}/chunk", response_model=list[Chunk])
async def chunk_document(
    document_id: str,
    chunker: ChunkingService = Depends(get_chunking_service),
    session=Depends(get_session),
):
    """Split document into semantic chunks."""
    repo = DocumentRepository(session)
    doc = await repo.get(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    content = ""
    if doc.parsing_result:
        content = doc.parsing_result.active_content
    if not content:
        raise HTTPException(status_code=400, detail="Document must be parsed before chunking")

    chunks = await chunker.chunk(content, document_id)
    logger.info("Chunked document %s into %d chunks", document_id, len(chunks))
    return chunks


@router.post("/{document_id}/process", response_model=Document)
async def process_document(
    document_id: str,
    pipeline: PipelineService = Depends(get_pipeline_service),
    session=Depends(get_session),
):
    """Run full pipeline: parse -> review check -> classify -> extract -> chunk -> vectorize."""
    repo = DocumentRepository(session)
    doc = await repo.get(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Parse first; pipeline decides if it goes to review or proceeds
    parsing_result = await pipeline.parse_document(document_id, session=session)

    # Re-fetch document to get updated status
    doc = await repo.get(document_id)
    if doc.status == DocumentStatus.PENDING_REVIEW:
        logger.info("Document %s requires review (confidence: %.2f)", document_id, parsing_result.aggregate_confidence)
        return doc

    doc = await pipeline.process_approved_document(document_id, session=session)
    logger.info("Document %s fully processed", document_id)
    return doc


@router.post("/{document_id}/reprocess", response_model=Document)
async def reprocess_document(
    document_id: str,
    pipeline: PipelineService = Depends(get_pipeline_service),
    session=Depends(get_session),
):
    """Re-run full pipeline from scratch."""
    repo = DocumentRepository(session)
    doc = await repo.get(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    doc = await pipeline.reprocess_document(document_id, session=session)
    logger.info("Reprocessed document %s", document_id)
    return doc
