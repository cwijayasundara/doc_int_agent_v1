"""Semantic chunking service adapted from doc_extraction_pipeline splitter."""

from __future__ import annotations

import re
from typing import Any

from ..core import Chunk

# PE-specific category keywords for chunk classification
_PE_CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "capital_call": ["capital call", "drawdown", "contribution", "commitment"],
    "distribution": ["distribution", "proceeds", "net asset value", "return of capital"],
    "financial_summary": ["financial summary", "balance sheet", "income statement", "cash flow"],
    "tax_information": ["k-1", "tax", "schedule", "irs", "taxpayer", "partner's share"],
    "fund_performance": ["irr", "tvpi", "dpi", "moic", "benchmark", "performance"],
    "fee_schedule": ["management fee", "carried interest", "incentive fee", "expense"],
    "investor_info": ["investor", "limited partner", "lp", "commitment", "account"],
    "table": ["table", "|", "---"],
}


class ChunkingService:
    """Two-phase chunking: structure-aware header splits then paragraph splits."""

    def __init__(self, embeddings: Any | None = None) -> None:
        self.embeddings = embeddings

    async def chunk(
        self,
        content: str,
        document_id: str,
        metadata: dict | None = None,
        min_chunk_size: int = 100,
        max_chunk_size: int = 2000,
        overlap: int = 50,
    ) -> list[Chunk]:
        """Split *content* into chunks with stable IDs.

        Phase 1: Split by markdown headers.
        Phase 2: Further split oversized sections by paragraphs.
        """
        base_meta = metadata or {}
        chunks: list[Chunk] = []

        header_sections = self._split_by_headers(content)

        if header_sections:
            for section in header_sections:
                if len(section) > max_chunk_size:
                    sub_parts = self._split_by_paragraphs(section, max_chunk_size, overlap)
                    for sub in sub_parts:
                        if len(sub) >= min_chunk_size:
                            idx = len(chunks)
                            chunks.append(self._make_chunk(
                                sub, document_id, idx, base_meta,
                            ))
                elif len(section) >= min_chunk_size:
                    idx = len(chunks)
                    chunks.append(self._make_chunk(
                        section, document_id, idx, base_meta,
                    ))
        else:
            para_parts = self._split_by_paragraphs(content, max_chunk_size, overlap)
            for part in para_parts:
                if len(part) >= min_chunk_size:
                    idx = len(chunks)
                    chunks.append(self._make_chunk(
                        part, document_id, idx, base_meta,
                    ))

        # Guarantee at least one chunk
        if not chunks and content.strip():
            chunks.append(self._make_chunk(content.strip(), document_id, 0, base_meta))

        return chunks

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _make_chunk(
        self,
        text: str,
        document_id: str,
        index: int,
        base_meta: dict,
    ) -> Chunk:
        page_numbers = self._detect_pages(text)
        return Chunk(
            id=f"{document_id}_chunk_{index}",
            content=text,
            chunk_type="section" if text.lstrip().startswith("#") else "text",
            page_numbers=page_numbers,
            category=self._classify_chunk(text),
            metadata={**base_meta, "index": index},
        )

    @staticmethod
    def _split_by_headers(content: str) -> list[str]:
        """Split content by markdown headers."""
        chunks: list[str] = []
        current: list[str] = []
        header_markers = ("# ", "## ", "### ", "#### ")

        for line in content.split("\n"):
            if any(line.startswith(m) for m in header_markers) and current:
                chunk_text = "\n".join(current).strip()
                if chunk_text:
                    chunks.append(chunk_text)
                current = [line]
            else:
                current.append(line)

        if current:
            chunk_text = "\n".join(current).strip()
            if chunk_text:
                chunks.append(chunk_text)

        return chunks

    @staticmethod
    def _split_by_paragraphs(text: str, max_size: int, overlap: int) -> list[str]:
        """Split text by double-newline paragraphs respecting *max_size*."""
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        chunks: list[str] = []
        current: list[str] = []
        current_size = 0

        for para in paragraphs:
            para_size = len(para)
            if current_size + para_size > max_size and current:
                chunks.append("\n\n".join(current))
                if overlap > 0 and current:
                    current = [current[-1], para]
                    current_size = len(current[0]) + para_size
                else:
                    current = [para]
                    current_size = para_size
            else:
                current.append(para)
                current_size += para_size

        if current:
            chunks.append("\n\n".join(current))

        return chunks

    @staticmethod
    def _classify_chunk(content: str) -> str | None:
        """Keyword-based PE category classification."""
        lower = content.lower()
        for category, keywords in _PE_CATEGORY_KEYWORDS.items():
            if any(kw in lower for kw in keywords):
                return category
        return None

    @staticmethod
    def _detect_pages(text: str) -> list[int]:
        """Extract page numbers from page-marker patterns (e.g. '--- Page 3 ---')."""
        return [int(m) for m in re.findall(r"(?:page|Page|PAGE)\s+(\d+)", text)]
