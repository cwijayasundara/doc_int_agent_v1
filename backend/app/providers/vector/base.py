"""Base protocol for vector search providers."""

from backend.app.core.interfaces import VectorSearchProvider
from backend.app.core.models import SearchResult

__all__ = ["VectorSearchProvider", "SearchResult"]
