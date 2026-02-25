"""Perceive node — captures current Blender scene state, viewport screenshot,
and searches for relevant MCP tools context (PolyHaven assets, skills).

All Blender calls go through MCPToolClient (MCP-first architecture).
"""

from __future__ import annotations

import re

from blender_agent.agent.state import BlenderState
from blender_agent.config.settings import get_settings
from blender_agent.logging import get_logger
from blender_agent.mcp.tool_client import MCPToolClient

logger = get_logger(__name__)

# Keywords that suggest PolyHaven could provide useful assets
_POLYHAVEN_KEYWORDS = {
    "tree", "rock", "stone", "wood", "metal", "grass", "terrain",
    "brick", "concrete", "fabric", "leather", "marble", "floor",
    "wall", "sky", "sunset", "forest", "hdri", "environment",
    "table", "chair", "furniture", "plant", "bush", "flower",
    "árbol", "roca", "piedra", "madera", "metal", "pasto", "terreno",
    "ladrillo", "concreto", "tela", "cuero", "mármol", "piso",
    "pared", "cielo", "bosque", "ambiente", "mesa", "silla", "planta",
}


def _extract_search_terms(prompt: str) -> list[str]:
    """Extract potential PolyHaven search terms from user prompt."""
    words = set(re.findall(r'\w+', prompt.lower()))
    return list(words & _POLYHAVEN_KEYWORDS)[:3]


def _format_api_context(api_data: dict) -> str:
    """Format introspected Blender API data into a compact context string for LLM prompts."""
    sections = []

    version = api_data.get("blender_version", "unknown")
    sections.append(f"## Blender {version} — Live API Reference")

    # Principled BSDF inputs — the most critical info
    bsdf_inputs = api_data.get("principled_bsdf_inputs", [])
    if bsdf_inputs:
        lines = ["### Principled BSDF Valid Input Names (ONLY use these):"]
        for inp in bsdf_inputs:
            name = inp.get("name", "?")
            inp_type = inp.get("type", "?")
            default = inp.get("default", "?")
            if isinstance(default, list):
                default_str = f"({', '.join(str(round(v, 2)) for v in default[:4])})"
            else:
                default_str = str(default)
            lines.append(f"- `inputs[\"{name}\"]` type={inp_type} default={default_str}")
        sections.append("\n".join(lines))

    # Modifier types — compact list
    modifiers = api_data.get("modifier_types", [])
    if modifiers:
        sections.append(f"### Available Modifier Types ({len(modifiers)}):\n{', '.join(modifiers)}")

    # Shader node catalog — detailed inputs/outputs for key nodes
    node_catalog = api_data.get("shader_node_catalog", {})
    if node_catalog:
        lines = ["### Shader Node Catalog (use nodes.new(type=TYPE)):"]
        for ntype, info in sorted(node_catalog.items()):
            label = info.get("label", ntype)
            inp_names = [i["name"] for i in info.get("inputs", [])]
            out_names = [o["name"] for o in info.get("outputs", [])]
            lines.append(f"- `{ntype}` ({label}): inputs=[{', '.join(inp_names)}] outputs=[{', '.join(out_names)}]")
        sections.append("\n".join(lines))
    else:
        # Fallback to simple list
        shader_nodes = api_data.get("shader_node_types", [])
        if shader_nodes:
            useful = [n for n in shader_nodes if any(k in n for k in [
                "Principled", "Mix", "Noise", "Bump", "Normal", "ColorRamp",
                "Mapping", "TexCoord", "Image", "Emission", "Glass", "Glossy",
                "Diffuse", "Voronoi", "Wave", "Musgrave", "Math", "Fresnel",
                "LayerWeight", "Ambient", "Output", "RGB",
            ])]
            if useful:
                sections.append(f"### Key Shader Node Types:\n{', '.join(useful)}")

    return "\n\n".join(sections)


async def perceive_scene(state: BlenderState) -> dict:
    """Capture the current state of the Blender scene via MCP tools.

    Uses MCPToolClient for all Blender operations:
    - mcp.ping() — health check
    - mcp.get_scene_info() — scene objects, materials, cameras, lights
    - mcp.take_screenshot() — viewport capture for vision verification
    - mcp.search_polyhaven() — find relevant CC0 assets (first step only)
    - mcp.search_skills() — find reusable skills (first step only)

    Returns:
        Updated state with scene_state, screenshot_base64, polyhaven_assets, matched_skills.
    """
    settings = get_settings()
    step_index = state.get("current_step_index", 0)
    prompt = state.get("prompt", "")

    try:
        async with MCPToolClient() as mcp:
            # MCP tool: check_connection
            is_alive = await mcp.ping()
            if not is_alive:
                logger.warning("blender_ping_failed", hint="Blender may not be responsive")

            # Clean scene on first step of a NEW execution (not retries)
            existing_plan = state.get("plan", [])
            retry_plan = state.get("retry_plan", [])
            if step_index == 0 and not existing_plan and not retry_plan:
                try:
                    await mcp.execute_python(
                        "for obj in list(bpy.data.objects):\n"
                        "    bpy.data.objects.remove(obj, do_unlink=True)\n"
                        "for mat in list(bpy.data.materials):\n"
                        "    bpy.data.materials.remove(mat)\n"
                        "for col in list(bpy.data.collections):\n"
                        "    if col.name != 'Collection':\n"
                        "        bpy.data.collections.remove(col)\n"
                    )
                    logger.info("scene_cleaned_for_new_execution")
                except Exception as e:
                    logger.warning("scene_clean_failed", error=str(e))

            # MCP tool: get_scene_info
            scene_info = await mcp.get_scene_info()
            logger.info(
                "scene_perceived",
                objects_count=len(scene_info.get("objects", [])),
            )

            # MCP tool: take_screenshot
            screenshot_base64 = ""
            if settings.enable_vision_verification:
                screenshot_base64 = await mcp.take_screenshot()
                logger.debug("viewport_screenshot_captured", size_bytes=len(screenshot_base64))

            result: dict = {
                "scene_state": scene_info,
                "screenshot_base64": screenshot_base64,
            }

            # Blender API introspection — run if not yet cached in state
            existing_api_context = state.get("blender_api_context", "")
            if not existing_api_context:
                try:
                    api_data = await mcp.introspect_blender_api()
                    if api_data:
                        api_context = _format_api_context(api_data)
                        result["blender_api_context"] = api_context
                        logger.info(
                            "blender_api_introspected",
                            version=api_data.get("blender_version", "?"),
                            bsdf_inputs=len(api_data.get("principled_bsdf_inputs", [])),
                            modifiers=len(api_data.get("modifier_types", [])),
                        )
                except Exception as e:
                    logger.warning("blender_api_introspection_failed", error=str(e))

            # Only search PolyHaven + skills on first step (avoid repeated API calls)
            if step_index == 0 and prompt:
                # MCP tool: search_polyhaven
                polyhaven_assets: list[dict] = []
                terms = _extract_search_terms(prompt)
                for term in terms:
                    assets = await mcp.search_polyhaven(query=term, asset_type="all")
                    if assets and not any("error" in a for a in assets):
                        polyhaven_assets.extend(assets[:3])
                polyhaven_assets = polyhaven_assets[:8]
                if polyhaven_assets:
                    logger.info("polyhaven_search", terms=terms, results_count=len(polyhaven_assets))

                # MCP tool: search_skills
                words = [w for w in prompt.lower().split() if len(w) > 3][:3]
                query = " ".join(words) if words else prompt[:50]
                matched_skills = await mcp.search_skills(query)
                matched_skills = matched_skills[:5]
                if matched_skills:
                    logger.info("skills_search", query=query, results_count=len(matched_skills))

                # MCP tool: get_templates — catalog of available scene templates
                available_templates: list[dict] = []
                try:
                    available_templates = await mcp.get_templates()
                    if available_templates:
                        logger.debug("templates_loaded", count=len(available_templates))
                except Exception:
                    pass

                # MCP tool: get_skills — full skills catalog for planner context
                all_skills: list[dict] = []
                try:
                    all_skills = await mcp.get_skills()
                    if all_skills:
                        logger.debug("skills_catalog_loaded", count=len(all_skills))
                except Exception:
                    pass

                result["polyhaven_assets"] = polyhaven_assets
                result["matched_skills"] = matched_skills
                result["available_templates"] = available_templates
                result["available_skills"] = all_skills

            return result

    except (ConnectionRefusedError, ConnectionError, OSError) as e:
        logger.warning("blender_not_connected", error=str(e), hint="Proceeding without scene context")
        return {
            "scene_state": {"objects": [], "error": f"Blender connection error: {e}"},
            "screenshot_base64": "",
            "polyhaven_assets": [],
            "matched_skills": [],
        }
