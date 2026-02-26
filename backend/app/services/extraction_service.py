"""LangChain function-calling based extractor for PE documents."""

from __future__ import annotations

import logging

from langchain_core.language_models import BaseChatModel
from pydantic import BaseModel

from ..core import ExtractionResult, PE_SCHEMA_REGISTRY

logger = logging.getLogger(__name__)


class ExtractionService:
    """Extracts structured data from document content via LLM function calling."""

    def __init__(self, llm: BaseChatModel) -> None:
        self.llm = llm

    async def extract(
        self,
        content: str,
        schema: type[BaseModel],
        doc_type: str | None = None,
    ) -> ExtractionResult:
        """Extract structured fields from *content* using *schema*.

        Args:
            content: Document text.
            schema: Pydantic model defining the extraction target.
            doc_type: Optional document type hint for prompt context.

        Returns:
            ExtractionResult with extracted fields.
        """
        prompt = self._build_extraction_prompt(content, schema, doc_type)
        structured_llm = self.llm.with_structured_output(schema)
        result: BaseModel = await structured_llm.ainvoke(prompt)

        fields = result.model_dump()
        return ExtractionResult(
            fields=fields,
            raw_fields=fields,
            schema_name=schema.__name__,
        )

    async def auto_extract(
        self,
        content: str,
        doc_type: str,
    ) -> ExtractionResult:
        """Look up the PE schema for *doc_type* and run extraction.

        Args:
            content: Document text.
            doc_type: PE document type key (e.g. 'K1_TAX').

        Returns:
            ExtractionResult with extracted fields.

        Raises:
            ValueError: If no schema is registered for *doc_type*.
        """
        schema = PE_SCHEMA_REGISTRY.get(doc_type)
        if schema is None:
            raise ValueError(f"No schema registered for document type: {doc_type}")
        return await self.extract(content, schema, doc_type)

    @staticmethod
    def _build_extraction_prompt(
        content: str,
        schema: type[BaseModel],
        doc_type: str | None,
    ) -> str:
        type_hint = f" (type: {doc_type})" if doc_type else ""
        return (
            f"Extract structured data from the following Private Equity document{type_hint}. "
            "Return all fields defined in the schema. "
            "If a field cannot be found in the document, use null.\n\n"
            f"## Document Content\n{content}\n"
        )
