"""LlamaParse document parsing provider.

Wraps the LlamaCloud API for document parsing in development environments.
Adapted from doc_extraction_pipeline LlamaParseWrapper.
"""

import csv
import io
import logging
from pathlib import Path
from typing import Any, Union

from llama_cloud import LlamaCloud

from backend.app.core.models import PageResult, ParsedResult, TableResult
from backend.app.core.exceptions import ParsingError

logger = logging.getLogger(__name__)


class LlamaParseProvider:
    """LlamaParse-based document parsing provider for dev environments."""

    def __init__(self, config):
        """Initialize with provider configuration.

        Args:
            config: ProviderConfig with llama_cloud_api_key and llama_parse_tier.
        """
        self.config = config
        if not config.llama_cloud_api_key:
            raise ParsingError(
                "llama_cloud_api_key is required for LlamaParse provider. "
                "Set LLAMA_CLOUD_API_KEY environment variable."
            )
        self.client = LlamaCloud(api_key=config.llama_cloud_api_key)

    async def parse(
        self,
        file_path: Union[str, Path],
        **options,
    ) -> ParsedResult:
        """Parse a document using LlamaParse.

        Args:
            file_path: Path to the document file.
            **options: Additional options (tier, multimodal, etc.).

        Returns:
            ParsedResult with content, confidence scores, and metadata.

        Raises:
            ParsingError: If parsing fails.
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise ParsingError(f"File not found: {file_path}")

        tier = options.get("tier", self.config.llama_parse_tier)

        try:
            with open(file_path, "rb") as f:
                file_content = f.read()

            parse_options = {
                "tier": tier,
                "version": "latest",
                "upload_file": (file_path.name, file_content),
                "expand": ["markdown", "text", "items"],
            }

            result = self.client.parsing.parse(**parse_options)

            # Extract markdown content from pages
            markdown_content = ""
            text_content = ""
            page_count = 1

            if result.markdown and hasattr(result.markdown, "pages") and result.markdown.pages:
                markdown_parts = []
                for page in result.markdown.pages:
                    if hasattr(page, "markdown") and page.markdown:
                        markdown_parts.append(page.markdown)
                markdown_content = "\n\n".join(markdown_parts)
                page_count = len(result.markdown.pages)

            if result.text and hasattr(result.text, "pages") and result.text.pages:
                text_parts = []
                for page in result.text.pages:
                    if hasattr(page, "text") and page.text:
                        text_parts.append(page.text)
                text_content = "\n\n".join(text_parts)

            # Fallback: build from items if markdown is empty
            tables_found = []
            if not markdown_content and result.items:
                if hasattr(result.items, "pages") and result.items.pages:
                    md_parts = []
                    for page in result.items.pages:
                        if hasattr(page, "items") and page.items:
                            for item in page.items:
                                if hasattr(item, "md") and item.md:
                                    md_parts.append(item.md)
                                elif hasattr(item, "value") and item.value:
                                    md_parts.append(item.value)
                                elif hasattr(item, "csv") and item.csv:
                                    table_md = self._csv_to_markdown_table(item.csv)
                                    md_parts.append(table_md)
                                    tables_found.append(item.csv)
                    markdown_content = "\n\n".join(md_parts)

            if not text_content:
                text_content = markdown_content

            # Heuristic confidence scoring
            confidence = self._compute_heuristic_confidence(
                markdown_content, page_count, len(tables_found) > 0
            )

            # Build page results
            pages = []
            for i in range(page_count):
                pages.append(
                    PageResult(
                        page_number=i + 1,
                        content="",
                        confidence=confidence,
                    )
                )

            # Build table results
            table_results = []
            for csv_content in tables_found:
                table_results.append(
                    TableResult(
                        content=self._csv_to_markdown_table(csv_content),
                        html="",
                        headers=[],
                        rows=[],
                        confidence=confidence,
                    )
                )

            page_confidences = [confidence] * page_count

            return ParsedResult(
                content_markdown=markdown_content,
                content_html="",
                raw_text=text_content,
                pages=pages,
                tables=table_results,
                aggregate_confidence=confidence,
                field_confidences={},
                page_confidences=page_confidences,
                metadata={
                    "provider": "llamaparse",
                    "tier": tier,
                    "page_count": page_count,
                    "job_id": result.job.id if result.job else None,
                },
            )

        except ParsingError:
            raise
        except Exception as e:
            logger.error(f"LlamaParse parsing failed: {e}")
            raise ParsingError(f"LlamaParse parsing failed: {e}") from e

    def _compute_heuristic_confidence(
        self,
        content: str,
        page_count: int,
        has_tables: bool,
    ) -> float:
        """Compute heuristic confidence score for LlamaParse output.

        Base confidence 0.85, penalize for low chars/page, bonus for tables.
        """
        confidence = 0.85

        if page_count > 0:
            chars_per_page = len(content) / page_count
            if chars_per_page < 200:
                confidence -= 0.15

        if has_tables:
            confidence += 0.05

        return max(0.0, min(1.0, confidence))

    def _csv_to_markdown_table(self, csv_content: str) -> str:
        """Convert CSV content to a markdown table."""
        lines = csv_content.strip().split("\n")
        if not lines:
            return ""

        reader = csv.reader(io.StringIO(csv_content))
        rows = list(reader)
        if not rows:
            return ""

        header = rows[0]
        md_lines = []
        md_lines.append("| " + " | ".join(str(cell) for cell in header) + " |")
        md_lines.append("|" + "|".join(["---"] * len(header)) + "|")

        for row in rows[1:]:
            while len(row) < len(header):
                row.append("")
            md_lines.append(
                "| " + " | ".join(str(cell) for cell in row[: len(header)]) + " |"
            )

        return "\n".join(md_lines)
