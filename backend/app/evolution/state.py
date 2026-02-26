"""LangGraph state schemas for the evolution pipeline.

Defines TypedDict state contracts used by the analyzer, orchestrator,
and other LangGraph workflows. Includes inline Trajectory dataclass
(no separate tracing module needed).
"""

from dataclasses import dataclass, field
from typing import Any, TypedDict


@dataclass
class TrajectoryMetrics:
    """Efficiency metrics for a trajectory."""

    total_tokens: int = 0
    total_steps: int = 0
    latency_seconds: float = 0.0
    tool_call_count: int = 0


@dataclass
class Trajectory:
    """A complete retrieval agent run trajectory."""

    run_id: str
    task: str = ""
    output: str = ""
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    metrics: TrajectoryMetrics = field(default_factory=TrajectoryMetrics)
    status: str = "completed"

    @property
    def is_successful(self) -> bool:
        return self.status == "completed" and bool(self.output)


class GraderResult(TypedDict):
    """Result from a single grader."""

    name: str
    score: float
    passed: bool
    reasoning: str


class AnalysisResult(TypedDict):
    """Aggregated analysis of a single trajectory."""

    run_id: str
    task: str
    classification: str  # "successful", "partial", "failed"
    average_score: float
    grader_results: list[GraderResult]
    output: str
    tool_calls: list[dict[str, Any]]


class AnalyzerState(TypedDict):
    """State for the trajectory analyzer LangGraph workflow."""

    trajectory: Trajectory
    retrieval_relevance: GraderResult
    efficiency: GraderResult
    answer_accuracy: GraderResult
    classification: str
    average_score: float


class EvolutionMetrics(TypedDict):
    """Metrics for a single evolution cycle."""

    cycle: int
    avg_score: float
    skills_learned: int
    prompt_version: int
    memories_stored: int
    trajectories_analyzed: int


class OrchestratorState(TypedDict):
    """State for the top-level evolution orchestrator."""

    tasks: list[str]
    current_cycle: int
    max_cycles: int
    trajectories: list[Trajectory]
    analysis_results: list[AnalysisResult]
    cycle_metrics: list[EvolutionMetrics]
    prompt_version: int
    should_continue: bool
