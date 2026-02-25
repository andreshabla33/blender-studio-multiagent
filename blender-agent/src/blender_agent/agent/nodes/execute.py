"""Execute node — sends generated bpy code to Blender via MCP tools and captures result.

Uses MCPToolClient (MCP-first architecture) instead of direct TCP for:
- Robust error handling with _safe_blender_call
- Consistent connection management
- Vision-in-the-loop screenshot capture
"""

from __future__ import annotations

from blender_agent.agent.state import BlenderState
from blender_agent.config.settings import get_settings
from blender_agent.logging import get_logger
from blender_agent.mcp.tool_client import MCPToolClient

logger = get_logger(__name__)

# Code to force Material Preview viewport for accurate screenshots
_VIEWPORT_REFRESH_CODE = (
    "import bpy\n"
    "bpy.context.view_layer.update()\n"
    "for area in bpy.context.screen.areas:\n"
    "    if area.type == 'VIEW_3D':\n"
    "        for space in area.spaces:\n"
    "            if space.type == 'VIEW_3D':\n"
    "                if space.shading.type in ('SOLID', 'WIREFRAME'):\n"
    "                    space.shading.type = 'MATERIAL'\n"
    "        area.tag_redraw()\n"
)


async def execute_in_blender(state: BlenderState) -> dict:
    """Execute the generated Python code inside Blender's context via MCP.

    Uses MCPToolClient for all Blender operations:
    - mcp.execute_python(code) — run generated bpy code
    - mcp.take_screenshot() — capture viewport for verification
    - mcp.get_scene_info() — update scene state post-execution

    Returns:
        Updated state with execution_result, execution_error, and screenshot_base64.
    """
    settings = get_settings()
    code = state.get("generated_code", "")
    retries = state.get("retries", 0)

    if not code:
        return {
            "execution_result": "",
            "execution_error": "No code to execute",
            "screenshot_base64": state.get("screenshot_base64", ""),
        }

    try:
        async with MCPToolClient() as mcp:
            # ── Retry rollback: remove objects created in previous failed attempt ──
            # This prevents .001 duplicates that confuse the verifier
            if retries > 0:
                pre_retry_names = state.get("pre_execution_objects", [])
                if pre_retry_names:
                    rollback_code = (
                        "import bpy\n"
                        f"_pre_names = {pre_retry_names}\n"
                        "for obj in list(bpy.data.objects):\n"
                        "    if obj.name not in _pre_names:\n"
                        "        bpy.data.objects.remove(obj, do_unlink=True)\n"
                        "bpy.context.view_layer.update()\n"
                    )
                    try:
                        await mcp.execute_python(rollback_code)
                        logger.info("retry_rollback", retries=retries, kept=len(pre_retry_names))
                    except Exception as e:
                        logger.warning("retry_rollback_failed", error=str(e))

            # Snapshot object names BEFORE execution (for rollback on next retry)
            try:
                pre_scene = await mcp.get_scene_info()
                pre_objects = [o.get("name", "") for o in pre_scene.get("objects", [])]
            except Exception:
                pre_objects = []

            # MCP tool: execute_python — run the generated code
            result = await mcp.execute_python(code)

            execution_result = ""
            if isinstance(result, dict):
                execution_result = result.get("stdout", "") or result.get("result", "Code executed successfully")
            else:
                execution_result = str(result) if result else "Code executed successfully"

            # Force Material Preview + viewport refresh for accurate screenshots
            try:
                await mcp.execute_python(_VIEWPORT_REFRESH_CODE)
            except Exception:
                pass  # Non-critical — best effort viewport refresh

            # MCP tool: take_screenshot — capture for verification
            screenshot_base64 = ""
            if settings.enable_vision_verification:
                screenshot_base64 = await mcp.take_screenshot()

            # MCP tool: get_scene_info — update scene state
            scene_state = await mcp.get_scene_info()

            step_index = state.get("current_step_index", 0)
            logger.info(
                "code_executed",
                step=step_index + 1,
                result_preview=str(execution_result)[:100],
            )

            return {
                "execution_result": str(execution_result),
                "execution_error": "",
                "screenshot_base64": screenshot_base64,
                "scene_state": scene_state,
                "pre_execution_objects": pre_objects,
            }

    except RuntimeError as e:
        error_msg = str(e)
        logger.warning(
            "execution_failed",
            step=state.get("current_step_index", 0) + 1,
            error=error_msg[:200],
        )
        return {
            "execution_result": "",
            "execution_error": error_msg,
            "screenshot_base64": state.get("screenshot_base64", ""),
            "pre_execution_objects": state.get("pre_execution_objects", []),
        }

    except (ConnectionRefusedError, ConnectionError, OSError) as e:
        error_msg = f"Cannot connect to Blender: {e}"
        logger.error("blender_not_reachable", error=str(e))
        return {
            "execution_result": "",
            "execution_error": error_msg,
            "screenshot_base64": state.get("screenshot_base64", ""),
            "pre_execution_objects": state.get("pre_execution_objects", []),
        }
