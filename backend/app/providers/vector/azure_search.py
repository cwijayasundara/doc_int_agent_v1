"""Azure AI Search vector store provider.

Implements VectorSearchProvider using Azure AI Search for production environments.
Supports hybrid search: BM25 text search + HNSW vector search with RRF fusion.
"""

import logging
from typing import Any, Dict, List, Optional

from backend.app.core.models import Chunk, SearchResult
from backend.app.core.exceptions import VectorStoreError

logger = logging.getLogger(__name__)


class AzureSearchProvider:
    """Azure AI Search vector store provider for production environments."""

    def __init__(self, config, embeddings=None):
        """Initialize Azure AI Search provider.

        Args:
            config: ProviderConfig with azure_search_endpoint, azure_search_key, azure_search_index.
            embeddings: LangChain embeddings model for generating vectors.
        """
        self.config = config
        self.embeddings = embeddings
        self.index_name = config.azure_search_index

        if not config.azure_search_endpoint or not config.azure_search_key:
            raise VectorStoreError(
                "azure_search_endpoint and azure_search_key are required "
                "for Azure AI Search provider."
            )

        from azure.core.credentials import AzureKeyCredential
        from azure.search.documents import SearchClient
        from azure.search.documents.indexes import SearchIndexClient

        credential = AzureKeyCredential(config.azure_search_key)

        self.search_client = SearchClient(
            endpoint=config.azure_search_endpoint,
            index_name=self.index_name,
            credential=credential,
        )
        self.index_client = SearchIndexClient(
            endpoint=config.azure_search_endpoint,
            credential=credential,
        )

        self._ensure_index()

    def _ensure_index(self) -> None:
        """Create search index if it does not exist."""
        try:
            existing = [idx.name for idx in self.index_client.list_indexes()]
            if self.index_name in existing:
                return

            from azure.search.documents.indexes.models import (
                HnswAlgorithmConfiguration,
                SearchableField,
                SearchField,
                SearchFieldDataType,
                SearchIndex,
                SimpleField,
                VectorSearch,
                VectorSearchProfile,
            )

            fields = [
                SimpleField(
                    name="id",
                    type=SearchFieldDataType.String,
                    key=True,
                    filterable=True,
                ),
                SimpleField(
                    name="chunk_id",
                    type=SearchFieldDataType.String,
                    filterable=True,
                ),
                SimpleField(
                    name="document_id",
                    type=SearchFieldDataType.String,
                    filterable=True,
                ),
                SearchableField(
                    name="content",
                    type=SearchFieldDataType.String,
                    analyzer_name="en.microsoft",
                ),
                SimpleField(
                    name="chunk_type",
                    type=SearchFieldDataType.String,
                    filterable=True,
                ),
                SimpleField(
                    name="category",
                    type=SearchFieldDataType.String,
                    filterable=True,
                ),
                SearchField(
                    name="embedding",
                    type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                    searchable=True,
                    vector_search_dimensions=1536,
                    vector_search_profile_name="default-vector-profile",
                ),
            ]

            vector_search = VectorSearch(
                algorithms=[
                    HnswAlgorithmConfiguration(name="default-hnsw"),
                ],
                profiles=[
                    VectorSearchProfile(
                        name="default-vector-profile",
                        algorithm_configuration_name="default-hnsw",
                    ),
                ],
            )

            index = SearchIndex(
                name=self.index_name,
                fields=fields,
                vector_search=vector_search,
            )
            self.index_client.create_index(index)
            logger.info(f"Created Azure Search index: {self.index_name}")

        except Exception as e:
            raise VectorStoreError(
                f"Failed to ensure Azure Search index: {e}"
            ) from e

    async def upsert(
        self,
        chunks: List[Chunk],
        document_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Upload document chunks with embeddings to Azure AI Search.

        Args:
            chunks: List of Chunk objects to store.
            document_id: Document identifier for grouping.
            metadata: Additional metadata to attach.
        """
        if not chunks:
            return

        if not self.embeddings:
            raise VectorStoreError(
                "Embeddings model not configured for Azure Search provider"
            )

        try:
            texts = [chunk.content for chunk in chunks]
            vectors = await self.embeddings.aembed_documents(texts)

            documents = []
            for chunk, vector in zip(chunks, vectors):
                doc = {
                    "id": chunk.id,
                    "chunk_id": chunk.id,
                    "document_id": document_id,
                    "content": chunk.content,
                    "chunk_type": chunk.chunk_type,
                    "category": chunk.category or "",
                    "embedding": vector,
                }
                documents.append(doc)

            self.search_client.upload_documents(documents=documents)
            logger.info(
                f"Upserted {len(documents)} chunks for document {document_id}"
            )

        except VectorStoreError:
            raise
        except Exception as e:
            raise VectorStoreError(
                f"Failed to upsert to Azure Search: {e}"
            ) from e

    async def search(
        self,
        query: str,
        filters: Optional[Dict[str, Any]] = None,
        top_k: int = 5,
    ) -> List[SearchResult]:
        """Hybrid search: BM25 text + HNSW vector with RRF fusion.

        Args:
            query: Search query text.
            filters: Optional metadata filters (e.g., {"document_id": "abc"}).
            top_k: Maximum number of results.

        Returns:
            List of SearchResult ordered by relevance score.
        """
        if not self.embeddings:
            raise VectorStoreError(
                "Embeddings model not configured for Azure Search provider"
            )

        try:
            from azure.search.documents.models import VectorizedQuery

            query_vector = await self.embeddings.aembed_query(query)

            vector_query = VectorizedQuery(
                vector=query_vector,
                k_nearest_neighbors=top_k,
                fields="embedding",
            )

            # Build OData filter
            filter_expr = None
            if filters:
                parts = []
                for key, value in filters.items():
                    parts.append(f"{key} eq '{value}'")
                filter_expr = " and ".join(parts)

            results = self.search_client.search(
                search_text=query,
                vector_queries=[vector_query],
                filter=filter_expr,
                query_type="semantic",
                top=top_k,
            )

            search_results = []
            for result in results:
                search_results.append(
                    SearchResult(
                        chunk_id=result.get("chunk_id", ""),
                        document_id=result.get("document_id", ""),
                        content=result.get("content", ""),
                        score=result.get("@search.score", 0.0),
                        metadata={
                            "chunk_type": result.get("chunk_type", ""),
                            "category": result.get("category", ""),
                        },
                    )
                )

            return search_results

        except VectorStoreError:
            raise
        except Exception as e:
            raise VectorStoreError(
                f"Failed to search Azure Search: {e}"
            ) from e

    async def delete(self, document_id: str) -> None:
        """Delete all chunks for a document by document_id filter.

        Args:
            document_id: Document identifier to delete.
        """
        try:
            # Search for all documents with this document_id
            results = self.search_client.search(
                search_text="*",
                filter=f"document_id eq '{document_id}'",
                select=["id"],
            )

            docs_to_delete = [{"id": r["id"]} for r in results]
            if docs_to_delete:
                self.search_client.delete_documents(documents=docs_to_delete)
                logger.info(
                    f"Deleted {len(docs_to_delete)} chunks for document {document_id}"
                )

        except Exception as e:
            raise VectorStoreError(
                f"Failed to delete from Azure Search: {e}"
            ) from e
