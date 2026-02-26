"""PE Document Retrieval Agent.

Creates an AI agent that searches a vector store of PE documents
using hybrid search, metadata retrieval, and reranking tools.
Adapted from doc_extraction_pipeline agent.py for the PE domain.
"""

import json
import logging
import uuid
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import create_react_agent

from backend.app.agent.prompt_store import PromptStore
from backend.app.agent.prompts import DEFAULT_SYSTEM_PROMPT
from backend.app.core.models import ChatResponse, SearchResult
from backend.app.memory.compression import compress_memory_context
from backend.app.memory.store import MemoryStore

logger = logging.getLogger(__name__)


class RetrievalAgent:
    """PE document retrieval agent using LangGraph ReAct pattern.

    Uses hybrid search, document metadata retrieval, and reranking
    tools to find and synthesize information from PE fund documents.
    """

    def __init__(
        self,
        llm: BaseChatModel,
        vector_store: Any,
        prompt_store: PromptStore,
        memory_store: MemoryStore,
    ) -> None:
        self.llm = llm
        self.vector_store = vector_store
        self.prompt_store = prompt_store
        self.memory_store = memory_store
        self.checkpointer = MemorySaver()
        self._thread_counter = 0

        # Build tools with closure over vector_store
        self._tools = self._build_tools()

        # Build the agent
        system_prompt = self.prompt_store.get_current_prompt() or DEFAULT_SYSTEM_PROMPT
        self.agent = create_react_agent(
            model=self.llm,
            tools=self._tools,
            checkpointer=self.checkpointer,
            state_modifier=system_prompt,
        )

    def _build_tools(self) -> list:
        """Build retrieval tools with closure over vector_store."""
        vector_store = self.vector_store

        @tool
        async def hybrid_search(
            query: str,
            customer_id: str = "",
            doc_types: str = "",
            top_k: int = 10,
        ) -> str:
            """Search PE documents using hybrid vector + keyword search.

            Args:
                query: The search query string.
                customer_id: Optional customer/investor ID to filter results.
                doc_types: Optional comma-separated document types to filter
                    (e.g., "LPA,PPM,side_letter").
                top_k: Number of top results to return.

            Returns:
                JSON string of search results with chunk content and metadata.
            """
            filters = {}
            if customer_id:
                filters["customer_id"] = customer_id
            if doc_types:
                filters["doc_types"] = [dt.strip() for dt in doc_types.split(",")]

            try:
                results = await vector_store.search(
                    query=query,
                    top_k=top_k,
                    filters=filters,
                )
                return json.dumps(
                    [
                        {
                            "chunk_id": r.chunk_id,
                            "document_id": r.document_id,
                            "content": r.content,
                            "score": r.score,
                            "metadata": r.metadata,
                        }
                        for r in results
                    ],
                    indent=2,
                )
            except Exception as exc:
                logger.error("hybrid_search failed: %s", exc)
                return json.dumps({"error": str(exc)})

        @tool
        async def get_document_metadata(document_id: str) -> str:
            """Get metadata for a specific PE document.

            Args:
                document_id: The unique document identifier.

            Returns:
                JSON string with document metadata (type, customer, dates, etc.).
            """
            try:
                metadata = await vector_store.get_document_metadata(document_id)
                return json.dumps(metadata, indent=2, default=str)
            except Exception as exc:
                logger.error("get_document_metadata failed: %s", exc)
                return json.dumps({"error": str(exc)})

        @tool
        async def rerank_results(query: str, chunk_ids: str) -> str:
            """Rerank retrieved chunks by relevance to the query.

            Args:
                query: The original search query.
                chunk_ids: Comma-separated chunk IDs to rerank.

            Returns:
                JSON string of reranked results ordered by relevance.
            """
            ids = [cid.strip() for cid in chunk_ids.split(",")]
            try:
                results = await vector_store.rerank(
                    query=query,
                    chunk_ids=ids,
                )
                return json.dumps(
                    [
                        {
                            "chunk_id": r.chunk_id,
                            "document_id": r.document_id,
                            "content": r.content,
                            "score": r.score,
                            "metadata": r.metadata,
                        }
                        for r in results
                    ],
                    indent=2,
                )
            except Exception as exc:
                logger.error("rerank_results failed: %s", exc)
                return json.dumps({"error": str(exc)})

        return [hybrid_search, get_document_metadata, rerank_results]

    def _get_system_prompt(self, query: str) -> str:
        """Build system prompt with memory context injected."""
        base_prompt = self.prompt_store.get_current_prompt() or DEFAULT_SYSTEM_PROMPT
        memory_context = compress_memory_context(self.memory_store, query)
        return base_prompt.format(memory_context=memory_context)

    def rebuild_agent(self) -> None:
        """Rebuild the agent with the latest prompt from the store."""
        system_prompt = self.prompt_store.get_current_prompt() or DEFAULT_SYSTEM_PROMPT
        self.agent = create_react_agent(
            model=self.llm,
            tools=self._tools,
            checkpointer=self.checkpointer,
            state_modifier=system_prompt,
        )

    async def invoke(
        self,
        query: str,
        customer_id: str | None = None,
        thread_id: str | None = None,
    ) -> ChatResponse:
        """Send a query to the retrieval agent and get a response.

        Args:
            query: The user's question about PE documents.
            customer_id: Optional customer ID for filtering.
            thread_id: Optional thread ID for conversation continuity.

        Returns:
            ChatResponse with answer, sources, and conversation ID.
        """
        if thread_id is None:
            self._thread_counter += 1
            thread_id = f"thread_{self._thread_counter}"

        # Build message with customer context
        message_content = query
        if customer_id:
            message_content = f"[Customer: {customer_id}] {query}"

        config = {"configurable": {"thread_id": thread_id}}

        result = self.agent.invoke(
            {"messages": [HumanMessage(content=message_content)]},
            config=config,
        )

        # Extract response
        messages = result.get("messages", [])
        response_text = ""
        tool_calls = []
        sources: list[SearchResult] = []

        for msg in messages:
            if isinstance(msg, AIMessage):
                if msg.content:
                    response_text = msg.content
                if hasattr(msg, "tool_calls") and msg.tool_calls:
                    tool_calls.extend(msg.tool_calls)

        # Extract sources from hybrid_search tool call results
        for msg in messages:
            if hasattr(msg, "name") and msg.name == "hybrid_search":
                try:
                    results_data = json.loads(msg.content)
                    if isinstance(results_data, list):
                        for r in results_data[:5]:
                            sources.append(
                                SearchResult(
                                    chunk_id=r.get("chunk_id", ""),
                                    document_id=r.get("document_id", ""),
                                    content=r.get("content", "")[:500],
                                    score=r.get("score", 0.0),
                                    metadata=r.get("metadata", {}),
                                )
                            )
                except (json.JSONDecodeError, TypeError):
                    pass

        return ChatResponse(
            answer=response_text,
            sources=sources,
            conversation_id=thread_id,
        )

    async def stream(
        self,
        query: str,
        customer_id: str | None = None,
        thread_id: str | None = None,
    ):
        """Stream responses from the retrieval agent.

        Args:
            query: The user's question about PE documents.
            customer_id: Optional customer ID for filtering.
            thread_id: Optional thread ID for conversation continuity.

        Yields:
            Chunks of the response as they are generated.
        """
        if thread_id is None:
            self._thread_counter += 1
            thread_id = f"thread_{self._thread_counter}"

        message_content = query
        if customer_id:
            message_content = f"[Customer: {customer_id}] {query}"

        config = {"configurable": {"thread_id": thread_id}}

        for chunk in self.agent.stream(
            {"messages": [HumanMessage(content=message_content)]},
            config=config,
            stream_mode="values",
        ):
            yield chunk
