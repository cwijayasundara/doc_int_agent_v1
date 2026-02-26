"""Skill extractor for high-scoring retrieval trajectories.

Analyzes successful and high-scoring partial agent runs and extracts
reusable retrieval skills stored as SKILL.md files.
"""

import json
import logging
import re
from pathlib import Path
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage

from backend.app.agent.prompts import SKILL_EXTRACTION_PROMPT
from .state import AnalysisResult

logger = logging.getLogger(__name__)

# Minimum score to attempt skill extraction
SKILL_EXTRACTION_THRESHOLD = 0.70


# --- Skill management functions (inlined from skills/manager.py) ---

def parse_skill_frontmatter(content: str) -> dict[str, Any]:
    """Parse YAML frontmatter from SKILL.md content."""
    frontmatter_pattern = r"^---\s*\n(.*?)\n---\s*\n(.*)$"
    match = re.match(frontmatter_pattern, content, re.DOTALL)

    if not match:
        return {"name": "unknown", "description": "No description", "body": content}

    frontmatter_text = match.group(1)
    body = match.group(2)

    metadata: dict[str, str] = {}
    for line in frontmatter_text.split("\n"):
        if ":" in line:
            key, value = line.split(":", 1)
            metadata[key.strip()] = value.strip()

    return {
        "name": metadata.get("name", "unknown"),
        "description": metadata.get("description", "No description"),
        "body": body.strip(),
    }


def discover_skills(skills_dir: Path) -> dict[str, dict[str, Any]]:
    """Discover all available skills from the skills directory."""
    skills: dict[str, dict[str, Any]] = {}

    if not skills_dir.exists():
        return skills

    for skill_dir in skills_dir.iterdir():
        if skill_dir.is_dir():
            skill_file = skill_dir / "SKILL.md"
            if skill_file.exists():
                content = skill_file.read_text()
                parsed = parse_skill_frontmatter(content)
                skill_id = skill_dir.name
                skills[skill_id] = {
                    "name": parsed["name"],
                    "description": parsed["description"],
                    "path": str(skill_file),
                }

    return skills


def create_skill(
    skills_dir: Path,
    name: str,
    description: str,
    content: str,
) -> Path:
    """Create a new skill as a SKILL.md file."""
    skill_id = name.lower().replace(" ", "-").replace("_", "-")
    skill_dir = skills_dir / skill_id
    skill_dir.mkdir(parents=True, exist_ok=True)

    skill_md = (
        f"---\nname: {name}\ndescription: {description}\n---\n\n{content}\n"
    )

    skill_file = skill_dir / "SKILL.md"
    skill_file.write_text(skill_md)
    logger.info("Created skill '%s' at %s", name, skill_file)
    return skill_file


def validate_skill(skill_path: Path) -> tuple[bool, str]:
    """Validate a SKILL.md file structure."""
    if not skill_path.exists():
        return False, f"File not found: {skill_path}"

    content = skill_path.read_text()
    if not content.startswith("---"):
        return False, "Missing YAML frontmatter (must start with ---)"

    parsed = parse_skill_frontmatter(content)
    if parsed["name"] == "unknown":
        return False, "Missing 'name' in frontmatter"
    if parsed["description"] == "No description":
        return False, "Missing 'description' in frontmatter"
    if not parsed["body"].strip():
        return False, "Skill body is empty"

    return True, "Valid"


# --- Skill extraction logic ---

def _parse_skill_response(text: str) -> dict[str, Any]:
    """Parse JSON from skill extraction LLM response."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        lines = [line for line in lines[1:] if not line.strip().startswith("```")]
        cleaned = "\n".join(lines)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        logger.warning("Failed to parse skill extraction response")
        return {}


def _is_duplicate_skill(name: str, existing_skills: dict[str, Any]) -> bool:
    """Check if a skill with a similar name already exists."""
    normalized = name.lower().replace(" ", "-").replace("_", "-")
    for skill_id in existing_skills:
        if skill_id == normalized:
            return True
        existing_words = set(skill_id.split("-"))
        new_words = set(normalized.split("-"))
        common = existing_words & new_words
        if len(common) >= 2:
            return True
    return False


def extract_skill(
    llm: BaseChatModel,
    analysis: AnalysisResult,
    skills_dir: Path,
) -> Path | None:
    """Extract a skill from a successful retrieval trajectory.

    Args:
        llm: Language model for skill extraction
        analysis: Analysis result from a successful trajectory
        skills_dir: Directory to store skills

    Returns:
        Path to created SKILL.md, or None if extraction failed or skill is duplicate
    """
    score = analysis["average_score"]
    if score < SKILL_EXTRACTION_THRESHOLD:
        logger.debug(
            "Skipping trajectory %s (score=%.3f < %.2f threshold)",
            analysis["run_id"], score, SKILL_EXTRACTION_THRESHOLD,
        )
        return None

    # Check for duplicates
    existing = discover_skills(skills_dir)
    tool_calls_str = json.dumps(analysis["tool_calls"][:15], indent=2)

    prompt = SKILL_EXTRACTION_PROMPT.format(
        task=analysis["task"],
        tool_calls=tool_calls_str,
        output=analysis["output"][:3000],
        score=analysis["average_score"],
    )

    response = llm.invoke([HumanMessage(content=prompt)])
    parsed = _parse_skill_response(response.content)

    if not parsed.get("name") or not parsed.get("content"):
        logger.warning("Skill extraction returned incomplete data")
        return None

    skill_name = parsed["name"]
    if _is_duplicate_skill(skill_name, existing):
        logger.info("Skill '%s' is a duplicate, skipping", skill_name)
        return None

    skill_path = create_skill(
        skills_dir=skills_dir,
        name=skill_name,
        description=parsed.get("description", "Extracted from successful retrieval run"),
        content=parsed["content"],
    )

    # Validate the created skill
    is_valid, msg = validate_skill(skill_path)
    if not is_valid:
        logger.warning("Created skill failed validation: %s", msg)
        skill_path.unlink()
        return None

    logger.info("Extracted skill '%s' from run %s", skill_name, analysis["run_id"])
    return skill_path


def extract_skills_from_batch(
    llm: BaseChatModel,
    analyses: list[AnalysisResult],
    skills_dir: Path,
) -> list[Path]:
    """Extract skills from all successful trajectories in a batch.

    Returns:
        List of paths to newly created skill files.
    """
    eligible = [a for a in analyses if a["average_score"] >= SKILL_EXTRACTION_THRESHOLD]
    logger.info(
        "Extracting skills from %d eligible trajectories "
        "(score >= %.2f) out of %d total",
        len(eligible),
        SKILL_EXTRACTION_THRESHOLD,
        len(analyses),
    )

    created: list[Path] = []
    for analysis in eligible:
        path = extract_skill(llm, analysis, skills_dir)
        if path:
            created.append(path)

    return created
