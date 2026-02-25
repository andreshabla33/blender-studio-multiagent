"""Cliente MCP para BlenderAgent Studio.

Soporta dos modos de conexión al MCP server:

1. **In-process** (local/dev): Conecta directamente al objeto FastMCP en memoria.
   No requiere red. Ideal para desarrollo local.

2. **HTTP remoto** (web/producción): Conecta al MCP server via HTTP.
   El usuario ejecuta `python -m blender_agent --http` en su máquina
   y el backend web se conecta a su URL.

Modo controlado por la variable de entorno MCP_URL:
    - No definida o vacía → modo in-process (local)
    - Definida (ej: http://localhost:8080/mcp) → modo HTTP remoto (web)

Arquitectura local:
    FastAPI backend → FastMCP Client (in-process) → MCP Tools → TCP:9876 → Blender

Arquitectura web:
    FastAPI backend → HTTP → MCP Server (usuario) → TCP:9876 → Blender
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from fastmcp import Client

from blender_agent.mcp.server import create_mcp_server


@lru_cache(maxsize=1)
def _get_mcp_server():
    """Singleton del MCP server — se crea una sola vez (solo modo in-process)."""
    return create_mcp_server()


def _get_mcp_url() -> str | None:
    """Obtiene la URL del MCP server remoto desde env var.

    Returns:
        URL del MCP server (ej: 'http://localhost:8080/mcp') o None para modo in-process.
    """
    import os
    url = os.environ.get("MCP_URL", "").strip()
    return url if url else None


class MCPClient:
    """Cliente MCP que envuelve FastMCP Client para uso desde el backend.

    Conecta in-process al MCP server (misma instancia, sin network).
    Cada llamada abre y cierra sesión para evitar state leaks.
    """

    def __init__(self, mcp_url: str | None = None):
        self._mcp_url = mcp_url or _get_mcp_url()
        if self._mcp_url:
            # Modo HTTP remoto (web/producción)
            self._transport = self._mcp_url
        else:
            # Modo in-process (local/dev)
            self._transport = _get_mcp_server()

    async def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> Any:
        """Llama a un tool MCP y retorna el resultado deserializado.

        Args:
            name: Nombre del tool MCP (ej: 'create_object', 'execute_python').
            arguments: Argumentos del tool como dict.

        Returns:
            Resultado deserializado (dict, str, list, etc.)

        Raises:
            RuntimeError: Si el tool retorna un error.
        """
        async with Client(self._transport) as client:
            result = await client.call_tool(name, arguments or {})

            if not result.content:
                return {}

            # Extraer texto del primer bloque de contenido
            first = result.content[0]
            text = getattr(first, "text", str(first))

            # Intentar deserializar como JSON
            try:
                data = json.loads(text)
            except (json.JSONDecodeError, TypeError):
                data = text

            # Si el MCP tool retornó un error, propagarlo
            if isinstance(data, dict) and "error" in data:
                raise RuntimeError(data["error"])

            return data

    # ── Shortcuts para los tools más usados ──

    async def check_connection(self) -> dict[str, Any]:
        """Verifica conexión con Blender."""
        return await self.call_tool("check_connection")

    async def get_scene_info(self) -> dict[str, Any]:
        """Obtiene info de la escena actual."""
        return await self.call_tool("get_scene_info")

    async def execute_python(self, code: str) -> dict[str, Any]:
        """Ejecuta código Python en Blender."""
        return await self.call_tool("execute_python", {"code": code})

    async def take_screenshot(self) -> str:
        """Captura screenshot del viewport. Retorna base64 PNG."""
        return await self.call_tool("take_screenshot")

    async def create_object(
        self,
        obj_type: str,
        name: str = "",
        location_x: float = 0.0,
        location_y: float = 0.0,
        location_z: float = 0.0,
    ) -> dict[str, Any]:
        """Crea un objeto primitivo en Blender."""
        return await self.call_tool("create_object", {
            "obj_type": obj_type,
            "name": name,
            "location_x": location_x,
            "location_y": location_y,
            "location_z": location_z,
        })

    async def modify_object(self, name: str, **transforms) -> dict[str, Any]:
        """Modifica transforms de un objeto."""
        return await self.call_tool("modify_object", {"name": name, **transforms})

    async def apply_material(
        self,
        object_name: str,
        color_r: float = 0.8,
        color_g: float = 0.8,
        color_b: float = 0.8,
        metallic: float = 0.0,
        roughness: float = 0.5,
        material_name: str = "",
    ) -> dict[str, Any]:
        """Aplica material PBR a un objeto."""
        return await self.call_tool("apply_material", {
            "object_name": object_name,
            "color_r": color_r,
            "color_g": color_g,
            "color_b": color_b,
            "metallic": metallic,
            "roughness": roughness,
            "material_name": material_name,
        })

    async def render_scene(self, **settings) -> dict[str, Any]:
        """Renderiza la escena actual."""
        return await self.call_tool("render_scene", settings)

    async def autonomous_task(self, prompt: str) -> str:
        """Ejecuta tarea autónoma con el pipeline multi-agente."""
        return await self.call_tool("autonomous_task", {"prompt": prompt})

    async def apply_template(self, template_name: str) -> dict[str, Any]:
        """Aplica un template de escena."""
        return await self.call_tool("apply_template", {"template_name": template_name})

    async def get_templates(self) -> list[dict[str, str]]:
        """Lista templates disponibles."""
        return await self.call_tool("get_templates")

    async def batch_pipeline(self, steps: str) -> str:
        """Ejecuta batch pipeline de comandos."""
        return await self.call_tool("batch_pipeline", {"steps": steps})


def get_mcp_client() -> MCPClient:
    """Crea una instancia del cliente MCP.

    Modo determinado por MCP_URL:
        - No definida → in-process (local)
        - Definida → HTTP remoto (web)
    """
    return MCPClient()
