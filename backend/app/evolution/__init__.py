"""Self-evolving retrieval agent evolution engine.

Provides trajectory analysis, grading, skill extraction, prompt optimization,
and the top-level evolution orchestrator loop.
"""

from .analyzer import analyze_trajectory
from .orchestrator import build_orchestrator_graph, run_evolution
from .prompt_optimizer import optimize_prompt
from .skill_extractor import extract_skills_from_batch
from .state import (
    AnalysisResult,
    AnalyzerState,
    EvolutionMetrics,
    GraderResult,
    OrchestratorState,
    Trajectory,
    TrajectoryMetrics,
)

__all__ = [
    "AnalysisResult",
    "AnalyzerState",
    "EvolutionMetrics",
    "GraderResult",
    "OrchestratorState",
    "Trajectory",
    "TrajectoryMetrics",
    "analyze_trajectory",
    "build_orchestrator_graph",
    "extract_skills_from_batch",
    "optimize_prompt",
    "run_evolution",
]
