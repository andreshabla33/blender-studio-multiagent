"""Report node — generates final summary, renders scene, and saves skills.

All Blender calls go through MCPToolClient (MCP-first architecture).
"""

from __future__ import annotations

import json
import re

from blender_agent.agent.state import BlenderState
from blender_agent.config.settings import get_settings
from blender_agent.logging import get_logger
from blender_agent.mcp.tool_client import MCPToolClient
from blender_agent.rag.chroma_store import ChromaStore

logger = get_logger(__name__)


def _generate_skill_id(prompt: str) -> str:
    """Generate a snake_case skill ID from the prompt."""
    words = re.findall(r'\w+', prompt.lower())[:5]
    return "_".join(words) if words else "unnamed_skill"


async def report_to_user(state: BlenderState) -> dict:
    """Generate a final summary report of all completed steps.

    Uses MCPToolClient for all Blender/MCP operations:
    - mcp.render_scene() — final render (EEVEE for speed)
    - mcp.create_skill() — save successful code as reusable skill

    Also saves successful commands to RAG user_history for future retrieval.

    Returns:
        Updated state with final_summary and is_complete=True.
    """
    settings = get_settings()
    completed_steps = state.get("completed_steps", [])
    plan = state.get("plan", [])
    prompt = state.get("prompt", "")

    # Build summary
    total_steps = len(plan)
    successful_steps = sum(1 for s in completed_steps if s.get("success", False))
    failed_steps = total_steps - successful_steps

    summary_lines = [
        f"## Task Complete",
        f"**Prompt:** {prompt}",
        f"**Steps:** {successful_steps}/{total_steps} successful",
        "",
    ]

    for i, step in enumerate(completed_steps):
        status = "✅" if step.get("success") else "❌"
        desc = step.get("step_description", f"Step {i + 1}")
        summary_lines.append(f"{status} Step {i + 1}: {desc}")

    if failed_steps > 0:
        summary_lines.append(f"\n⚠️ {failed_steps} step(s) failed or were skipped.")

    # MCP tool: render_scene — final render for quality preview
    render_info = ""
    try:
        async with MCPToolClient() as mcp:
            render_result = await mcp.render_scene(
                engine="BLENDER_EEVEE_NEXT",
                resolution_x=1280,
                resolution_y=720,
                samples=64,
            )
            render_path = render_result.get("output_path", "")
            if render_path:
                render_info = f"\n🖼️ Final render saved to: {render_path}"
                logger.info("final_render_complete", path=render_path)
    except Exception as e:
        logger.debug("final_render_skipped", error=str(e))

    if render_info:
        summary_lines.append(render_info)

    final_summary = "\n".join(summary_lines)

    logger.info(
        "task_completed",
        prompt=prompt[:80],
        successful=successful_steps,
        failed=failed_steps,
        total=total_steps,
    )

    # Save successful commands to RAG for future learning
    try:
        store = ChromaStore()
        for step in completed_steps:
            if step.get("success") and step.get("code"):
                store.save_successful_command(
                    prompt=step.get("step_description", ""),
                    code=step["code"],
                    result_summary=step.get("verification", "Success"),
                )
    except Exception as e:
        logger.warning("rag_save_failed", error=str(e))

    # MCP tool: create_skill — save the full pipeline as a reusable skill
    # Only if >70% of steps were successful (quality threshold)
    if successful_steps > 0 and (successful_steps / max(total_steps, 1)) >= 0.7:
        try:
            # Combine all successful code into one skill
            all_code = "\n\n# --- Next Step ---\n\n".join(
                step.get("code", "") for step in completed_steps
                if step.get("success") and step.get("code")
            )

            if all_code.strip():
                skill_id = _generate_skill_id(prompt)
                tags = [w for w in re.findall(r'\w+', prompt.lower()) if len(w) > 3][:5]

                async with MCPToolClient() as mcp:
                    await mcp.create_skill(
                        name=prompt[:80],
                        description=f"Auto-generated from pipeline: {prompt[:120]}",
                        code=all_code,
                        tags=tags,
                    )
                logger.info("skill_saved", skill_id=skill_id, prompt=prompt[:50])
                summary_lines.append(f"\n💾 Saved as reusable skill: '{skill_id}'")
                final_summary = "\n".join(summary_lines)
        except Exception as e:
            logger.debug("skill_save_failed", error=str(e))

    return {
        "final_summary": final_summary,
        "is_complete": True,
    }
