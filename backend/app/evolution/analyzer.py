"""Trajectory analyzer LangGraph workflow.

Runs three graders sequentially (retrieval relevance, efficiency, answer accuracy)
and classifies trajectories as successful, partial, or failed.
"""

import json
import logging
from typing import Any

from langchain_core.language_models import BaseChatModel
from langgraph.graph import END, START, StateGraph

from .graders.answer_accuracy import grade_answer_accuracy
from .graders.efficiency import grade_efficiency
from .graders.retrieval_relevance import grade_retrieval_relevance
from .state import AnalysisResult, AnalyzerState, GraderResult, Trajectory

logger = logging.getLogger(__name__)

# Classification thresholds
SUCCESSFUL_THRESHOLD = 0.75
PARTIAL_THRESHOLD = 0.5
MIN_PASS_COUNT = 2
MIN_AVERAGE_SCORE = 0.6


def classify_trajectory(grader_results: list[GraderResult]) -> tuple[str, float]:
    """Classify a trajectory based on grader results.

    Pass criteria: >= 2 of 3 graders pass AND average score >= 0.6

    Returns:
        (classification, average_score)
    """
    if not grader_results:
        return "failed", 0.0

    scores = [g["score"] for g in grader_results]
    avg_score = sum(scores) / len(scores)
    pass_count = sum(1 for g in grader_results if g["passed"])

    if pass_count >= MIN_PASS_COUNT and avg_score >= MIN_AVERAGE_SCORE:
        if avg_score >= SUCCESSFUL_THRESHOLD:
            return "successful", round(avg_score, 3)
        return "partial", round(avg_score, 3)

    if avg_score >= PARTIAL_THRESHOLD:
        return "partial", round(avg_score, 3)

    return "failed", round(avg_score, 3)


def _extract_chunks_text(trajectory: Trajectory) -> str:
    """Extract retrieved chunks text from tool calls for grading."""
    chunks_text_parts = []
    for tc in trajectory.tool_calls:
        if tc.get("name") == "hybrid_search" and tc.get("output"):
            try:
                results = json.loads(tc["output"])
                if isinstance(results, list):
                    for r in results:
                        chunks_text_parts.append(
                            f"[{r.get('document_id', 'unknown')}] "
                            f"{r.get('content', '')[:500]}"
                        )
            except (json.JSONDecodeError, TypeError):
                chunks_text_parts.append(tc["output"][:1000])
    return "\n\n".join(chunks_text_parts) if chunks_text_parts else trajectory.output[:2000]


def build_analyzer_graph(llm: BaseChatModel) -> StateGraph:
    """Build the trajectory analyzer as a LangGraph StateGraph.

    Workflow: grade_retrieval_relevance -> grade_efficiency -> grade_answer_accuracy -> classify
    """

    def node_grade_retrieval_relevance(state: AnalyzerState) -> dict[str, Any]:
        traj = state["trajectory"]
        chunks_text = _extract_chunks_text(traj)
        result = grade_retrieval_relevance(llm, traj.task, chunks_text)
        return {"retrieval_relevance": result}

    def node_grade_efficiency(state: AnalyzerState) -> dict[str, Any]:
        traj = state["trajectory"]
        result = grade_efficiency(traj.metrics)
        return {"efficiency": result}

    def node_grade_answer_accuracy(state: AnalyzerState) -> dict[str, Any]:
        traj = state["trajectory"]
        chunks_text = _extract_chunks_text(traj)
        result = grade_answer_accuracy(llm, traj.task, traj.output, chunks_text)
        return {"answer_accuracy": result}

    def node_classify(state: AnalyzerState) -> dict[str, Any]:
        grader_results = [
            state["retrieval_relevance"],
            state["efficiency"],
            state["answer_accuracy"],
        ]
        classification, avg_score = classify_trajectory(grader_results)
        return {"classification": classification, "average_score": avg_score}

    graph = StateGraph(AnalyzerState)
    graph.add_node("grade_retrieval_relevance", node_grade_retrieval_relevance)
    graph.add_node("grade_efficiency", node_grade_efficiency)
    graph.add_node("grade_answer_accuracy", node_grade_answer_accuracy)
    graph.add_node("classify", node_classify)

    graph.add_edge(START, "grade_retrieval_relevance")
    graph.add_edge("grade_retrieval_relevance", "grade_efficiency")
    graph.add_edge("grade_efficiency", "grade_answer_accuracy")
    graph.add_edge("grade_answer_accuracy", "classify")
    graph.add_edge("classify", END)

    return graph


def analyze_trajectory(llm: BaseChatModel, trajectory: Trajectory) -> AnalysisResult:
    """Analyze a single trajectory through the grading pipeline.

    Returns:
        AnalysisResult with classification and grader scores.
    """
    graph = build_analyzer_graph(llm)
    compiled = graph.compile()

    initial_state: AnalyzerState = {
        "trajectory": trajectory,
        "retrieval_relevance": GraderResult(name="", score=0, passed=False, reasoning=""),
        "efficiency": GraderResult(name="", score=0, passed=False, reasoning=""),
        "answer_accuracy": GraderResult(name="", score=0, passed=False, reasoning=""),
        "classification": "",
        "average_score": 0.0,
    }

    result = compiled.invoke(initial_state)

    return AnalysisResult(
        run_id=trajectory.run_id,
        task=trajectory.task,
        classification=result["classification"],
        average_score=result["average_score"],
        grader_results=[
            result["retrieval_relevance"],
            result["efficiency"],
            result["answer_accuracy"],
        ],
        output=trajectory.output,
        tool_calls=trajectory.tool_calls,
    )
