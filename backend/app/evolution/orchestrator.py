"""Top-level evolution orchestrator.

Implements the main evolution loop as a LangGraph workflow:
run_batch -> analyze -> reflect -> compress_memories -> extract_skills
-> optimize_prompt -> aggregate_metrics -> [continue/end]

No LangSmith trace fetching - uses local trajectories from agent runs.
"""

import asyncio
import logging
import time
import uuid
from pathlib import Path
from typing import Any

from langchain_core.language_models import BaseChatModel
from langgraph.graph import END, START, StateGraph

from backend.app.agent.prompt_store import PromptStore
from backend.app.agent.prompts import DEFAULT_SYSTEM_PROMPT
from backend.app.agent.retrieval_agent import RetrievalAgent
from backend.app.evolution.analyzer import analyze_trajectory
from backend.app.evolution.prompt_optimizer import optimize_prompt
from backend.app.evolution.skill_extractor import (
    discover_skills,
    extract_skills_from_batch,
)
from backend.app.evolution.state import (
    AnalysisResult,
    EvolutionMetrics,
    OrchestratorState,
    Trajectory,
    TrajectoryMetrics,
)
from backend.app.memory.compression import consolidate_episodic, deduplicate_semantic
from backend.app.memory.reflection import reflect_and_store
from backend.app.memory.store import MemoryStore

logger = logging.getLogger(__name__)

# Plateau detection
MIN_IMPROVEMENT = 0.05
PLATEAU_CYCLES = 2


def _run_single_query(
    agent: RetrievalAgent,
    query: str,
) -> dict[str, Any]:
    """Run the retrieval agent on a single query and return the result."""
    start_time = time.time()
    try:
        result = asyncio.get_event_loop().run_until_complete(
            agent.invoke(query=query)
        )
        latency = time.time() - start_time
        return {
            "query": query,
            "output": result.answer,
            "sources": [s.model_dump() for s in result.sources],
            "status": "completed",
            "latency": latency,
        }
    except RuntimeError:
        # No event loop running, create one
        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(agent.invoke(query=query))
            latency = time.time() - start_time
            return {
                "query": query,
                "output": result.answer,
                "sources": [s.model_dump() for s in result.sources],
                "status": "completed",
                "latency": latency,
            }
        finally:
            loop.close()
    except Exception as exc:
        latency = time.time() - start_time
        logger.error("Agent failed on query '%s': %s", query[:50], exc)
        return {
            "query": query,
            "output": str(exc),
            "sources": [],
            "status": "error",
            "latency": latency,
        }


def build_orchestrator_graph(
    llm: BaseChatModel,
    agent: RetrievalAgent,
    prompt_store: PromptStore,
    memory_store: MemoryStore,
    skills_dir: Path = Path("data/skills"),
    compression_similarity_threshold: float = 0.7,
) -> StateGraph:
    """Build the evolution orchestrator as a LangGraph StateGraph."""

    def node_run_batch(state: OrchestratorState) -> dict[str, Any]:
        """Run the retrieval agent on all queries in the batch."""
        tasks = state["tasks"]
        cycle = state["current_cycle"]
        logger.info("")
        logger.info("=" * 60)
        logger.info("  CYCLE %d  |  Running %d queries  |  prompt v%d",
                     cycle, len(tasks), state.get("prompt_version", 0))
        logger.info("=" * 60)

        trajectories = []
        for i, query in enumerate(tasks, 1):
            logger.info("[%d/%d] Running: %s", i, len(tasks), query[:80])
            result = _run_single_query(agent, query)
            logger.info("[%d/%d] Status: %s  (output: %d chars)",
                        i, len(tasks), result["status"], len(result["output"]))

            run_id = str(uuid.uuid4())
            # Build tool call records from sources
            tool_calls = []
            if result["sources"]:
                tool_calls.append({
                    "name": "hybrid_search",
                    "args": {"query": query},
                    "output": str(result["sources"]),
                })

            traj = Trajectory(
                run_id=run_id,
                task=result["query"],
                output=result["output"],
                tool_calls=tool_calls,
                metrics=TrajectoryMetrics(
                    latency_seconds=result.get("latency", 0.0),
                    tool_call_count=len(tool_calls),
                ),
                status=result["status"],
            )
            trajectories.append(traj)

        return {"trajectories": trajectories}

    def node_analyze(state: OrchestratorState) -> dict[str, Any]:
        """Analyze all trajectories through the grading pipeline."""
        logger.info("--- Analyze Trajectories ---")
        analyses: list[AnalysisResult] = []
        for traj in state["trajectories"]:
            analysis = analyze_trajectory(llm, traj)
            analyses.append(analysis)

            graders = analysis["grader_results"]
            grader_summary = "  ".join(
                f"{g['name']}={g['score']:.2f}({'PASS' if g['passed'] else 'FAIL'})"
                for g in graders
            )
            logger.info(
                "  [%s] %s -> %s (avg=%.3f)  |  %s",
                traj.run_id[:8],
                traj.task[:50],
                analysis["classification"].upper(),
                analysis["average_score"],
                grader_summary,
            )

        classifications = [a["classification"] for a in analyses]
        logger.info(
            "Analysis summary: %d successful, %d partial, %d failed",
            classifications.count("successful"),
            classifications.count("partial"),
            classifications.count("failed"),
        )
        return {"analysis_results": analyses}

    def node_reflect(state: OrchestratorState) -> dict[str, Any]:
        """Run reflection on each trajectory and store memories."""
        logger.info("--- Reflect & Store Memories ---")
        for analysis in state["analysis_results"]:
            grader_dict = {
                "average_score": analysis["average_score"],
                "classification": analysis["classification"],
                "graders": analysis["grader_results"],
            }
            reflect_and_store(
                llm=llm,
                memory_store=memory_store,
                run_id=analysis["run_id"],
                task=analysis["task"],
                output=analysis["output"],
                tool_calls=analysis["tool_calls"],
                grader_results=grader_dict,
            )
        total_ep = memory_store.count("episodic")
        total_sem = memory_store.count("semantic")
        logger.info("Memory totals: %d episodic, %d semantic", total_ep, total_sem)
        return {}

    def node_compress_memories(state: OrchestratorState) -> dict[str, Any]:
        """Compress memories: deduplicate semantic and consolidate old episodic."""
        logger.info("--- Compress Memories ---")
        deduped = deduplicate_semantic(
            memory_store,
            threshold=compression_similarity_threshold,
        )
        consolidated = consolidate_episodic(
            memory_store,
            current_cycle=state["current_cycle"],
        )
        logger.info(
            "Compressed memories: %d semantic deduplicated, %d episodic consolidated",
            deduped, consolidated,
        )
        return {}

    def node_extract_skills(state: OrchestratorState) -> dict[str, Any]:
        """Extract skills from successful trajectories."""
        logger.info("--- Extract Skills ---")
        analyses = state["analysis_results"]
        created = extract_skills_from_batch(llm, analyses, skills_dir)
        if created:
            for p in created:
                logger.info("  NEW SKILL: %s", p.stem)
        logger.info("Skills extracted this cycle: %d", len(created))
        return {}

    def node_optimize_prompt(state: OrchestratorState) -> dict[str, Any]:
        """Optimize the prompt based on failure analysis."""
        logger.info("--- Optimize Prompt ---")
        old_version = prompt_store.get_latest_version_number()
        new_version = optimize_prompt(llm, prompt_store, state["analysis_results"])
        if new_version != old_version:
            new_prompt = prompt_store.get_current_prompt()
            logger.info(
                "Prompt upgraded: v%d -> v%d (%d chars)",
                old_version, new_version, len(new_prompt),
            )
            logger.info("  Preview: %s...", new_prompt[:150].replace("\n", " "))
            # Rebuild agent with new prompt
            agent.rebuild_agent()
        else:
            logger.info("Prompt unchanged (v%d) - no failures to optimize against", old_version)
        return {"prompt_version": new_version}

    def node_aggregate_metrics(state: OrchestratorState) -> dict[str, Any]:
        """Aggregate metrics for the current cycle."""
        analyses = state["analysis_results"]
        scores = [a["average_score"] for a in analyses]
        avg_score = sum(scores) / len(scores) if scores else 0.0

        skills_count = len(discover_skills(skills_dir))

        metrics = EvolutionMetrics(
            cycle=state["current_cycle"],
            avg_score=round(avg_score, 3),
            skills_learned=skills_count,
            prompt_version=state.get("prompt_version", 0),
            memories_stored=memory_store.count("episodic") + memory_store.count("semantic"),
            trajectories_analyzed=len(analyses),
        )

        cycle_metrics = [*state.get("cycle_metrics", []), metrics]
        new_cycle = state["current_cycle"] + 1

        # Determine if we should continue
        should_continue = new_cycle < state["max_cycles"]

        # Plateau detection: stop if improvement < 5% for 2 consecutive cycles
        if len(cycle_metrics) >= PLATEAU_CYCLES + 1:
            recent = cycle_metrics[-PLATEAU_CYCLES:]
            improvements = [
                recent[i]["avg_score"] - recent[i - 1]["avg_score"]
                for i in range(1, len(recent))
            ]
            if all(imp < MIN_IMPROVEMENT for imp in improvements):
                logger.info("Plateau detected - stopping evolution")
                should_continue = False

        # Score delta from previous cycle
        delta_str = ""
        if len(cycle_metrics) >= 2:
            prev_score = cycle_metrics[-2]["avg_score"]
            delta = avg_score - prev_score
            direction = "+" if delta >= 0 else ""
            delta_str = f"  delta={direction}{delta:.3f}"

        logger.info("-" * 60)
        logger.info(
            "  CYCLE %d COMPLETE  |  avg_score=%.3f%s  |  skills=%d  "
            "|  prompt=v%d  |  memories=%d",
            state["current_cycle"],
            avg_score,
            delta_str,
            skills_count,
            state.get("prompt_version", 0),
            memory_store.count("episodic") + memory_store.count("semantic"),
        )
        if should_continue:
            logger.info("  -> Continuing to cycle %d", new_cycle)
        else:
            reason = "plateau detected" if new_cycle < state["max_cycles"] else "max cycles reached"
            logger.info("  -> Stopping (%s)", reason)
        logger.info("-" * 60)

        return {
            "cycle_metrics": cycle_metrics,
            "current_cycle": new_cycle,
            "should_continue": should_continue,
        }

    def route_continue(state: OrchestratorState) -> str:
        """Route to continue loop or end."""
        if state.get("should_continue", False):
            return "run_batch"
        return END

    # Build the graph
    graph = StateGraph(OrchestratorState)

    graph.add_node("run_batch", node_run_batch)
    graph.add_node("analyze", node_analyze)
    graph.add_node("reflect", node_reflect)
    graph.add_node("compress_memories", node_compress_memories)
    graph.add_node("extract_skills", node_extract_skills)
    graph.add_node("optimize_prompt", node_optimize_prompt)
    graph.add_node("aggregate_metrics", node_aggregate_metrics)

    # Wire edges
    graph.add_edge(START, "run_batch")
    graph.add_edge("run_batch", "analyze")
    graph.add_edge("analyze", "reflect")
    graph.add_edge("reflect", "compress_memories")
    graph.add_edge("compress_memories", "extract_skills")
    graph.add_edge("extract_skills", "optimize_prompt")
    graph.add_edge("optimize_prompt", "aggregate_metrics")

    # Conditional routing: continue or end
    graph.add_conditional_edges(
        "aggregate_metrics",
        route_continue,
        {"run_batch": "run_batch", END: END},
    )

    return graph


def run_evolution(
    llm: BaseChatModel,
    agent: RetrievalAgent,
    prompt_store: PromptStore,
    memory_store: MemoryStore,
    queries: list[str],
    max_cycles: int = 3,
    skills_dir: Path = Path("data/skills"),
    compression_similarity_threshold: float = 0.7,
) -> list[EvolutionMetrics]:
    """Run the full evolution loop.

    Args:
        llm: Language model for grading and reflection
        agent: The retrieval agent to evolve
        prompt_store: Versioned prompt store
        memory_store: Memory store for episodic/semantic memories
        queries: List of PE document queries to run
        max_cycles: Maximum evolution cycles
        skills_dir: Directory for storing extracted skills
        compression_similarity_threshold: Threshold for deduplication

    Returns:
        List of per-cycle metrics
    """
    # Initialize prompt store with default if empty
    if prompt_store.get_latest_version_number() == 0:
        prompt_store.add_version(DEFAULT_SYSTEM_PROMPT, score=None)

    graph = build_orchestrator_graph(
        llm=llm,
        agent=agent,
        prompt_store=prompt_store,
        memory_store=memory_store,
        skills_dir=skills_dir,
        compression_similarity_threshold=compression_similarity_threshold,
    )
    compiled = graph.compile()

    initial_state: OrchestratorState = {
        "tasks": queries,
        "current_cycle": 0,
        "max_cycles": max_cycles,
        "trajectories": [],
        "analysis_results": [],
        "cycle_metrics": [],
        "prompt_version": prompt_store.get_latest_version_number(),
        "should_continue": True,
    }

    logger.info("Starting evolution: %d queries, max %d cycles", len(queries), max_cycles)
    result = compiled.invoke(initial_state)

    metrics = result.get("cycle_metrics", [])
    logger.info("Evolution complete: %d cycles executed", len(metrics))
    return metrics
