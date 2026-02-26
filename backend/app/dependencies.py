"""FastAPI dependency injection for Document Intelligence Platform v3.

Provides cached singleton instances of providers for use in API endpoints.
"""

from functools import lru_cache

from .providers.config import ProviderConfig, ProviderFactory


@lru_cache
def get_config() -> ProviderConfig:
    """Get cached provider configuration."""
    return ProviderConfig()


@lru_cache
def get_factory() -> ProviderFactory:
    """Get cached provider factory."""
    return ProviderFactory(get_config())


def get_parser():
    """Get the configured document parsing provider."""
    return get_factory().get_parser()


def get_vector_store():
    """Get the configured vector search provider."""
    return get_factory().get_vector_store()


def get_llm():
    """Get the configured LLM chat model."""
    return get_factory().get_llm()


def get_embeddings():
    """Get the configured embeddings model."""
    return get_factory().get_embeddings()
