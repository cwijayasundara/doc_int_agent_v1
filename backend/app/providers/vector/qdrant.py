"""Qdrant vector store provider.

Implements VectorSearchProvider using Qdrant for development environments.
Supports dense vector search with metadata filtering.
"""

import logging
from typing import Any, Dict, List, Optional

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)

from backend.app.core.models import Chunk, SearchResult
from backend.app.core.exceptions import VectorStoreError

logger = logging.getLogger(__name__)


class QdrantProvider:
    """Qdrant-based vector search provider for dev environments."""

    def __init__(self, config, embeddings=None):
        """Initialize Qdrant provider.

        Args:
            config: ProviderConfig with qdrant_url and qdrant_collection.
            embeddings: LangChain embeddings model for generating vectors.
        """
        self.config = config
        self.embeddings = embeddings
        self.collection_name = config.qdrant_collection

        try:
            self.client = QdrantClient(url=config.qdrant_url)
        except Exception as e:
            raise VectorStoreError(f"Failed to connect to Qdrant: {e}") from e

        self._ensure_collection()

    def _ensure_collection(self) -> None:
        """Create collection if it does not exist."""
        try:
            collections = self.client.get_collections().collections
            exists = any(c.name == self.collection_name for c in collections)
            if not exists:
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(
                        size=1536,
                        distance=Distance.COSINE,
                    ),
                )
                logger.info(f"Created Qdrant collection: {self.collection_name}")
        except Exception as e:
            raise VectorStoreError(
                f"Failed to ensure Qdrant collection: {e}"
            ) from e

    async def upsert(
        self,
        chunks: List[Chunk],
        document_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Embed and upsert chunks to Qdrant.

        Args:
            chunks: List of Chunk objects to store.
            document_id: Document identifier for grouping.
            metadata: Additional metadata to attach to each point.
        """
        if not chunks:
            return

        if not self.embeddings:
            raise VectorStoreError("Embeddings model not configured for Qdrant provider")

        try:
            texts = [chunk.content for chunk in chunks]
            vectors = await self.embeddings.aembed_documents(texts)

            points = []
            for chunk, vector in zip(chunks, vectors):
                payload = {
                    "chunk_id": chunk.id,
                    "document_id": document_id,
                    "content": chunk.content,
                    "chunk_type": chunk.type if hasattr(chunk, "type") else chunk.chunk_type,
                    "page_numbers": chunk.page_numbers,
                    "category": chunk.category,
                    **(chunk.metadata or {}),
                    **(metadata or {}),
                }
                points.append(
                    PointStruct(
                        id=hash(chunk.id) % (2**63),
                        vector=vector,
                        payload=payload,
                    )
                )

            self.client.upsert(
                collection_name=self.collection_name,
                points=points,
            )
            logger.info(
                f"Upserted {len(points)} chunks for document {document_id}"
            )

        except VectorStoreError:
            raise
        except Exception as e:
            raise VectorStoreError(f"Failed to upsert to Qdrant: {e}") from e

    async def search(
        self,
        query: str,
        filters: Optional[Dict[str, Any]] = None,
        top_k: int = 5,
    ) -> List[SearchResult]:
        """Search for relevant chunks using dense vector similarity.

        Args:
            query: Search query text.
            filters: Optional metadata filters (e.g., {"document_id": "abc"}).
            top_k: Maximum number of results.

        Returns:
            List of SearchResult ordered by relevance score.
        """
        if not self.embeddings:
            raise VectorStoreError("Embeddings model not configured for Qdrant provider")

        try:
            query_vector = await self.embeddings.aembed_query(query)

            # Build filter conditions
            qdrant_filter = None
            if filters:
                conditions = []
                for key, value in filters.items():
                    conditions.append(
                        FieldCondition(
                            key=key,
                            match=MatchValue(value=value),
                        )
                    )
                qdrant_filter = Filter(must=conditions)

            results = self.client.search(
                collection_name=self.collection_name,
                query_vector=query_vector,
                query_filter=qdrant_filter,
                limit=top_k,
            )

            return [
                SearchResult(
                    chunk_id=hit.payload.get("chunk_id", ""),
                    document_id=hit.payload.get("document_id", ""),
                    content=hit.payload.get("content", ""),
                    score=hit.score,
                    metadata={
                        k: v
                        for k, v in hit.payload.items()
                        if k not in ("chunk_id", "document_id", "content")
                    },
                )
                for hit in results
            ]

        except VectorStoreError:
            raise
        except Exception as e:
            raise VectorStoreError(f"Failed to search Qdrant: {e}") from e

    async def delete(self, document_id: str) -> None:
        """Delete all chunks for a document.

        Args:
            document_id: Document identifier to delete.
        """
        try:
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=Filter(
                    must=[
                        FieldCondition(
                            key="document_id",
                            match=MatchValue(value=document_id),
                        )
                    ]
                ),
            )
            logger.info(f"Deleted chunks for document {document_id}")
        except Exception as e:
            raise VectorStoreError(
                f"Failed to delete from Qdrant: {e}"
            ) from e
