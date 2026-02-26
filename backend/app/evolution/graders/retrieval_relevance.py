"""LLM-as-judge grader: retrieval relevance.

Evaluates whether the retrieval agent found relevant chunks for the query.
Replaces the task_completion grader from the research agent.
"""

import json
import logging
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage

from backend.app.agent.prompts import RETRIEVAL_RELEVANCE_PROMPT
from backend.app.evolution.state import GraderResult

logger = logging.getLogger(__name__)


def _parse_grader_response(text: str) -> dict[str, Any]:
    """Parse JSON from grader LLM response."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        lines = [line for line in lines[1:] if not line.strip().startswith("```")]
        cleaned = "\n".join(lines)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        logger.warning("Failed to parse retrieval relevance grader response")
        return {"score": 0.5, "passed": False, "reasoning": cleaned}


def grade_retrieval_relevance(
    llm: BaseChatModel,
    query: str,
    retrieved_chunks_text: str,
) -> GraderResult:
    """Grade whether the agent retrieved relevant document chunks.

    Uses an LLM-as-judge to evaluate retrieval relevance.

    Args:
        llm: Language model for grading.
        query: The original user query.
        retrieved_chunks_text: Text representation of retrieved chunks.

    Returns:
        GraderResult with score, passed status, and reasoning.
    """
    prompt = RETRIEVAL_RELEVANCE_PROMPT.format(
        query=query,
        retrieved_chunks=retrieved_chunks_text[:4000],
    )
    response = llm.invoke([HumanMessage(content=prompt)])
    parsed = _parse_grader_response(response.content)

    score = float(parsed.get("score", 0.5))
    return GraderResult(
        name="retrieval_relevance",
        score=score,
        passed=parsed.get("passed", score >= 0.75),
        reasoning=parsed.get("reasoning", ""),
    )
