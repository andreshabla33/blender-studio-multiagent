"""Agent state definition — TypedDict for LangGraph graph state."""

from __future__ import annotations

from typing import Any, TypedDict


class StepResult(TypedDict, total=False):
    """Result of a single step execution."""

    step_description: str
    code: str
    execution_result: str
    screenshot_base64: str
    verification: str
    success: bool


class BlenderState(TypedDict, total=False):
    """State that flows through the LangGraph agent graph.

    Each node reads and writes to this shared state dict.
    LangGraph manages state transitions between nodes.
    """

    # ── Input ──
    prompt: str
    mode: str  # 'reactive', 'autonomous', 'batch'

    # ── Scene Context ──
    scene_state: dict[str, Any]
    screenshot_base64: str

    # ── Planning ──
    plan: list[str]
    current_step_index: int
    retry_plan: list[str]  # Pre-set plan for retrying failed steps (bypasses planner LLM)
    plan_approved: bool  # FASE 3: Artifact-First Review — plan must be approved before execution

    # ── Code Generation ──
    generated_code: str
    code_history: list[str]  # Accumulated code from all previous steps (shared context)
    rag_context: str

    # ── Blender API Introspection (live from running Blender) ──
    blender_api_context: str  # Formatted string with real Principled BSDF inputs, modifiers, shader nodes

    # ── MCP Tool Context ──
    polyhaven_assets: list[dict[str, Any]]  # Assets found via search_polyhaven
    matched_skills: list[dict[str, Any]]  # Skills found via search_skills
    available_templates: list[dict[str, Any]]  # All templates via get_templates
    available_skills: list[dict[str, Any]]  # Full skills catalog via get_skills

    # ── Execution ──
    execution_result: str
    execution_error: str
    pre_execution_objects: list[str]  # Object names before execution (for retry rollback)

    # ── Verification ──
    verification_result: str
    step_passed: bool
    vision_feedback: str  # Repair suggestion from verifier → feeds back to generator

    # ── Inter-Agent Dialogue (AutoGen-style refinement) ──
    refinement_history: list[dict[str, str]]  # Accumulated Verifier↔Coder dialogue messages

    # ── Control Flow ──
    retries: int
    completed_steps: list[StepResult]
    is_complete: bool
    final_summary: str

    # ── Metadata ──
    total_tokens_used: int
    total_cost_usd: float
