"""Base protocol for document parsing providers."""

from backend.app.core.interfaces import DocumentParsingProvider
from backend.app.core.models import ParsedResult

__all__ = ["DocumentParsingProvider", "ParsedResult"]
