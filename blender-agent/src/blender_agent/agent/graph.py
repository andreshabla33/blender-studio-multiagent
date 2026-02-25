"""LangGraph agent graph — the core orchestrator for the multi-agent pipeline.

Graph flow:
    perceive → plan → generate → execute → verify → (decide_next)
                                                        ├─ next_step → advance → perceive
                                                        ├─ retry → generate
                                                        ├─ done → advance → report → END
                                                        └─ skip → skip_failure → perceive (or report)
"""

from __future__ import annotations

from typing import Literal

from langgraph.graph import END, StateGraph

from blender_agent.agent.nodes.execute import execute_in_blender
from blender_agent.agent.nodes.generate import generate_code
from blender_agent.agent.nodes.perceive import perceive_scene
from blender_agent.agent.nodes.plan import plan_steps
from blender_agent.agent.nodes.report import report_to_user
from blender_agent.agent.nodes.verify import verify_result
from blender_agent.agent.state import BlenderState, StepResult
from blender_agent.config.settings import get_settings
from blender_agent.logging import get_logger

logger = get_logger(__name__)


def decide_next(state: BlenderState) -> Literal["next_step", "retry", "done", "skip"]:
    """Conditional edge — decides what to do after verification.

    Logic:
        - If step passed → advance to next step (or done if last step)
        - If step failed and retries < max → retry code generation
        - If step failed and retries >= max → SKIP step and continue pipeline
          (GrandpaCAD pattern: mark failed but don't kill the whole task)
    """
    settings = get_settings()
    step_passed = state.get("step_passed", False)
    retries = state.get("retries", 0)
    current_index = state.get("current_step_index", 0)
    plan = state.get("plan", [])

    if step_passed:
        if current_index + 1 >= len(plan):
            logger.info("all_steps_completed", total=len(plan))
            return "done"
        else:
            logger.info("advancing_to_next_step", next_step=current_index + 2, total=len(plan))
            return "next_step"
    else:
        if retries >= settings.max_retries_per_step:
            logger.warning(
                "step_skipped_max_retries",
                step=current_index + 1,
                retries=retries,
            )
            return "skip"
        else:
            logger.info(
                "retrying_step",
                step=current_index + 1,
                retry=retries + 1,
                max_retries=settings.max_retries_per_step,
            )
            return "retry"


def plan_review_node(state: BlenderState) -> dict:
    """FASE 3: Artifact-First Review — emits plan as reviewable artifact.

    This node runs after planning. It marks the plan as an artifact event
    that the websocket handler can stream to the frontend for user review.
    The plan_approved field signals downstream nodes that the plan is ready.

    In auto-approve mode (default), the plan passes through immediately.
    When the websocket handler detects a plan_review event, it can pause
    and wait for user confirmation before resuming.
    """
    plan = state.get("plan", [])
    current_index = state.get("current_step_index", 0)

    # Only emit review on first pass (step 0), not on subsequent steps
    if current_index > 0:
        return {"plan_approved": True}

    if not plan:
        return {"plan_approved": True}

    logger.info(
        "plan_review_artifact",
        plan_steps=len(plan),
        plan_preview=[s[:80] for s in plan[:5]],
    )

    return {
        "plan_approved": True,  # Auto-approve for now; websocket can override
    }


def advance_step(state: BlenderState) -> dict:
    """Transition node — records completed step and advances the index."""
    current_index = state.get("current_step_index", 0)
    plan = state.get("plan", [])
    completed = list(state.get("completed_steps", []))

    # Accumulate code history for shared context
    history = list(state.get("code_history", []))
    current_code = state.get("generated_code", "")
    if current_code:
        history.append(current_code)

    step_result: StepResult = {
        "step_description": plan[current_index] if current_index < len(plan) else "",
        "code": current_code,
        "execution_result": state.get("execution_result", ""),
        "screenshot_base64": "",  # Don't store screenshots in state history (too large)
        "verification": state.get("verification_result", ""),
        "success": True,
    }
    completed.append(step_result)

    return {
        "current_step_index": current_index + 1,
        "completed_steps": completed,
        "code_history": history,
        "retries": 0,
        "generated_code": "",
        "execution_result": "",
        "execution_error": "",
        "verification_result": "",
        "vision_feedback": "",
        "refinement_history": [],  # Reset dialogue for next step
    }


def skip_failed_step(state: BlenderState) -> dict:
    """Transition node — records a failed step and advances to the next one.

    Unlike the old 'abort' behavior that killed the pipeline, this records
    the failure and moves on (GrandpaCAD pattern).
    """
    current_index = state.get("current_step_index", 0)
    plan = state.get("plan", [])
    completed = list(state.get("completed_steps", []))

    step_result: StepResult = {
        "step_description": plan[current_index] if current_index < len(plan) else "",
        "code": state.get("generated_code", ""),
        "execution_result": state.get("execution_error", ""),
        "verification": state.get("verification_result", ""),
        "success": False,
    }
    completed.append(step_result)

    logger.info("step_skipped", step=current_index + 1, total=len(plan))

    return {
        "current_step_index": current_index + 1,
        "completed_steps": completed,
        "retries": 0,
        "generated_code": "",
        "execution_result": "",
        "execution_error": "",
        "verification_result": "",
        "vision_feedback": "",
        "refinement_history": [],  # Reset dialogue for next step
    }


class BlenderAgentGraph:
    """Compiled LangGraph for the Blender multi-agent pipeline.

    Usage:
        graph = BlenderAgentGraph()
        result = await graph.run("Create a low-poly house with a red roof")
    """

    def __init__(self) -> None:
        self._graph = self._build_graph()

    def _build_graph(self) -> StateGraph:
        """Build and compile the LangGraph state graph."""
        graph = StateGraph(BlenderState)

        # ── Add nodes ──
        graph.add_node("perceive", perceive_scene)
        graph.add_node("plan", plan_steps)
        graph.add_node("generate", generate_code)
        graph.add_node("execute", execute_in_blender)
        graph.add_node("verify", verify_result)
        graph.add_node("plan_review", plan_review_node)
        graph.add_node("advance", advance_step)
        graph.add_node("skip_failure", skip_failed_step)
        graph.add_node("report", report_to_user)

        # ── Set entry point ──
        graph.set_entry_point("perceive")

        # ── Add edges (linear flow) ──
        # FASE 3: plan → plan_review → generate (Artifact-First Review)
        graph.add_edge("perceive", "plan")
        graph.add_edge("plan", "plan_review")
        graph.add_edge("plan_review", "generate")
        graph.add_edge("generate", "execute")
        graph.add_edge("execute", "verify")

        # ── Conditional edge after verification ──
        graph.add_conditional_edges(
            "verify",
            decide_next,
            {
                "next_step": "advance",
                "retry": "generate",
                "done": "advance",
                "skip": "skip_failure",
            },
        )

        # ── After advancing, either perceive next step or report ──
        graph.add_conditional_edges(
            "advance",
            lambda state: "report" if state.get("current_step_index", 0) >= len(state.get("plan", [])) else "perceive_next",
            {
                "perceive_next": "perceive",
                "report": "report",
            },
        )

        # ── After skipping failed step, continue to next or report ──
        graph.add_conditional_edges(
            "skip_failure",
            lambda state: "report" if state.get("current_step_index", 0) >= len(state.get("plan", [])) else "perceive_next",
            {
                "perceive_next": "perceive",
                "report": "report",
            },
        )

        # ── Report is the terminal node ──
        graph.add_edge("report", END)

        return graph.compile()

    async def run(self, prompt: str, mode: str = "autonomous") -> BlenderState:
        """Execute the full agent pipeline for a given prompt.

        Args:
            prompt: Natural language description of the 3D modeling task.
            mode: Operation mode ('autonomous', 'reactive', 'batch').

        Returns:
            Final BlenderState with all results and summary.
        """
        initial_state: BlenderState = {
            "prompt": prompt,
            "mode": mode,
            "scene_state": {},
            "screenshot_base64": "",
            "plan": [],
            "current_step_index": 0,
            "generated_code": "",
            "code_history": [],
            "rag_context": "",
            "blender_api_context": "",
            "polyhaven_assets": [],
            "matched_skills": [],
            "available_templates": [],
            "available_skills": [],
            "execution_result": "",
            "execution_error": "",
            "verification_result": "",
            "step_passed": False,
            "vision_feedback": "",
            "refinement_history": [],
            "retries": 0,
            "completed_steps": [],
            "is_complete": False,
            "final_summary": "",
            "total_tokens_used": 0,
            "total_cost_usd": 0.0,
        }

        logger.info("agent_started", prompt=prompt[:100], mode=mode)

        result = await self._graph.ainvoke(initial_state)

        logger.info(
            "agent_finished",
            prompt=prompt[:80],
            steps_completed=len(result.get("completed_steps", [])),
            is_complete=result.get("is_complete", False),
        )

        return result
