"""MCPToolClient — async context-manager que los nodos del agente usan
para interactuar con Blender y servicios asociados.

Arquitectura MCP-First v0.7: todas las operaciones pasan por FastMCP Client
in-process, nunca por TCP directo. El MCP server se instancia una sola vez
y expone los mismos tools que usan los IDEs (Windsurf/Cursor).

Usage:
    async with MCPToolClient() as mcp:
        scene = await mcp.get_scene_info()
        screenshot = await mcp.take_screenshot()
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from fastmcp import Client

from blender_agent.logging import get_logger

logger = get_logger(__name__)


@lru_cache(maxsize=1)
def _get_mcp_server():
    """Singleton del MCP server — se crea una sola vez."""
    from blender_agent.mcp.server import create_mcp_server
    return create_mcp_server()


class MCPToolClient:
    """Async context-manager que envuelve FastMCP Client in-process.

    Cada instancia abre una sesión MCP al entrar y la cierra al salir.
    Todas las operaciones pasan por los MCP tools, aprovechando el
    error handling robusto de _safe_blender_call.
    """

    def __init__(self) -> None:
        self._client: Client | None = None

    async def __aenter__(self) -> MCPToolClient:
        self._client = Client(_get_mcp_server())
        await self._client.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._client:
            await self._client.__aexit__(exc_type, exc_val, exc_tb)
            self._client = None
        return None

    async def _call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> Any:
        """Llama a un tool MCP y retorna el resultado deserializado."""
        assert self._client is not None, "MCPToolClient no está conectado. Usa 'async with'."

        result = await self._client.call_tool(name, arguments or {})

        if not result.content:
            return {}

        first = result.content[0]
        text = getattr(first, "text", str(first))

        try:
            data = json.loads(text)
        except (json.JSONDecodeError, TypeError):
            data = text

        if isinstance(data, dict) and "error" in data:
            raise RuntimeError(data["error"])

        return data

    # ── Blender operations (via MCP tools) ──

    async def ping(self) -> bool:
        try:
            result = await self._call_tool("check_connection")
            return result.get("connected", False) if isinstance(result, dict) else False
        except Exception:
            return False

    async def get_scene_info(self) -> dict[str, Any]:
        return await self._call_tool("get_scene_info")

    async def take_screenshot(self) -> str:
        return await self._call_tool("take_screenshot")

    async def execute_python(self, code: str) -> dict[str, Any]:
        return await self._call_tool("execute_python", {"code": code})

    async def create_object(
        self,
        obj_type: str,
        name: str = "",
        location: tuple[float, float, float] = (0, 0, 0),
    ) -> dict[str, Any]:
        return await self._call_tool("create_object", {
            "obj_type": obj_type,
            "name": name,
            "location_x": location[0],
            "location_y": location[1],
            "location_z": location[2],
        })

    async def modify_object(self, name: str, **transforms: Any) -> dict[str, Any]:
        return await self._call_tool("modify_object", {"name": name, **transforms})

    async def apply_material(
        self, object_name: str, material_config: dict[str, Any]
    ) -> dict[str, Any]:
        return await self._call_tool("apply_material", {
            "object_name": object_name,
            "color_r": material_config.get("color", [0.8, 0.8, 0.8, 1.0])[0],
            "color_g": material_config.get("color", [0.8, 0.8, 0.8, 1.0])[1],
            "color_b": material_config.get("color", [0.8, 0.8, 0.8, 1.0])[2],
            "metallic": material_config.get("metallic", 0.0),
            "roughness": material_config.get("roughness", 0.5),
            "material_name": material_config.get("name", ""),
        })

    async def render_scene(self, **settings: Any) -> dict[str, Any]:
        return await self._call_tool("render_scene", settings)

    async def import_asset(self, source: str, path_or_url: str) -> dict[str, Any]:
        return await self._call_tool("import_asset", {"source": source, "path_or_url": path_or_url})

    # ── PolyHaven ──

    async def search_polyhaven(
        self, query: str = "", asset_type: str = "all"
    ) -> list[dict[str, Any]]:
        try:
            result = await self._call_tool("search_polyhaven", {"query": query, "asset_type": asset_type})
            return result if isinstance(result, list) else []
        except Exception as e:
            logger.debug("polyhaven_search_failed", error=str(e))
            return []

    # ── Skills ──

    async def get_skills(self) -> list[dict[str, str]]:
        try:
            result = await self._call_tool("get_skills")
            return result if isinstance(result, list) else []
        except Exception as e:
            logger.debug("skills_list_failed", error=str(e))
            return []

    async def search_skills(self, query: str) -> list[dict[str, str]]:
        try:
            result = await self._call_tool("search_skills", {"query": query})
            return result if isinstance(result, list) else []
        except Exception as e:
            logger.debug("skills_search_failed", error=str(e))
            return []

    async def create_skill(
        self,
        name: str,
        description: str,
        code: str,
        tags: list[str] | None = None,
    ) -> dict[str, str]:
        tag_str = ",".join(tags) if tags else ""
        return await self._call_tool("create_skill", {
            "name": name,
            "description": description,
            "code": code,
            "tags": tag_str,
        })

    async def execute_skill(
        self, skill_id: str, parameters: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        params_str = json.dumps(parameters) if parameters else "{}"
        return await self._call_tool("execute_skill", {"skill_id": skill_id, "parameters": params_str})

    # ── Blender API Introspection ──

    async def introspect_blender_api(self) -> dict[str, Any]:
        """Introspect the running Blender instance to extract real API info.

        Executes a probe script in Blender that discovers:
        - Blender version
        - Principled BSDF input names + types + defaults
        - Available modifier types
        - Available shader node types

        Returns:
            Dict with blender_version, principled_bsdf_inputs, modifier_types, shader_node_types.
        """
        probe_code = """
import json as _json

_result = {}

# Blender version
_result['blender_version'] = bpy.app.version_string

# Principled BSDF inputs — create a temp material to probe
_mat = bpy.data.materials.new('__api_probe__')
_mat.use_nodes = True
_tree = _mat.node_tree
_bsdf = _tree.nodes.get('Principled BSDF')
_inputs = []
if _bsdf:
    for _inp in _bsdf.inputs:
        _info = {'name': _inp.name, 'type': _inp.type}
        try:
            _dv = _inp.default_value
            if hasattr(_dv, '__iter__'):
                _info['default'] = [round(float(v), 4) for v in _dv]
            else:
                _info['default'] = round(float(_dv), 4)
        except Exception:
            _info['default'] = 'N/A'
        _inputs.append(_info)
_result['principled_bsdf_inputs'] = _inputs

# Probe key shader nodes — create each to discover their inputs/outputs
_node_catalog = {}
_probe_nodes = [
    'ShaderNodeTexNoise', 'ShaderNodeTexVoronoi', 'ShaderNodeTexWave',
    'ShaderNodeTexMusgrave', 'ShaderNodeTexGradient', 'ShaderNodeTexMagic',
    'ShaderNodeBump', 'ShaderNodeNormalMap', 'ShaderNodeDisplacement',
    'ShaderNodeValToRGB', 'ShaderNodeMixRGB', 'ShaderNodeMix',
    'ShaderNodeMapping', 'ShaderNodeTexCoord', 'ShaderNodeMath',
    'ShaderNodeMapRange', 'ShaderNodeFresnel', 'ShaderNodeLayerWeight',
    'ShaderNodeInvert', 'ShaderNodeHueSaturation',
    'ShaderNodeBsdfDiffuse', 'ShaderNodeBsdfGlass', 'ShaderNodeEmission',
]
for _ntype in _probe_nodes:
    try:
        _n = _tree.nodes.new(type=_ntype)
        _node_info = {
            'type': _ntype,
            'label': _n.bl_label if hasattr(_n, 'bl_label') else _ntype,
            'inputs': [{'name': i.name, 'type': i.type} for i in _n.inputs],
            'outputs': [{'name': o.name, 'type': o.type} for o in _n.outputs],
        }
        _node_catalog[_ntype] = _node_info
        _tree.nodes.remove(_n)
    except Exception:
        pass
_result['shader_node_catalog'] = _node_catalog

bpy.data.materials.remove(_mat)

# Available modifier types
try:
    _result['modifier_types'] = sorted([item.identifier for item in bpy.types.Modifier.bl_rna.properties['type'].enum_items])
except Exception:
    _result['modifier_types'] = []

# Available shader node types (all registered)
_shader_nodes = []
for _nt in dir(bpy.types):
    try:
        _cls = getattr(bpy.types, _nt, None)
        if _cls and hasattr(_cls, 'bl_rna') and hasattr(_cls.bl_rna, 'identifier'):
            if _cls.bl_rna.identifier.startswith('ShaderNode'):
                _shader_nodes.append(_cls.bl_rna.identifier)
    except Exception:
        pass
_result['shader_node_types'] = sorted(_shader_nodes)

result = _json.dumps(_result)
"""
        try:
            raw = await self.execute_python(probe_code)
            result_str = raw.get("result", "")
            if result_str and result_str != "Code executed successfully":
                return json.loads(result_str)
            # Fallback: check stdout
            stdout = raw.get("stdout", "")
            if stdout:
                return json.loads(stdout)
            return {}
        except Exception as e:
            logger.warning("introspect_blender_api_failed", error=str(e))
            return {}

    # ── Templates ──

    async def get_templates(self) -> list[dict[str, str]]:
        try:
            result = await self._call_tool("get_templates")
            return result if isinstance(result, list) else []
        except Exception as e:
            logger.debug("templates_list_failed", error=str(e))
            return []
