"""Search and conversational Q&A endpoints."""

from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ....core import SearchResult, ChatResponse
from ....core.config import get_vector_store, get_llm

logger = logging.getLogger(__name__)

router = APIRouter()


class HybridSearchRequest(BaseModel):
    query: str
    customer_id: str | None = None
    doc_types: list[str] | None = None
    top_k: int = Field(default=10, ge=1, le=100)


class ChatRequest(BaseModel):
    query: str
    conversation_id: str | None = None
    customer_id: str | None = None
    doc_types: list[str] | None = None


class RerankRequest(BaseModel):
    query: str
    chunk_ids: list[str]


@router.post("/hybrid", response_model=list[SearchResult])
async def hybrid_search(
    body: HybridSearchRequest,
    vector_store=Depends(get_vector_store),
):
    """Perform hybrid (semantic + keyword) search across document chunks."""
    filters = {}
    if body.customer_id:
        filters["customer_id"] = body.customer_id
    if body.doc_types:
        filters["doc_types"] = body.doc_types

    results = await vector_store.search(
        query=body.query,
        top_k=body.top_k,
        filters=filters,
    )
    logger.info("Hybrid search: %d results for '%s'", len(results), body.query[:50])
    return results


@router.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    vector_store=Depends(get_vector_store),
    llm=Depends(get_llm),
):
    """Conversational Q&A over document corpus using RAG."""
    conversation_id = body.conversation_id or str(uuid.uuid4())

    filters = {}
    if body.customer_id:
        filters["customer_id"] = body.customer_id
    if body.doc_types:
        filters["doc_types"] = body.doc_types

    # Retrieve relevant chunks
    results = await vector_store.search(
        query=body.query,
        top_k=8,
        filters=filters,
    )

    # Build context from retrieved chunks
    context_parts = []
    for i, r in enumerate(results, 1):
        context_parts.append(f"[Source {i}] {r.content}")
    context = "\n\n".join(context_parts)

    # Generate answer using LLM
    prompt = (
        "You are a helpful Private Equity document analyst. "
        "Answer the user's question based on the provided context. "
        "Cite sources using [Source N] notation. "
        "If the context does not contain enough information, say so.\n\n"
        f"## Context\n{context}\n\n"
        f"## Question\n{body.query}"
    )

    response = await llm.ainvoke(prompt)
    answer = response.content if hasattr(response, "content") else str(response)

    logger.info("Chat query answered (conversation: %s)", conversation_id)
    return ChatResponse(
        answer=answer,
        sources=results,
        conversation_id=conversation_id,
    )


@router.post("/rerank", response_model=list[SearchResult])
async def rerank(
    body: RerankRequest,
    vector_store=Depends(get_vector_store),
):
    """Rerank search results by relevance to query."""
    results = await vector_store.rerank(
        query=body.query,
        chunk_ids=body.chunk_ids,
    )
    logger.info("Reranked %d chunks for '%s'", len(results), body.query[:50])
    return results
