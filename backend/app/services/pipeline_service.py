"""Pipeline orchestrator -- runs downstream steps after document approval."""

from __future__ import annotations

import logging

from langchain_core.language_models import BaseChatModel

from ..core import (
    Document,
    DocumentStatus,
    DocumentParsingProvider,
    VectorSearchProvider,
    ParsedResult,
    ParsingResult,
)
from .classification_service import ClassificationService
from .extraction_service import ExtractionService
from .chunking_service import ChunkingService
from .review_service import ReviewService
from .storage_service import StorageService

logger = logging.getLogger(__name__)


class PipelineService:
    """Orchestrates parse -> review -> classify -> extract -> chunk -> vectorise."""

    def __init__(
        self,
        parser: DocumentParsingProvider,
        vector_store: VectorSearchProvider,
        llm: BaseChatModel,
        embeddings,
        config,
    ) -> None:
        self.parser = parser
        self.vector_store = vector_store
        self.llm = llm
        self.embeddings = embeddings
        self.config = config

        # Compose internal services
        self.review_service = ReviewService(config)
        self.classification_service = ClassificationService(llm)
        self.extraction_service = ExtractionService(llm)
        self.chunking_service = ChunkingService(embeddings)
        self.storage_service = StorageService()

    # ------------------------------------------------------------------
    # Phase 1 -- Parsing + confidence review
    # ------------------------------------------------------------------

    async def parse_document(self, document: Document) -> ParsingResult:
        """Parse a document and evaluate confidence.

        If confidence is below threshold the document enters PENDING_REVIEW
        and processing pauses until a human approves or corrects it.
        """
        document.status = DocumentStatus.PARSING
        logger.info("Parsing document %s", document.id)

        parsed: ParsedResult = await self.parser.parse(document.file_path)
        parsing_result = await self.review_service.evaluate_confidence(
            parsed, document.id,
        )

        if parsing_result.status == "pending_review":
            document.status = DocumentStatus.PENDING_REVIEW
            logger.info("Document %s requires review (confidence %.2f)",
                        document.id, parsing_result.aggregate_confidence)
        else:
            document.status = DocumentStatus.APPROVED
            logger.info("Document %s auto-approved (confidence %.2f)",
                        document.id, parsing_result.aggregate_confidence)

        return parsing_result

    # ------------------------------------------------------------------
    # Phase 2 -- Post-approval processing
    # ------------------------------------------------------------------

    async def process_approved_document(
        self,
        document: Document,
        parsing_result: ParsingResult,
    ) -> Document:
        """Run classify -> extract -> chunk -> vectorise on approved content.

        Uses ParsingResult.active_content so human corrections are honoured.
        """
        document.status = DocumentStatus.PROCESSING
        content = parsing_result.active_content
        logger.info("Processing approved document %s", document.id)

        # 1. Classify
        classification = await self.classification_service.classify(content)
        document.classification = classification
        logger.info("Classified %s as %s (%.2f)",
                    document.id, classification.document_type,
                    classification.confidence)

        # 2. Extract
        try:
            extraction = await self.extraction_service.auto_extract(
                content, classification.document_type,
            )
            document.extraction = extraction
        except ValueError:
            logger.warning("No schema for type %s -- skipping extraction",
                           classification.document_type)

        # 3. Chunk
        chunks = await self.chunking_service.chunk(
            content, document.id,
            metadata={"doc_type": classification.document_type},
        )
        document.chunks = chunks

        # 4. Vectorise
        await self.vector_store.upsert(
            chunks=chunks,
            doc_id=document.id,
            metadata={"doc_type": classification.document_type},
        )

        document.status = DocumentStatus.COMPLETED
        logger.info("Document %s processing completed (%d chunks)",
                    document.id, len(chunks))
        return document

    # ------------------------------------------------------------------
    # Convenience helpers
    # ------------------------------------------------------------------

    async def reprocess_document(self, document: Document) -> Document:
        """Re-run the full pipeline from parsing."""
        parsing_result = await self.parse_document(document)
        if document.status == DocumentStatus.APPROVED:
            return await self.process_approved_document(document, parsing_result)
        return document

    async def delete_document(self, document_id: str) -> None:
        """Remove a document from the vector store and local storage."""
        await self.vector_store.delete(document_id)
        storage = self.storage_service
        for filename in await storage.list_files(document_id):
            await storage.delete_file(document_id, filename)
        logger.info("Deleted document %s", document_id)
