"""Evolution management endpoints for the self-evolving retrieval agent."""

from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter()

# In-memory state for evolution tasks (production would use a persistent store)
_evolution_state: dict = {
    "task_id": None,
    "status": "idle",
    "cycle": 0,
    "progress": 0.0,
    "metrics": [],
}


class EvolutionStartRequest(BaseModel):
    queries: list[str]
    max_cycles: int = Field(default=3, ge=1, le=20)


async def _run_evolution(queries: list[str], max_cycles: int, task_id: str):
    """Background task for running evolution cycles."""
    from ....evolution.engine import EvolutionEngine

    try:
        _evolution_state["status"] = "running"
        engine = EvolutionEngine()

        for cycle in range(1, max_cycles + 1):
            _evolution_state["cycle"] = cycle
            _evolution_state["progress"] = (cycle - 1) / max_cycles

            metrics = await engine.run_cycle(queries)
            _evolution_state["metrics"].append({
                "cycle": cycle,
                **metrics,
            })

        _evolution_state["progress"] = 1.0
        _evolution_state["status"] = "completed"
        logger.info("Evolution completed: %d cycles for task %s", max_cycles, task_id)
    except Exception as e:
        _evolution_state["status"] = "error"
        logger.error("Evolution failed: %s", e)


@router.post("/start")
async def start_evolution(
    body: EvolutionStartRequest,
    background_tasks: BackgroundTasks,
):
    """Start a background evolution cycle."""
    if _evolution_state["status"] == "running":
        raise HTTPException(status_code=409, detail="Evolution already in progress")

    task_id = str(uuid.uuid4())
    _evolution_state["task_id"] = task_id
    _evolution_state["status"] = "started"
    _evolution_state["cycle"] = 0
    _evolution_state["progress"] = 0.0
    _evolution_state["metrics"] = []

    background_tasks.add_task(_run_evolution, body.queries, body.max_cycles, task_id)
    logger.info("Evolution started: task %s with %d queries", task_id, len(body.queries))
    return {"task_id": task_id, "status": "started"}


@router.get("/status")
async def evolution_status():
    """Get current evolution cycle status."""
    return {
        "task_id": _evolution_state["task_id"],
        "cycle": _evolution_state["cycle"],
        "status": _evolution_state["status"],
        "progress": _evolution_state["progress"],
    }


@router.get("/metrics")
async def evolution_metrics():
    """Get historical evolution metrics per cycle."""
    return _evolution_state["metrics"]


@router.get("/skills")
async def list_skills():
    """List learned retrieval skills."""
    from ....evolution.engine import EvolutionEngine

    engine = EvolutionEngine()
    skills = await engine.list_skills()
    return skills


@router.get("/skills/{skill_id}")
async def get_skill(skill_id: str):
    """Get full content of a specific skill."""
    from ....evolution.engine import EvolutionEngine

    engine = EvolutionEngine()
    skill = await engine.get_skill(skill_id)
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")
    return skill


@router.get("/prompts")
async def list_prompts():
    """List prompt versions with scores."""
    from ....evolution.engine import EvolutionEngine

    engine = EvolutionEngine()
    prompts = await engine.list_prompts()
    return prompts


@router.get("/prompts/{version}")
async def get_prompt(version: str):
    """Get a specific prompt version."""
    from ....evolution.engine import EvolutionEngine

    engine = EvolutionEngine()
    prompt = await engine.get_prompt(version)
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt version not found")
    return prompt
