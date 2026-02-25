"""Plan node — decomposes user prompt into executable steps using the Planner LLM."""

from __future__ import annotations

import json

from blender_agent.agent.prompts import PLANNER_SYSTEM_PROMPT
from blender_agent.agent.state import BlenderState
from blender_agent.config.settings import get_settings
from blender_agent.llm.provider import LLMProvider
from blender_agent.logging import get_logger
from blender_agent.rag.chroma_store import ChromaStore

logger = get_logger(__name__)


async def plan_steps(state: BlenderState) -> dict:
    """Decompose the user's prompt into a sequence of atomic Blender operations.

    Uses the Planner LLM (Claude by default) with RAG context from bpy docs
    and the current scene state to generate an ordered list of steps.

    If a plan already exists (subsequent iterations), skip re-planning and
    preserve the existing plan and step index.

    Returns:
        Updated state with plan (list of step descriptions) and current_step_index.
    """
    # Skip re-planning if a plan already exists and we're past step 0
    existing_plan = state.get("plan", [])
    current_index = state.get("current_step_index", 0)
    if existing_plan and current_index > 0:
        logger.info(
            "plan_reuse_existing",
            steps_count=len(existing_plan),
            current_step=current_index + 1,
        )
        return {}

    # Use retry_plan if provided (bypass planner LLM entirely)
    retry_plan = state.get("retry_plan", [])
    if retry_plan:
        logger.info("plan_from_retry", steps_count=len(retry_plan))
        return {
            "plan": retry_plan,
            "current_step_index": 0,
            "completed_steps": [],
            "retries": 0,
        }

    settings = get_settings()
    llm = LLMProvider()

    # Build context from RAG if enabled
    rag_context = ""
    if settings.enable_rag:
        try:
            store = ChromaStore()
            rag_context = store.get_context_for_prompt(state.get("prompt", ""))
        except Exception as e:
            logger.warning("rag_context_failed", error=str(e))

    # Build scene description
    scene_state = state.get("scene_state", {})
    objects = scene_state.get("objects", [])
    scene_desc = f"Current scene has {len(objects)} objects"
    if objects:
        obj_names = [o.get("name", "unknown") for o in objects[:20]]
        scene_desc += f": {', '.join(obj_names)}"

    # Load dynamic rules (FASE 6: externalized rules)
    from blender_agent.rules import load_rule
    universal_rules = load_rule("universal")
    planner_rules = load_rule("planner")
    dynamic_rules = ""
    if universal_rules or planner_rules:
        dynamic_rules = f"\n\n## Dynamic Rules\n{universal_rules}\n{planner_rules}"

    # Blender API introspection — pass real input names to planner
    blender_api_context = state.get("blender_api_context", "")
    api_section = f"\n\n{blender_api_context}" if blender_api_context else ""

    # Ask Planner LLM to decompose the task
    # NOTE: scene is auto-cleaned before execution, so always plan from scratch
    user_message = f"""User request: {state.get('prompt', '')}

Scene state: EMPTY (scene is automatically cleaned before execution — always plan from scratch starting with geometry).
{api_section}
{f'Relevant API context:{chr(10)}{rag_context}' if rag_context else ''}{dynamic_rules}

Decompose this into a sequence of atomic Blender operations. ALWAYS start with Step 1 — GEOMETRY. Return a JSON array of step descriptions."""

    messages = [
        {"role": "system", "content": PLANNER_SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]

    response = await llm.completion(role="planner", messages=messages, temperature=0.2)

    # Parse the plan from JSON response
    try:
        # Strip markdown fences if present
        cleaned = response.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[1]
            cleaned = cleaned.rsplit("```", 1)[0]
        plan = json.loads(cleaned)
        if not isinstance(plan, list):
            plan = [str(plan)]
    except json.JSONDecodeError:
        # Fallback: split by newlines
        plan = [line.strip().lstrip("0123456789.-) ") for line in response.strip().split("\n") if line.strip()]

    logger.info("plan_generated", steps_count=len(plan), prompt=state.get("prompt", "")[:80])

    return {
        "plan": plan,
        "current_step_index": 0,
        "rag_context": rag_context,
        "completed_steps": [],
        "retries": 0,
    }
