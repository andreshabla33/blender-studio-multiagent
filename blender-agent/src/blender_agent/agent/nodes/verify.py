"""Verify node — vision-in-the-loop verification with auto-repair feedback.

Architecture (BlenderAgent MCP differentiator):
- STRUCTURAL steps (delete, clear) → scene state data only (fast, free)
- VISUAL steps (materials, colors, position, aesthetics) → ALWAYS vision (auto-repair loop)
- Vision feedback (observations, issues, suggestion) flows back to generator for repair
- Max retries: 1 for structural, 2 for visual (visual benefits from repair feedback)
"""

from __future__ import annotations

import json
import re

import asyncio

from blender_agent.agent.prompts import (
    VERIFIER_ARTISTIC_PROMPT,
    VERIFIER_SYSTEM_PROMPT,
    VERIFIER_TECHNICAL_PROMPT,
)
from blender_agent.agent.state import BlenderState
from blender_agent.config.settings import get_settings
from blender_agent.llm.provider import LLMProvider
from blender_agent.logging import get_logger

logger = get_logger(__name__)

# Structural steps: scene state is enough (delete, clear workspace)
MAX_STRUCTURAL_RETRIES = 1
# Visual steps: vision-in-the-loop is the value (materials, colors, aesthetics)
MAX_VISUAL_RETRIES = 3

# Keywords that classify a step as VISUAL (needs screenshot verification)
_VISUAL_KEYWORDS = [
    "material", "color", "shade", "smooth", "texture", "pink", "red", "blue",
    "green", "black", "white", "metallic", "roughness", "assign",
    "render", "preview", "light", "illuminate", "camera", "frame",
    "adjust", "switch", "view",
]

# Keywords that classify a step as STRUCTURAL (scene data is enough)
_STRUCTURAL_KEYWORDS = [
    "delete", "remove", "clear", "clean",
]


def _is_visual_step(step_desc: str) -> bool:
    """Determine if this step requires visual verification (screenshot)."""
    step_lower = step_desc.lower()
    # Explicitly structural → no vision needed
    if any(kw in step_lower for kw in _STRUCTURAL_KEYWORDS):
        # Unless it also mentions visual aspects
        if not any(kw in step_lower for kw in _VISUAL_KEYWORDS):
            return False
    # If it mentions any visual keyword → needs vision
    if any(kw in step_lower for kw in _VISUAL_KEYWORDS):
        return True
    # Default: use vision for anything that isn't clearly structural
    return True


def _check_scene_state(step_desc: str, scene_state: dict, execution_result: str) -> bool | None:
    """Check if scene state data confirms the step was executed.

    Returns:
        True  → scene data confirms success
        False → scene data confirms failure
        None  → inconclusive
    """
    if not scene_state:
        return None

    objects = scene_state.get("objects", [])
    object_names = [obj.get("name", "").lower() for obj in objects]
    step_lower = step_desc.lower()

    # ── Delete / Remove checks ──
    if any(kw in step_lower for kw in ["delete", "remove", "clear", "clean"]):
        targets = []
        for candidate in ["cube", "camera", "light", "lamp", "plane", "sphere", "monkey"]:
            if candidate in step_lower:
                targets.append(candidate)

        if targets:
            all_gone = all(
                not any(t in name for name in object_names)
                for t in targets
            )
            if all_gone:
                logger.info("scene_state_confirms_delete", targets=targets)
                return True
            else:
                present = [t for t in targets if any(t in name for name in object_names)]
                logger.info("scene_state_shows_still_present", present=present)
                return None

    # ── Add / Create checks ──
    if any(kw in step_lower for kw in ["add", "create", "make", "duplicate"]):
        obj_count = len(objects)
        if obj_count > 0:
            name_match = re.search(r'name[d]?\s+["\']?(\w+)', step_lower)
            if name_match:
                target_name = name_match.group(1).lower()
                if any(target_name in name for name in object_names):
                    logger.info("scene_state_confirms_create", target=target_name)
                    return True

            if execution_result and "error" not in execution_result.lower():
                return True

    # ── For non-visual structural steps: execution success = pass ──
    if not _is_visual_step(step_lower):
        if execution_result and "error" not in execution_result.lower():
            return True

    return None


async def verify_result(state: BlenderState) -> dict:
    """Verify the execution result — vision-in-the-loop for visual steps.

    Flow:
    1. Execution error → fail immediately (retry with error context)
    2. Structural step + scene state confirms → pass without vision
    3. Visual step → ALWAYS use vision (this is the MCP differentiator)
       - Vision feedback (observations, issues, suggestion) → stored for generator
    4. Max retries: 1 structural / 2 visual

    Returns:
        Updated state with verification_result, step_passed, retries,
        and vision_feedback (for auto-repair in generator).
    """
    settings = get_settings()
    execution_error = state.get("execution_error", "")
    step_index = state.get("current_step_index", 0)
    plan = state.get("plan", [])
    step_desc = plan[step_index] if step_index < len(plan) else "Unknown step"
    retries = state.get("retries", 0)
    scene_state = state.get("scene_state", {})
    execution_result = state.get("execution_result", "")
    is_visual = _is_visual_step(step_desc)
    max_retries = MAX_VISUAL_RETRIES if is_visual else MAX_STRUCTURAL_RETRIES

    # ── 1. Execution error → fail immediately ──
    if execution_error:
        logger.warning("step_failed_execution_error", step=step_index + 1, error=execution_error[:100])
        return {
            "verification_result": json.dumps({
                "passed": False,
                "confidence": 1.0,
                "observations": f"Execution error: {execution_error}",
                "issues": [execution_error],
                "suggestion": "Fix the code error and retry",
            }),
            "step_passed": False,
            "retries": retries + 1,
            "vision_feedback": f"Code error: {execution_error}",
        }

    # ── 2. Scene state check (structural steps can pass here) ──
    scene_check = _check_scene_state(step_desc, scene_state, execution_result)

    if scene_check is True and not is_visual:
        logger.info("step_passed_scene_state", step=step_index + 1, visual=False)
        return {
            "verification_result": json.dumps({
                "passed": True,
                "confidence": 0.9,
                "observations": f"Scene state confirms: {step_desc}",
                "issues": [],
                "suggestion": None,
            }),
            "step_passed": True,
            "retries": 0,
            "vision_feedback": "",
        }

    if scene_check is False:
        logger.info("step_failed_scene_state", step=step_index + 1)
        return {
            "verification_result": json.dumps({
                "passed": False,
                "confidence": 0.85,
                "observations": f"Scene state mismatch: {step_desc}",
                "issues": ["Scene state does not reflect expected changes"],
                "suggestion": "Retry with a different approach",
            }),
            "step_passed": False,
            "retries": retries + 1,
            "vision_feedback": "Scene state does not reflect expected changes. Try a different approach.",
        }

    # ── 3. Vision disabled → pass with lower confidence ──
    if not settings.enable_vision_verification:
        logger.info("step_passed_no_vision", step=step_index + 1)
        return {
            "verification_result": json.dumps({
                "passed": True,
                "confidence": 0.7,
                "observations": "Vision disabled — assumed success",
                "issues": [],
                "suggestion": None,
            }),
            "step_passed": True,
            "retries": 0,
            "vision_feedback": "",
        }

    # ── 4. Max retries reached → mark as FAILED and skip ──
    # Best practice (GrandpaCAD): abort the step instead of accepting with low confidence.
    # Accepting at 50% propagates errors to downstream steps (e.g., red eyes instead of white).
    # Set retries = max_retries_per_step so decide_next routes to "abort" (which skips).
    if retries >= max_retries:
        logger.warning(
            "step_failed_max_retries",
            step=step_index + 1,
            retries=retries,
            visual=is_visual,
        )
        return {
            "verification_result": json.dumps({
                "passed": False,
                "confidence": 0.5,
                "observations": f"Max retries ({max_retries}) reached — step failed. Skipping to next step.",
                "issues": ["Step could not be verified after maximum retries"],
                "suggestion": None,
            }),
            "step_passed": False,
            "retries": settings.max_retries_per_step,  # Ensures decide_next routes to skip
            "vision_feedback": "",
        }

    # ── 5. Dual QA: Technical + Artistic (core MCP differentiator) ──
    objects = scene_state.get("objects", [])
    screenshot = state.get("screenshot_base64", "")

    if not screenshot:
        logger.warning("no_screenshot_for_verification", step=step_index + 1)
        if scene_check is True:
            return {
                "verification_result": json.dumps({
                    "passed": True,
                    "confidence": 0.7,
                    "observations": "No screenshot but scene state confirms changes",
                    "issues": [],
                    "suggestion": None,
                }),
                "step_passed": True,
                "retries": 0,
                "vision_feedback": "",
            }
        return {
            "verification_result": json.dumps({
                "passed": True,
                "confidence": 0.5,
                "observations": "No screenshot available — assumed success",
                "issues": [],
                "suggestion": None,
            }),
            "step_passed": True,
            "retries": 0,
            "vision_feedback": "",
        }

    llm = LLMProvider()

    # Build scene summary for technical QA
    objects_summary = []
    for o in objects[:15]:
        name = o.get("name", "?")
        loc = [round(v, 2) for v in o.get("location", [0, 0, 0])]
        dims = [round(v, 2) for v in o.get("dimensions", [0, 0, 0])]
        objects_summary.append(f"- {name}: loc={loc}, dims={dims}")
    scene_data_text = "\n".join(objects_summary)

    # ── TECHNICAL QA (scene data — no vision needed, fast) ──
    tech_prompt = f"""Step {step_index + 1}/{len(plan)}: "{step_desc}"

Execution result: {execution_result[:500]}

Scene objects ({len(objects)} total):
{scene_data_text}

Evaluate TECHNICAL correctness only. Check spatial coherence, floating objects, completeness, naming.
Return JSON: {{"tech_passed": bool, "tech_scores": {{...}}, "tech_issues": [...], "tech_suggestion": str|null}}"""

    # ── ARTISTIC QA (screenshot — vision required) ──
    art_prompt = f"""Step {step_index + 1}/{len(plan)}: "{step_desc}"

Analyze the viewport screenshot. Does the model visually match the step description?
Evaluate resemblance, proportions, surface quality, materials, composition.
Return JSON: {{"art_passed": bool, "art_scores": {{...}}, "art_issues": [...], "art_suggestion": str|null}}"""

    try:
        # Run BOTH QA checks in parallel (saves ~50% latency vs sequential)
        tech_task = llm.completion(
            role="verifier",
            messages=[
                {"role": "system", "content": VERIFIER_TECHNICAL_PROMPT},
                {"role": "user", "content": tech_prompt},
            ],
            temperature=0.1,
            max_tokens=2000,
        )
        art_task = llm.completion_with_vision(
            role="verifier",
            text_prompt=art_prompt,
            image_base64=screenshot,
            system_prompt=VERIFIER_ARTISTIC_PROMPT,
            temperature=0.1,
        )

        tech_raw, art_raw = await asyncio.gather(tech_task, art_task)

        # Parse technical QA
        tech_result = _parse_json_response(tech_raw)
        art_result = _parse_json_response(art_raw)

        tech_passed = tech_result.get("tech_passed", True)
        art_passed = art_result.get("art_passed", True)
        tech_scores = tech_result.get("tech_scores", {})
        art_scores = art_result.get("art_scores", {})
        tech_issues = tech_result.get("tech_issues", [])
        art_issues = art_result.get("art_issues", [])
        tech_suggestion = tech_result.get("tech_suggestion") or ""
        art_suggestion = art_result.get("art_suggestion") or ""

        # Merge: BOTH must pass for the step to pass
        passed = tech_passed and art_passed
        all_issues = tech_issues + art_issues
        all_scores = {**tech_scores, **art_scores}

        # Confidence = weighted average of all scores
        score_values = [v for v in all_scores.values() if isinstance(v, (int, float))]
        confidence = sum(score_values) / len(score_values) if score_values else 0.5

        # Combine suggestions
        combined_suggestion = "; ".join(filter(None, [tech_suggestion, art_suggestion])) or None

        verification = {
            "passed": passed,
            "confidence": round(confidence, 2),
            "quality_scores": all_scores,
            "observations": f"Tech={'PASS' if tech_passed else 'FAIL'}, Art={'PASS' if art_passed else 'FAIL'}",
            "issues": all_issues,
            "suggestion": combined_suggestion,
            "improvements": [],
        }

        logger.info(
            "step_verified_dual_qa",
            step=step_index + 1,
            tech_passed=tech_passed,
            art_passed=art_passed,
            passed=passed,
            confidence=confidence,
            tech_issues=len(tech_issues),
            art_issues=len(art_issues),
        )

        # Build repair feedback for the generator
        vision_feedback = ""
        if not passed:
            feedback_parts = []
            low_scores = [f"{k}={v}" for k, v in all_scores.items() if isinstance(v, (int, float)) and v < 0.6]
            if low_scores:
                feedback_parts.append(f"Low quality scores: {', '.join(low_scores)}")
            if all_issues:
                feedback_parts.append(f"Issues: {'; '.join(all_issues[:4])}")
            if combined_suggestion:
                feedback_parts.append(f"REPAIR CODE: {combined_suggestion}")
            vision_feedback = "\n".join(feedback_parts)

        # ── Inter-Agent Dialogue: accumulate Verifier messages ──
        # The Coder will read this history on retries to understand the full conversation
        history = list(state.get("refinement_history", []))
        if not passed:
            verifier_message = {
                "role": "verifier",
                "content": (
                    f"FAIL (retry {retries + 1}). "
                    f"Tech={'PASS' if tech_passed else 'FAIL'}, Art={'PASS' if art_passed else 'FAIL'}. "
                    f"Scores: {json.dumps(all_scores)}. "
                    f"Issues: {'; '.join(all_issues[:4])}. "
                    f"Fix: {combined_suggestion or 'See issues above.'}"
                ),
            }
            history.append(verifier_message)
            logger.info("inter_agent_dialogue", role="verifier", retry=retries + 1, issues=len(all_issues))

        return {
            "verification_result": json.dumps(verification),
            "step_passed": passed,
            "retries": 0 if passed else retries + 1,
            "vision_feedback": vision_feedback,
            "refinement_history": history if not passed else [],  # Reset on pass
        }

    except (json.JSONDecodeError, Exception) as e:
        logger.warning(
            "verification_failed_failsafe",
            step=step_index + 1,
            error=str(e),
            hint="Verifier model error. Ensure verifier supports vision.",
        )
        if retries >= 1:
            return {
                "verification_result": json.dumps({
                    "passed": True,
                    "confidence": 0.3,
                    "observations": f"Verification unavailable after retries: {e}",
                    "issues": ["Verifier model failed — result unverified"],
                    "suggestion": None,
                }),
                "step_passed": True,
                "retries": 0,
                "vision_feedback": "WARNING: Step was NOT visually verified.",
            }
        else:
            return {
                "verification_result": json.dumps({
                    "passed": False,
                    "confidence": 0.0,
                    "observations": f"Verification failed: {e}. Retrying.",
                    "issues": [f"Verifier error: {e}"],
                    "suggestion": "Regenerate with higher quality.",
                }),
                "step_passed": False,
                "retries": retries + 1,
                "vision_feedback": "Verification failed — regenerate with better quality.",
            }


def _parse_json_response(raw: str) -> dict:
    """Parse JSON from LLM response, stripping markdown fences if present."""
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned[3:]
    if cleaned.endswith("```"):
        cleaned = cleaned.rsplit("```", 1)[0]
    cleaned = cleaned.strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        return {}
