"""Azure Document Intelligence parsing provider.

Uses Azure AI Document Intelligence (formerly Form Recognizer) for
production-grade document parsing with native confidence scores.
"""

import logging
from pathlib import Path
from typing import Any, Dict, List, Union

from backend.app.core.models import PageResult, ParsedResult, TableResult
from backend.app.core.exceptions import ParsingError

logger = logging.getLogger(__name__)


class AzureDocIntelProvider:
    """Azure Document Intelligence parsing provider for production environments."""

    def __init__(self, config):
        """Initialize with provider configuration.

        Args:
            config: ProviderConfig with azure_doc_intel_endpoint and azure_doc_intel_key.
        """
        self.config = config
        if not config.azure_doc_intel_endpoint or not config.azure_doc_intel_key:
            raise ParsingError(
                "azure_doc_intel_endpoint and azure_doc_intel_key are required "
                "for Azure Document Intelligence provider."
            )

        from azure.ai.documentintelligence import DocumentIntelligenceClient
        from azure.core.credentials import AzureKeyCredential

        self.client = DocumentIntelligenceClient(
            endpoint=config.azure_doc_intel_endpoint,
            credential=AzureKeyCredential(config.azure_doc_intel_key),
        )

    async def parse(
        self,
        file_path: Union[str, Path],
        **options,
    ) -> ParsedResult:
        """Parse a document using Azure Document Intelligence.

        Args:
            file_path: Path to the document file.
            **options: Additional options (model_id, features, etc.).

        Returns:
            ParsedResult with content, native confidence scores, and metadata.

        Raises:
            ParsingError: If parsing fails.
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise ParsingError(f"File not found: {file_path}")

        model_id = options.get("model_id", "prebuilt-layout")

        try:
            with open(file_path, "rb") as f:
                file_content = f.read()

            from azure.ai.documentintelligence.models import AnalyzeDocumentRequest

            poller = self.client.begin_analyze_document(
                model_id=model_id,
                body=AnalyzeDocumentRequest(bytes_source=file_content),
                output_content_format="markdown",
            )
            result = poller.result()

            # Extract markdown content
            content_markdown = result.content if result.content else ""

            # Extract per-page content and confidence
            pages = []
            page_word_confidences: Dict[int, List[float]] = {}
            paragraph_confidences: List[float] = []
            table_cell_confidences: List[float] = []

            if result.pages:
                for page in result.pages:
                    page_num = page.page_number

                    # Collect word-level confidences per page
                    word_confs = []
                    if page.words:
                        for word in page.words:
                            if word.confidence is not None:
                                word_confs.append(word.confidence)
                    page_word_confidences[page_num] = word_confs

                    page_conf = (
                        sum(word_confs) / len(word_confs) if word_confs else 0.9
                    )

                    pages.append(
                        PageResult(
                            page_number=page_num,
                            content="",
                            confidence=page_conf,
                        )
                    )

            # Extract paragraph confidences
            if result.paragraphs:
                for para in result.paragraphs:
                    if hasattr(para, "confidence") and para.confidence is not None:
                        paragraph_confidences.append(para.confidence)

            # Extract tables with confidence
            table_results = []
            if result.tables:
                for table in result.tables:
                    headers = []
                    rows: List[List[str]] = []
                    html_parts = ["<table>"]

                    if table.cells:
                        max_row = max(c.row_index for c in table.cells) + 1
                        max_col = max(c.column_index for c in table.cells) + 1
                        grid = [[""] * max_col for _ in range(max_row)]

                        for cell in table.cells:
                            grid[cell.row_index][cell.column_index] = (
                                cell.content if cell.content else ""
                            )
                            if cell.confidence is not None:
                                table_cell_confidences.append(cell.confidence)

                        # First row as headers
                        if max_row > 0:
                            headers = grid[0]
                            html_parts.append(
                                "<thead><tr>"
                                + "".join(f"<th>{h}</th>" for h in headers)
                                + "</tr></thead>"
                            )

                        # Remaining rows
                        html_parts.append("<tbody>")
                        for row_idx in range(1, max_row):
                            rows.append(grid[row_idx])
                            html_parts.append(
                                "<tr>"
                                + "".join(f"<td>{c}</td>" for c in grid[row_idx])
                                + "</tr>"
                            )
                        html_parts.append("</tbody>")

                    html_parts.append("</table>")

                    # Build markdown table
                    md_lines = []
                    if headers:
                        md_lines.append(
                            "| " + " | ".join(headers) + " |"
                        )
                        md_lines.append(
                            "|" + "|".join(["---"] * len(headers)) + "|"
                        )
                    for row in rows:
                        md_lines.append(
                            "| " + " | ".join(row) + " |"
                        )

                    table_results.append(
                        TableResult(
                            content="\n".join(md_lines),
                            html="\n".join(html_parts),
                            headers=headers,
                            rows=rows,
                            confidence=(
                                sum(table_cell_confidences) / len(table_cell_confidences)
                                if table_cell_confidences
                                else 0.9
                            ),
                        )
                    )

            # Compute aggregate confidence
            # 0.3 * mean(page_scores) + 0.5 * mean(paragraph_scores) + 0.2 * mean(table_cell_scores)
            page_scores = [p.confidence for p in pages] if pages else [0.9]
            para_scores = paragraph_confidences if paragraph_confidences else [0.9]
            table_scores = table_cell_confidences if table_cell_confidences else [0.9]

            mean_page = sum(page_scores) / len(page_scores)
            mean_para = sum(para_scores) / len(para_scores)
            mean_table = sum(table_scores) / len(table_scores)

            aggregate_confidence = (
                0.3 * mean_page + 0.5 * mean_para + 0.2 * mean_table
            )
            aggregate_confidence = max(0.0, min(1.0, aggregate_confidence))

            page_confidences = [p.confidence for p in pages]

            # Build HTML from tables
            content_html = "\n".join(t.html for t in table_results)

            return ParsedResult(
                content_markdown=content_markdown,
                content_html=content_html,
                raw_text=content_markdown,
                pages=pages,
                tables=table_results,
                aggregate_confidence=aggregate_confidence,
                field_confidences={
                    "page_mean": mean_page,
                    "paragraph_mean": mean_para,
                    "table_cell_mean": mean_table,
                },
                page_confidences=page_confidences,
                metadata={
                    "provider": "azure_doc_intelligence",
                    "model_id": model_id,
                    "page_count": len(pages),
                },
            )

        except ParsingError:
            raise
        except Exception as e:
            logger.error(f"Azure Document Intelligence parsing failed: {e}")
            raise ParsingError(
                f"Azure Document Intelligence parsing failed: {e}"
            ) from e
