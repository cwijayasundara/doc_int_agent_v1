"""Protocol classes defining provider contracts.

Adapted from doc_extraction_pipeline interfaces with PE-specific
extensions for parsing, vector search, and classification.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol, Union, runtime_checkable

from pydantic import BaseModel

from .models import ParsedResult, SearchResult


class ClassificationRule(BaseModel):
    """Rule for document classification."""
    label: str
    description: str
    keywords: List[str] = []


@runtime_checkable
class DocumentParsingProvider(Protocol):
    """Protocol for document parsing providers.

    Implementations: LlamaParseProvider (dev), AzureDocIntelProvider (prod).
    """

    async def parse(
        self,
        file_path: Union[str, Path],
        **options,
    ) -> ParsedResult:
        """Parse a document and return structured parsing result.

        Args:
            file_path: Path to the document file.
            **options: Provider-specific parsing options.

        Returns:
            ParsedResult with content, confidence scores, and metadata.
        """
        ...


@runtime_checkable
class VectorSearchProvider(Protocol):
    """Protocol for vector search providers.

    Implementations: QdrantProvider (dev), AzureSearchProvider (prod).
    """

    async def upsert(
        self,
        chunks: list,
        document_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Upsert document chunks into the vector store.

        Args:
            chunks: List of Chunk objects to store.
            document_id: Document identifier for grouping.
            metadata: Additional metadata to attach.
        """
        ...

    async def search(
        self,
        query: str,
        filters: Optional[Dict[str, Any]] = None,
        top_k: int = 5,
    ) -> List[SearchResult]:
        """Search for relevant chunks.

        Args:
            query: Search query text.
            filters: Optional metadata filters.
            top_k: Maximum number of results.

        Returns:
            List of SearchResult ordered by relevance.
        """
        ...

    async def delete(self, document_id: str) -> None:
        """Delete all chunks for a document.

        Args:
            document_id: Document identifier to delete.
        """
        ...
