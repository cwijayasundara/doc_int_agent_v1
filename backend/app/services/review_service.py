"""Confidence-based review workflow service."""

from __future__ import annotations

from datetime import datetime, timezone

from ..core import (
    Document,
    DocumentStatus,
    ParsedResult,
    ParsingResult,
    ReviewError,
)


class _ProviderConfigLike:
    """Minimal structural typing for ProviderConfig."""
    parsing_confidence_threshold: float


class ReviewService:
    """Manages the confidence-based human-in-the-loop review workflow."""

    def __init__(self, config: _ProviderConfigLike) -> None:
        self.config = config

    async def evaluate_confidence(
        self,
        parsed_result: ParsedResult,
        document_id: str,
    ) -> ParsingResult:
        """Compare aggregate confidence against the configured threshold.

        Returns a ParsingResult with status 'auto_approved' or 'pending_review'.
        """
        threshold = self.config.parsing_confidence_threshold
        confidence = parsed_result.aggregate_confidence

        if confidence >= threshold:
            status = "auto_approved"
        else:
            status = "pending_review"

        return ParsingResult(
            document_id=document_id,
            original_content=parsed_result.markdown,
            aggregate_confidence=confidence,
            page_results=parsed_result.pages,
            status=status,
        )

    async def get_pending_reviews(
        self,
        documents: list[Document],
    ) -> list[Document]:
        """Filter documents with PENDING_REVIEW status.

        In a full deployment this would query a database; here it accepts
        a pre-loaded list for in-memory filtering.
        """
        return [d for d in documents if d.status == DocumentStatus.PENDING_REVIEW]

    async def submit_correction(
        self,
        parsing_result: ParsingResult,
        corrected_content: str,
        notes: str | None = None,
    ) -> ParsingResult:
        """Apply a human correction to a ParsingResult."""
        parsing_result.corrected_content = corrected_content
        parsing_result.correction_notes = notes
        parsing_result.status = "corrected"
        return parsing_result

    async def approve_document(self, document: Document) -> Document:
        """Mark a document as APPROVED and record the review timestamp."""
        document.status = DocumentStatus.APPROVED
        document.updated_at = datetime.now(timezone.utc)
        return document

    async def reject_document(
        self,
        document: Document,
        reason: str,
    ) -> Document:
        """Reject a document, resetting it to UPLOADED for re-parsing."""
        document.status = DocumentStatus.UPLOADED
        document.updated_at = datetime.now(timezone.utc)
        return document

    async def update_threshold(self, threshold: float) -> float:
        """Update the confidence threshold. Returns the new value."""
        if not 0.0 <= threshold <= 1.0:
            raise ReviewError(
                f"Threshold must be between 0.0 and 1.0, got {threshold}"
            )
        self.config.parsing_confidence_threshold = threshold
        return threshold
