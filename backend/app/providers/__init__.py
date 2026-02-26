"""Provider layer for Document Intelligence Platform v3.

Exports ProviderConfig and ProviderFactory for dependency injection.
"""

from .config import ProviderConfig, ProviderFactory

__all__ = ["ProviderConfig", "ProviderFactory"]
