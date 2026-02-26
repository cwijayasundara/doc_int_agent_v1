"""Domain models for Document Intelligence Platform v3.

Adapted from doc_extraction_pipeline models with PE-specific extensions
for parsing, classification, extraction, vector search, and chat.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class DocumentStatus(str, Enum):
    """Document lifecycle status."""
    UPLOADED = "uploaded"
    PARSING = "parsing"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    PROCESSING = "processing"
    COMPLETED = "completed"
    ERROR = "error"


class PageResult(BaseModel):
    """Parsed content for a single page."""
    page_number: int = Field(..., description="1-indexed page number")
    content: str = Field(default="", description="Page content as markdown")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Page-level confidence")
    tables: List[dict] = Field(default_factory=list, description="Tables found on this page")


class TableResult(BaseModel):
    """Extracted table data."""
    content: str = Field(default="", description="Table as markdown")
    html: str = Field(default="", description="Table as HTML")
    headers: List[str] = Field(default_factory=list, description="Column headers")
    rows: List[List[str]] = Field(default_factory=list, description="Table rows")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Table extraction confidence")


class ParsedResult(BaseModel):
    """Result from document parsing provider."""
    content_markdown: str = Field(default="", description="Full document as markdown")
    content_html: str = Field(default="", description="Full document as HTML")
    raw_text: str = Field(default="", description="Plain text without formatting")
    pages: List[PageResult] = Field(default_factory=list, description="Per-page results")
    tables: List[TableResult] = Field(default_factory=list, description="Extracted tables")
    aggregate_confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Overall parsing confidence")
    field_confidences: Dict[str, float] = Field(default_factory=dict, description="Per-field confidence scores")
    page_confidences: List[float] = Field(default_factory=list, description="Per-page confidence scores")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Provider-specific metadata")


class ParsingResult(BaseModel):
    """Parsing result with human-in-the-loop review support."""
    document_id: str = Field(..., description="Associated document ID")
    original_content: str = Field(default="", description="Original parsed markdown content")
    corrected_content: Optional[str] = Field(default=None, description="Human-corrected content")
    content_html: str = Field(default="", description="HTML representation")
    aggregate_confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    field_confidences: Dict[str, float] = Field(default_factory=dict)
    page_confidences: List[float] = Field(default_factory=list)
    status: str = Field(default="pending", description="Review status: pending, approved, corrected")
    reviewed_at: Optional[datetime] = Field(default=None, description="When review was completed")
    correction_notes: Optional[str] = Field(default=None, description="Notes from human reviewer")

    @property
    def active_content(self) -> str:
        """Return corrected content if available, otherwise original."""
        return self.corrected_content if self.corrected_content else self.original_content


class Document(BaseModel):
    """Core document model representing an uploaded document."""
    id: str = Field(..., description="Unique document identifier")
    filename: str = Field(..., description="Original filename")
    file_path: str = Field(..., description="Storage path")
    file_type: str = Field(..., description="File extension/MIME type")
    file_size: int = Field(default=0, description="File size in bytes")
    status: DocumentStatus = Field(default=DocumentStatus.UPLOADED)
    customer_id: Optional[str] = Field(default=None, description="Customer/investor identifier")
    uploaded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    parsing_result: Optional[ParsingResult] = Field(default=None)
    classification: Optional[Dict[str, Any]] = Field(default=None)
    extraction: Optional[Dict[str, Any]] = Field(default=None)
    chunk_count: int = Field(default=0, description="Number of chunks created")
    metadata: Dict[str, Any] = Field(default_factory=dict)


class Chunk(BaseModel):
    """A semantic chunk of document content for vector storage."""
    id: str = Field(..., description="Unique chunk identifier")
    content: str = Field(..., description="Chunk text content")
    chunk_type: str = Field(default="text", description="Type: text, table, figure, etc.")
    page_numbers: List[int] = Field(default_factory=list, description="Source page numbers")
    category: Optional[str] = Field(default=None, description="Classification category")
    metadata: Dict[str, Any] = Field(default_factory=dict)
    embedding: Optional[List[float]] = Field(default=None, exclude=True)


class Classification(BaseModel):
    """Document classification result."""
    document_type: str = Field(..., description="Primary document type")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Classification confidence")
    reasoning: Optional[str] = Field(default=None, description="Explanation for classification")
    secondary_types: List[str] = Field(default_factory=list, description="Additional applicable types")
    labels: Dict[str, float] = Field(default_factory=dict, description="All label scores")


class ExtractionField(BaseModel):
    """A single extracted field with optional grounding."""
    name: str
    value: Any
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    grounding: Optional[str] = Field(default=None, description="Source text reference")


class ExtractionResult(BaseModel):
    """Structured extraction results."""
    fields: Dict[str, Any] = Field(default_factory=dict)
    raw_fields: List[ExtractionField] = Field(default_factory=list)
    schema_name: Optional[str] = Field(default=None)
    extraction_confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class SearchResult(BaseModel):
    """Result from vector similarity search."""
    chunk_id: str = Field(..., description="Matched chunk ID")
    document_id: str = Field(..., description="Source document ID")
    content: str = Field(..., description="Chunk content")
    score: float = Field(..., description="Relevance score")
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ChatMessage(BaseModel):
    """A single chat message."""
    role: str = Field(..., description="Message role: user, assistant, system")
    content: str = Field(..., description="Message content")


class ChatResponse(BaseModel):
    """Response from the chat/RAG endpoint."""
    answer: str = Field(..., description="Generated answer")
    sources: List[SearchResult] = Field(default_factory=list, description="Source chunks used")
    conversation_id: str = Field(..., description="Conversation tracking ID")
