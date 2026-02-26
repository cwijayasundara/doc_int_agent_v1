"""LLM-based content classifier for PE document types."""

from __future__ import annotations

from langchain_core.language_models import BaseChatModel
from pydantic import BaseModel, Field

from ..core import Classification, ClassificationRule, PE_CLASSIFICATION_RULES


class _ClassificationOutput(BaseModel):
    """Structured output schema for the classification LLM call."""

    document_type: str = Field(description="The classified PE document type.")
    confidence: float = Field(
        description="Confidence score between 0.0 and 1.0.",
        ge=0.0,
        le=1.0,
    )
    reasoning: str = Field(description="Brief explanation for the classification.")


class ClassificationService:
    """Classifies document content into PE document types using an LLM."""

    def __init__(self, llm: BaseChatModel) -> None:
        self.llm = llm

    async def classify(
        self,
        content: str,
        rules: list[ClassificationRule] | None = None,
    ) -> Classification:
        """Classify *content* into a PE document type.

        Args:
            content: Document text (markdown or plain text).
            rules: Optional classification rules. Falls back to PE defaults.

        Returns:
            Classification with document_type, confidence, and reasoning.
        """
        if rules is None:
            rules = PE_CLASSIFICATION_RULES

        prompt = self._build_classification_prompt(content, rules)
        structured_llm = self.llm.with_structured_output(_ClassificationOutput)
        result: _ClassificationOutput = await structured_llm.ainvoke(prompt)

        return Classification(
            document_type=result.document_type,
            confidence=result.confidence,
            reasoning=result.reasoning,
        )

    def _build_classification_prompt(
        self,
        content: str,
        rules: list[ClassificationRule],
    ) -> str:
        """Build the classification prompt from content and rules."""
        rules_text = "\n".join(
            f"- {r.document_type}: {r.description} (keywords: {', '.join(r.keywords)})"
            for r in rules
        )

        return (
            "You are a Private Equity document classifier. "
            "Classify the following document into one of the given types.\n\n"
            f"## Document Types\n{rules_text}\n\n"
            f"## Document Content (first 4000 chars)\n{content[:4000]}\n\n"
            "Respond with the document_type, a confidence score (0-1), "
            "and brief reasoning."
        )
