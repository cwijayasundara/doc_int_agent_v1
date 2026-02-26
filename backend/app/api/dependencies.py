"""FastAPI dependency injection for service layer."""

from __future__ import annotations

from functools import lru_cache

from ..core.config import Settings
from ..services import (
    ClassificationService,
    ChunkingService,
    ExtractionService,
    PipelineService,
    ReviewService,
    SchemaService,
    StorageService,
)


@lru_cache
def get_settings() -> Settings:
    return Settings()


def get_storage_service() -> StorageService:
    settings = get_settings()
    return StorageService(upload_dir=settings.upload_dir)


def get_schema_service() -> SchemaService:
    return SchemaService()


def get_classification_service():
    from ..core.config import get_llm
    return ClassificationService(llm=get_llm())


def get_extraction_service():
    from ..core.config import get_llm
    return ExtractionService(llm=get_llm())


def get_chunking_service():
    from ..core.config import get_embeddings
    return ChunkingService(embeddings=get_embeddings())


def get_review_service():
    return ReviewService()


def get_pipeline_service():
    from ..core.config import get_parser, get_llm, get_embeddings, get_vector_store
    return PipelineService(
        parser=get_parser(),
        llm=get_llm(),
        embeddings=get_embeddings(),
        vector_store=get_vector_store(),
        storage=get_storage_service(),
        review_service=get_review_service(),
        classification_service=get_classification_service(),
        extraction_service=get_extraction_service(),
        chunking_service=get_chunking_service(),
        schema_service=get_schema_service(),
    )
