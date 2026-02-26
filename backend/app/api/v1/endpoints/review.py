"""Review workflow endpoints for confidence-based human-in-the-loop."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ....core import Document, DocumentStatus, ParsingResult
from ....db import get_session
from ....db.repository import DocumentRepository
from ...dependencies import get_review_service, get_pipeline_service
from ....services import ReviewService, PipelineService

logger = logging.getLogger(__name__)

router = APIRouter()


class CorrectionRequest(BaseModel):
    corrected_content: str
    notes: str | None = None


class RejectRequest(BaseModel):
    reason: str


class ThresholdRequest(BaseModel):
    threshold: float = Field(..., ge=0.0, le=1.0)


@router.get("/pending-review", response_model=list[Document])
async def list_pending_review(session=Depends(get_session)):
    """List documents needing human review."""
    repo = DocumentRepository(session)
    return await repo.list(filters={"status": DocumentStatus.PENDING_REVIEW})


@router.get("/{document_id}/parsing", response_model=ParsingResult)
async def get_parsing_result(document_id: str, session=Depends(get_session)):
    """Get parsing result with confidence data for review UI."""
    repo = DocumentRepository(session)
    doc = await repo.get(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if not doc.parsing_result:
        raise HTTPException(status_code=404, detail="No parsing result available")
    return doc.parsing_result


@router.put("/{document_id}/parsing/correct", response_model=ParsingResult)
async def submit_correction(
    document_id: str,
    body: CorrectionRequest,
    review_svc: ReviewService = Depends(get_review_service),
    session=Depends(get_session),
):
    """Save user corrections to parsed content."""
    repo = DocumentRepository(session)
    doc = await repo.get(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    updated = await review_svc.submit_correction(
        document_id=document_id,
        corrected_content=body.corrected_content,
        notes=body.notes,
        session=session,
    )
    logger.info("Correction submitted for document %s", document_id)
    return updated


@router.post("/{document_id}/approve", response_model=Document)
async def approve_document(
    document_id: str,
    review_svc: ReviewService = Depends(get_review_service),
    pipeline: PipelineService = Depends(get_pipeline_service),
    session=Depends(get_session),
):
    """Approve document and trigger downstream processing."""
    repo = DocumentRepository(session)
    doc = await repo.get(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    await review_svc.approve_document(document_id, session=session)
    doc = await pipeline.process_approved_document(document_id, session=session)
    logger.info("Document %s approved and processing started", document_id)
    return doc


@router.post("/{document_id}/reject", response_model=Document)
async def reject_document(
    document_id: str,
    body: RejectRequest,
    review_svc: ReviewService = Depends(get_review_service),
    session=Depends(get_session),
):
    """Reject document and request re-parse."""
    repo = DocumentRepository(session)
    doc = await repo.get(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    doc = await review_svc.reject_document(
        document_id, reason=body.reason, session=session
    )
    logger.info("Document %s rejected: %s", document_id, body.reason)
    return doc


@router.put("/settings/confidence-threshold")
async def update_confidence_threshold(
    body: ThresholdRequest,
    review_svc: ReviewService = Depends(get_review_service),
):
    """Update the confidence threshold for automatic approval."""
    await review_svc.update_threshold(body.threshold)
    return {"threshold": body.threshold}


@router.get("/settings/confidence-threshold")
async def get_confidence_threshold(
    review_svc: ReviewService = Depends(get_review_service),
):
    """Get current confidence threshold."""
    threshold = review_svc.get_threshold()
    return {"threshold": threshold}
