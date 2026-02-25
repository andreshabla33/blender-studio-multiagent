"""Generate node — produces executable bpy Python code for the current step."""

from __future__ import annotations

from blender_agent.agent.prompts import CODER_SYSTEM_PROMPT
from blender_agent.agent.state import BlenderState
from blender_agent.llm.provider import LLMProvider
from blender_agent.logging import get_logger
from blender_agent.rag.few_shot_examples import get_few_shot_for_prompt

logger = get_logger(__name__)


async def generate_code(state: BlenderState) -> dict:
    """Generate bpy Python code for the current step in the plan.

    Uses the Coder LLM (GPT-4o by default) with:
    - The current step description from the plan
    - Scene state context
    - RAG context (bpy docs and examples)
    - Previous error (if retrying)

    Returns:
        Updated state with generated_code.
    """
    llm = LLMProvider()

    plan = state.get("plan", [])
    step_index = state.get("current_step_index", 0)
    step_description = plan[step_index] if step_index < len(plan) else "No step available"

    # Build context message
    scene_state = state.get("scene_state", {})
    objects = scene_state.get("objects", [])
    scene_summary = f"{len(objects)} objects in scene"
    if objects:
        details = []
        for o in objects[:10]:  # Limit to 10 for token efficiency
            name = o.get("name", "?")
            loc = [round(v, 2) for v in o.get("location", [0,0,0])]
            dims = [round(v, 2) for v in o.get("dimensions", [0,0,0])]
            details.append(f"- {name}: loc={loc}, dims={dims}")
        scene_summary += ":\n" + "\n".join(details)

    # ── Auto-refinement context (LL3M Phase 2) ──
    # On retries, provide rich context: failed code + critic feedback + quality scores
    error_context = ""
    execution_error = state.get("execution_error", "")
    vision_feedback = state.get("vision_feedback", "")
    retries = state.get("retries", 0)
    previous_code = state.get("generated_code", "")

    # ── Inter-Agent Dialogue: read refinement history (AutoGen-style) ──
    refinement_history = state.get("refinement_history", [])

    if retries > 0 and (execution_error or vision_feedback):
        error_context = f"\n\n🔄 RETRY #{retries} — DIALOGUE WITH VERIFIER"

        # Include the failed code so coder knows exactly what to fix
        if previous_code and execution_error:
            failed_lines = previous_code.strip().split("\n")
            if len(failed_lines) > 30:
                failed_lines = failed_lines[:25] + [f"# ... ({len(failed_lines) - 25} more lines)"]
            error_context += f"\n\n⚠️ CODE THAT FAILED:\n```python\n" + "\n".join(failed_lines) + "\n```"
            error_context += f"\n\nERROR: {execution_error}"
            error_context += "\nRewrite the code fixing this specific error. Do NOT repeat the same approach."

        # ── Full dialogue history with Verifier (not just last feedback) ──
        if refinement_history:
            dialogue_lines = []
            for msg in refinement_history[-3:]:  # Last 3 messages max
                role_label = "� VERIFIER" if msg.get("role") == "verifier" else "💻 CODER"
                dialogue_lines.append(f"{role_label}: {msg.get('content', '')}")
            error_context += "\n\n📋 DIALOGUE HISTORY (Verifier ↔ Coder):\n" + "\n\n".join(dialogue_lines)
            error_context += "\n\n⚡ Address ALL issues from the dialogue above. The Verifier will check again."
        elif vision_feedback:
            error_context += f"\n\n👁️ CRITIC FEEDBACK:\n{vision_feedback}"
            if "REPAIR CODE:" in vision_feedback:
                error_context += "\n\n⚡ Follow the SPECIFIC CODE INSTRUCTIONS above precisely."
            error_context += "\n\nGenerate IMPROVED code that addresses ALL the critic's feedback."

    elif execution_error:
        error_context = f"\n\n⚠️ PREVIOUS ATTEMPT FAILED with error:\n{execution_error}\nGenerate corrected code that avoids this issue."
    elif vision_feedback:
        error_context += f"\n\n👁️ VISION FEEDBACK:\n{vision_feedback}\nUse this feedback to improve quality in your code."

    # Load dynamic rules (FASE 6: externalized rules)
    from blender_agent.rules import load_rule
    universal_rules = load_rule("universal")
    coder_rules = load_rule("coder")
    rules_section = ""
    if universal_rules or coder_rules:
        rules_section = f"\n\n## Dynamic Rules\n{universal_rules}\n{coder_rules}"

    rag_context = state.get("rag_context", "")
    rag_section = f"\n\nRelevant API documentation:\n{rag_context}" if rag_context else ""

    # Blender API introspection — real input names from the running Blender instance
    blender_api_context = state.get("blender_api_context", "")
    api_section = f"\n\n{blender_api_context}" if blender_api_context else ""

    # Dynamic techniques from Supabase — loaded by category
    techniques_section = ""
    try:
        from blender_agent.techniques.classifier import clasificar_prompt
        from blender_agent.techniques.loader import cargar_tecnicas
        clasificacion = clasificar_prompt(state.get("prompt", ""))
        tecnicas = cargar_tecnicas(clasificacion.categoria, clasificacion.subcategorias)
        if tecnicas:
            techniques_section = f"\n\n{tecnicas}"
            logger.info(
                "techniques_injected",
                categoria=clasificacion.categoria,
                subcategorias=clasificacion.subcategorias,
                confianza=clasificacion.confianza,
            )
    except Exception as e:
        logger.warning("techniques_injection_failed", error=str(e))

    # Inject few-shot example code for early steps (quality reference)
    few_shot_section = ""
    if step_index <= 3:
        try:
            few_shot = get_few_shot_for_prompt(state.get("prompt", ""))
            if few_shot:
                few_shot_section = f"\n\n{few_shot}"
        except Exception:
            pass

    # Build shared code context from previous steps (LL3M pattern)
    from blender_agent.config.settings import get_settings
    _settings = get_settings()
    code_history = state.get("code_history", [])
    code_context = ""
    if code_history:
        max_history = _settings.code_history_max_steps
        max_lines = _settings.code_truncate_lines
        recent = code_history[-max_history:]
        snippets = []
        for i, prev_code in enumerate(recent):
            step_num = step_index - len(recent) + i + 1
            # Truncate very long code blocks to key lines
            lines = prev_code.strip().split("\n")
            if len(lines) > max_lines:
                lines = lines[:max_lines - 5] + [f"# ... ({len(lines) - (max_lines - 5)} more lines)"]
            snippets.append(f"# === Step {step_num} ===\n" + "\n".join(lines))
        code_context = "\n\nCode from previous steps (reference object names and variables):\n" + "\n\n".join(snippets)

    # MCP tools context — available assets and skills for the coder
    mcp_context = ""
    polyhaven_assets = state.get("polyhaven_assets", [])
    matched_skills = state.get("matched_skills", [])
    if polyhaven_assets and step_index < 3:
        asset_names = [a.get("name", a.get("id", "?")) for a in polyhaven_assets[:4]]
        mcp_context += f"\n\nAvailable PolyHaven assets: {', '.join(asset_names)}"
    if matched_skills and step_index < 3:
        skill_names = [s.get("name", s.get("id", "?")) for s in matched_skills[:3]]
        mcp_context += f"\nMatched reusable skills: {', '.join(skill_names)}"

    # Build continuation warning for steps after the first
    continuation_warning = ""
    if step_index > 0:
        existing_names = [o.get("name", "?") for o in objects[:30]]
        continuation_warning = f"""

⚠️ CRITICAL — THIS IS STEP {step_index + 1}, NOT STEP 1:
- The scene ALREADY contains objects from previous steps: {', '.join(existing_names)}
- DO NOT delete or clear existing objects. DO NOT use bpy.ops.object.delete().
- DO NOT recreate geometry that already exists.
- Reference existing objects by name with bpy.data.objects.get('ObjectName').
- ONLY add/modify what this step describes."""

    user_message = f"""Step {step_index + 1}/{len(plan)}: {step_description}

Current scene: {scene_summary}
{continuation_warning}{api_section}{techniques_section}{rules_section}{rag_section}{few_shot_section}{code_context}{mcp_context}{error_context}

Generate the bpy Python code to execute this step. You can reference objects created in previous steps by name. Return ONLY executable Python code."""

    messages = [
        {"role": "system", "content": CODER_SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]

    # Use higher max_tokens for geometry steps (step 0) to allow monolithic code blocks
    coder_max_tokens = 12000 if step_index == 0 else 8192
    response = await llm.completion(role="coder", messages=messages, temperature=0.1, max_tokens=coder_max_tokens)

    # Clean code — remove markdown fences if present
    code = response.strip()
    if code.startswith("```"):
        code = code.split("\n", 1)[1] if "\n" in code else code[3:]
    if code.endswith("```"):
        code = code.rsplit("```", 1)[0]
    code = code.strip()

    # Sanitize: remove destructive operations in steps after the first
    logger.info("sanitizer_check", step_index=step_index, will_sanitize=step_index > 0)
    if step_index > 0:
        sanitized_lines = []
        skip_count = 0
        for line in code.split("\n"):
            stripped = line.strip()
            # Block bulk delete operations
            if any(danger in stripped for danger in [
                "bpy.ops.object.delete",
                "bpy.ops.object.select_all(action='SELECT')",
                "bpy.data.objects.remove(",
                "for obj in list(bpy.data.objects)",
                "for obj in bpy.data.objects",
            ]):
                # Allow targeted gets/references, block bulk deletes
                if "bpy.data.objects.get(" not in stripped and "bpy.data.objects[" not in stripped:
                    skip_count += 1
                    sanitized_lines.append(f"# SANITIZED (step {step_index+1} cannot delete): {stripped}")
                    continue
            sanitized_lines.append(line)
        if skip_count > 0:
            code = "\n".join(sanitized_lines)
            logger.warning("code_sanitized", step=step_index + 1, lines_removed=skip_count)

    logger.info(
        "code_generated",
        step=step_index + 1,
        step_desc=step_description[:60],
        code_lines=code.count("\n") + 1,
    )

    # ── Inter-Agent Dialogue: accumulate Coder response ──
    # On retries, the Coder's generated code becomes part of the dialogue
    updated_history = list(state.get("refinement_history", []))
    if retries > 0 and updated_history:
        coder_message = {
            "role": "coder",
            "content": f"Generated {code.count(chr(10)) + 1} lines of code. Key changes: {code[:200]}...",
        }
        updated_history.append(coder_message)
        logger.info("inter_agent_dialogue", role="coder", retry=retries, code_lines=code.count("\n") + 1)

    return {
        "generated_code": code,
        "execution_error": "",
        "total_tokens_used": state.get("total_tokens_used", 0),
        "refinement_history": updated_history,
    }
