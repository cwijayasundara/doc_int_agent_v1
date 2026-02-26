"""Base protocol for LLM providers.

Note: The ProviderFactory already handles LLM creation via langchain_openai,
so this protocol is mainly for documentation and type checking.
"""

from typing import Protocol, runtime_checkable

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel


@runtime_checkable
class LLMProvider(Protocol):
    """Protocol for LLM providers."""

    def get_chat_model(self) -> BaseChatModel:
        """Return the configured chat model."""
        ...

    def get_embeddings(self) -> Embeddings:
        """Return the configured embeddings model."""
        ...
