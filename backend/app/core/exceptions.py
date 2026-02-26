"""Custom exceptions for Document Intelligence Platform v3."""


class DocumentNotFoundError(Exception):
    """Raised when a document cannot be found."""
    pass


class ParsingError(Exception):
    """Raised when document parsing fails."""
    pass


class ClassificationError(Exception):
    """Raised when document classification fails."""
    pass


class ExtractionError(Exception):
    """Raised when structured data extraction fails."""
    pass


class VectorStoreError(Exception):
    """Raised when vector store operations fail."""
    pass


class ReviewError(Exception):
    """Raised when human-in-the-loop review operations fail."""
    pass


class EvolutionError(Exception):
    """Raised when prompt evolution or grading operations fail."""
    pass


class ProviderError(Exception):
    """Raised when a provider-level operation fails."""
    pass
