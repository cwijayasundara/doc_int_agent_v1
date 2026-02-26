"""LLM-as-judge grader: answer accuracy.

Evaluates the accuracy and quality of the retrieval agent's answer
against the source PE documents. Replaces the quality grader from
the research agent.
"""

import json
import logging
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage

from backend.app.agent.prompts import ANSWER_ACCURACY_PROMPT
from backend.app.evolution.state import GraderResult

logger = logging.getLogger(__name__)


def _parse_accuracy_response(text: str) -> dict[str, Any]:
    """Parse JSON from accuracy grader LLM response."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        lines = [line for line in lines[1:] if not line.strip().startswith("```")]
        cleaned = "\n".join(lines)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        logger.warning("Failed to parse answer accuracy grader response")
        return {"overall_score": 0.5, "reasoning": cleaned}


def grade_answer_accuracy(
    llm: BaseChatModel,
    query: str,
    answer: str,
    source_chunks: str,
) -> GraderResult:
    """Grade the accuracy of the agent's answer against source documents.

    Uses an LLM-as-judge to evaluate accuracy, completeness, grounding,
    and clarity.

    Args:
        llm: Language model for grading.
        query: The original user query.
        answer: The agent's generated answer.
        source_chunks: Text of source chunks used by the agent.

    Returns:
        GraderResult with overall accuracy score.
    """
    prompt = ANSWER_ACCURACY_PROMPT.format(
        query=query,
        answer=answer[:4000],
        source_chunks=source_chunks[:4000],
    )
    response = llm.invoke([HumanMessage(content=prompt)])
    parsed = _parse_accuracy_response(response.content)

    score = float(parsed.get("overall_score", 0.5))
    return GraderResult(
        name="answer_accuracy",
        score=round(score, 3),
        passed=score >= 0.75,
        reasoning=parsed.get("reasoning", ""),
    )
