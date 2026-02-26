"""Core domain models and enums for Document Intelligence Platform v3."""

from .models import (
    DocumentStatus,
    PageResult,
    TableResult,
    ParsedResult,
    ParsingResult,
    Document,
    Chunk,
    Classification,
    ExtractionField,
    ExtractionResult,
    SearchResult,
    ChatMessage,
    ChatResponse,
)
from .pe_models import PEDocumentType, PE_SCHEMA_REGISTRY, PE_CLASSIFICATION_RULES
from .exceptions import (
    DocumentNotFoundError,
    ParsingError,
    ClassificationError,
    ExtractionError,
    VectorStoreError,
    ReviewError,
    EvolutionError,
    ProviderError,
)
from .interfaces import DocumentParsingProvider, VectorSearchProvider, ClassificationRule

__all__ = [
    "DocumentStatus",
    "PageResult",
    "TableResult",
    "ParsedResult",
    "ParsingResult",
    "Document",
    "Chunk",
    "Classification",
    "ExtractionField",
    "ExtractionResult",
    "SearchResult",
    "ChatMessage",
    "ChatResponse",
    "PEDocumentType",
    "PE_SCHEMA_REGISTRY",
    "PE_CLASSIFICATION_RULES",
    "DocumentNotFoundError",
    "ParsingError",
    "ClassificationError",
    "ExtractionError",
    "VectorStoreError",
    "ReviewError",
    "EvolutionError",
    "ProviderError",
    "DocumentParsingProvider",
    "VectorSearchProvider",
    "ClassificationRule",
]
