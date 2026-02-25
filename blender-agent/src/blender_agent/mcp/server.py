"""FastMCP server — exposes Blender tools via the Model Context Protocol.

This is the main MCP server that AI clients (Claude Desktop, Cursor, Windsurf, etc.)
connect to. It exposes tools for controlling Blender and running the autonomous agent.
"""

from __future__ import annotations

import json
from typing import Any

from fastmcp import FastMCP

# Only import lightweight essentials at startup — heavy deps are lazy-loaded inside tools
from blender_agent.blender.tcp_client import BlenderTCPClient
from blender_agent.config.settings import get_settings
from blender_agent.logging import get_logger

logger = get_logger(__name__)


async def _safe_blender_call(fn, *args, **kwargs) -> dict[str, Any]:
    """Wrap a Blender TCP call with robust error handling to prevent MCP server crashes."""
    client = BlenderTCPClient()
    try:
        await client.connect()
        return await fn(client, *args, **kwargs)
    except ConnectionRefusedError:
        return {"error": "Blender no está conectado. Asegúrate de que Blender está abierto con el addon habilitado y el server iniciado en el puerto 9876."}
    except ConnectionError as e:
        return {"error": f"Error de conexión con Blender: {e}"}
    except RuntimeError as e:
        return {"error": f"Error de Blender: {e}"}
    except Exception as e:
        logger.error("mcp_tool_error", error=str(e), error_type=type(e).__name__)
        return {"error": f"Error inesperado: {type(e).__name__}: {e}"}
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass


def create_mcp_server() -> FastMCP:
    """Create and configure the FastMCP server with all Blender tools."""

    mcp = FastMCP(
        name="blender-agent",
        version="0.2.0",
        instructions=(
            "AI-powered Blender 3D modeling agent with multi-agent orchestration, "
            "vision-in-the-loop verification, and autonomous task execution."
        ),
    )

    # ── Reactive Tools (single operations) ──

    @mcp.tool()
    async def get_scene_info() -> dict[str, Any]:
        """Get current Blender scene information including all objects, materials, cameras, and lights.

        Returns a structured dict with the complete scene state.
        Use this to understand what's currently in the scene before making changes.
        """
        return await _safe_blender_call(lambda c: c.get_scene_info())

    @mcp.tool()
    async def execute_python(code: str) -> dict[str, Any]:
        """Execute arbitrary Python code inside Blender's context.

        The code has access to the `bpy` module (already imported).
        Use this for any Blender operation: creating objects, applying modifiers,
        setting materials, adjusting cameras, rendering, etc.

        Args:
            code: Python code to execute in Blender. Must be valid bpy code.
                  Do NOT include `import bpy` — it's already available.

        Returns:
            Execution result with stdout and any return values.
        """
        return await _safe_blender_call(lambda c: c.execute_python(code))

    @mcp.tool()
    async def take_screenshot() -> str:
        """Capture a screenshot of the current Blender 3D viewport.

        Returns a base64-encoded PNG image of what's currently visible
        in the viewport. Useful for verifying the result of operations.

        Returns:
            Base64-encoded PNG string.
        """
        import socket as _socket

        settings = get_settings()
        s = _socket.socket()
        s.settimeout(30)
        try:
            s.connect((settings.blender_host, settings.blender_port))
            cmd = json.dumps({"command": "take_screenshot", "params": {}}).encode() + b"\n"
            s.sendall(cmd)

            # Read full response — screenshots can be 2MB+
            chunks: list[bytes] = []
            while True:
                chunk = s.recv(4_194_304)  # 4MB buffer
                if not chunk:
                    break
                chunks.append(chunk)
                raw = b"".join(chunks)
                if raw.endswith(b"\n"):
                    break

            data = json.loads(b"".join(chunks))
            if data.get("status") == "ok":
                return data["data"].get("image_base64", "")
            return f"Error: {data.get('data', {}).get('error', 'Unknown')}"
        finally:
            s.close()

    @mcp.tool()
    async def create_object(
        obj_type: str,
        name: str = "",
        location_x: float = 0.0,
        location_y: float = 0.0,
        location_z: float = 0.0,
    ) -> dict[str, Any]:
        """Create a primitive 3D object in Blender.

        Args:
            obj_type: Type of primitive. One of: cube, sphere, cylinder, plane, cone, torus, monkey.
            name: Optional name for the object.
            location_x: X position.
            location_y: Y position.
            location_z: Z position.

        Returns:
            Info about the created object.
        """
        return await _safe_blender_call(
            lambda c: c.create_object(
                obj_type=obj_type,
                name=name or None,
                location=(location_x, location_y, location_z),
            )
        )

    @mcp.tool()
    async def modify_object(
        name: str,
        location_x: float | None = None,
        location_y: float | None = None,
        location_z: float | None = None,
        scale_x: float | None = None,
        scale_y: float | None = None,
        scale_z: float | None = None,
        rotation_x: float | None = None,
        rotation_y: float | None = None,
        rotation_z: float | None = None,
    ) -> dict[str, Any]:
        """Modify an existing object's transform properties.

        Args:
            name: Name of the object in Blender.
            location_x: New X position (None to keep current).
            location_y: New Y position (None to keep current).
            location_z: New Z position (None to keep current).
            scale_x: New X scale (None to keep current).
            scale_y: New Y scale (None to keep current).
            scale_z: New Z scale (None to keep current).
            rotation_x: New X rotation in radians (None to keep current).
            rotation_y: New Y rotation in radians (None to keep current).
            rotation_z: New Z rotation in radians (None to keep current).

        Returns:
            Updated object info.
        """
        transforms: dict[str, Any] = {}
        if any(v is not None for v in [location_x, location_y, location_z]):
            transforms["location"] = [
                location_x or 0, location_y or 0, location_z or 0
            ]
        if any(v is not None for v in [scale_x, scale_y, scale_z]):
            transforms["scale"] = [scale_x or 1, scale_y or 1, scale_z or 1]
        if any(v is not None for v in [rotation_x, rotation_y, rotation_z]):
            transforms["rotation"] = [
                rotation_x or 0, rotation_y or 0, rotation_z or 0
            ]

        return await _safe_blender_call(lambda c: c.modify_object(name, **transforms))

    @mcp.tool()
    async def apply_material(
        object_name: str,
        color_r: float = 0.8,
        color_g: float = 0.8,
        color_b: float = 0.8,
        metallic: float = 0.0,
        roughness: float = 0.5,
        material_name: str = "",
    ) -> dict[str, Any]:
        """Apply a PBR material to an object.

        Args:
            object_name: Name of the target object.
            color_r: Red channel (0.0-1.0).
            color_g: Green channel (0.0-1.0).
            color_b: Blue channel (0.0-1.0).
            metallic: Metallic value (0.0-1.0).
            roughness: Roughness value (0.0-1.0).
            material_name: Optional name for the material.

        Returns:
            Material application result.
        """
        material_config = {
            "color": [color_r, color_g, color_b, 1.0],
            "metallic": metallic,
            "roughness": roughness,
        }
        if material_name:
            material_config["name"] = material_name

        return await _safe_blender_call(lambda c: c.apply_material(object_name, material_config))

    @mcp.tool()
    async def render_scene(
        engine: str = "CYCLES",
        resolution_x: int = 1920,
        resolution_y: int = 1080,
        samples: int = 128,
    ) -> dict[str, Any]:
        """Render the current scene.

        Args:
            engine: Render engine ('CYCLES' or 'BLENDER_EEVEE_NEXT').
            resolution_x: Output width in pixels.
            resolution_y: Output height in pixels.
            samples: Number of render samples.

        Returns:
            Render result info including output path.
        """
        return await _safe_blender_call(
            lambda c: c.render_scene(
                engine=engine,
                resolution_x=resolution_x,
                resolution_y=resolution_y,
                samples=samples,
            )
        )

    @mcp.tool()
    async def import_asset(source: str, path_or_url: str) -> dict[str, Any]:
        """Import a 3D asset into the current scene.

        Args:
            source: Asset source — 'file' (local path), 'polyhaven' (free assets), or 'sketchfab'.
            path_or_url: File path or asset URL/ID.

        Returns:
            Import result with imported object names.
        """
        return await _safe_blender_call(lambda c: c.import_asset(source, path_or_url))

    # ── Autonomous Agent Tool (the differentiator) ──

    @mcp.tool()
    async def autonomous_task(prompt: str) -> str:
        """Execute a complex 3D modeling task autonomously using the multi-agent pipeline.

        This is the most powerful tool — it uses a team of specialized AI agents:
        - Planner: Decomposes your request into steps
        - Coder: Generates bpy Python code for each step
        - Verifier: Checks each result visually via viewport screenshots

        The agents work in a loop: perceive → plan → generate → execute → verify → repeat
        until the task is complete or max steps are reached.

        Args:
            prompt: Natural language description of what you want to create.
                    Be as specific as possible for best results.
                    Examples:
                    - "Create a low-poly house with a red roof and chimney"
                    - "Build an Eiffel Tower with metallic materials"
                    - "Set up a studio lighting scene with 3-point lighting"

        Returns:
            Summary of all completed steps and final result.
        """
        try:
            from blender_agent.agent.graph import BlenderAgentGraph
            graph = BlenderAgentGraph()
            result = await graph.run(prompt=prompt, mode="autonomous")
            return result.get("final_summary", "Task completed — no summary available.")
        except Exception as e:
            logger.error("autonomous_task_error", error=str(e), error_type=type(e).__name__)
            return f"Error ejecutando tarea autónoma: {type(e).__name__}: {e}"

    # ── Utility Tools ──

    @mcp.tool()
    async def check_connection() -> dict[str, Any]:
        """Check if Blender is running and the addon server is reachable.

        Returns:
            Connection status with Blender version info if connected.
        """
        client = BlenderTCPClient()
        try:
            is_connected = await client.ping()
            if is_connected:
                scene = await client.get_scene_info()
                return {
                    "connected": True,
                    "blender_version": scene.get("blender_version", "unknown"),
                    "objects_in_scene": len(scene.get("objects", [])),
                }
            return {"connected": False, "error": "Blender did not respond to ping"}
        except Exception as e:
            return {"connected": False, "error": str(e)}
        finally:
            await client.disconnect()

    @mcp.tool()
    async def rag_stats() -> dict[str, int]:
        """Get statistics about the RAG knowledge base.

        Returns document counts for each collection:
        - bpy_api_docs: Blender Python API documentation
        - bpy_examples: Working code examples
        - user_history: Past successful commands
        - skills_library: Community-shared skills
        """
        try:
            from blender_agent.rag.chroma_store import ChromaStore
            store = ChromaStore()
            return store.get_stats()
        except Exception as e:
            return {"error": f"RAG no disponible: {e}"}

    # ── Phase 2: RAG Indexing ──

    @mcp.tool()
    async def index_rag(target: str = "all") -> dict[str, Any]:
        """Index bpy documentation and examples into the RAG knowledge base.

        Run this once after installation to populate the vector database with
        Blender Python API docs and curated code examples.

        Args:
            target: What to index — 'all', 'examples', or 'docs'.

        Returns:
            Number of documents indexed per collection.
        """
        try:
            from blender_agent.rag.indexer import index_docs, index_examples
            from blender_agent.rag.chroma_store import ChromaStore

            store = ChromaStore()
            result: dict[str, Any] = {}

            if target in ("all", "examples"):
                result["examples_indexed"] = index_examples(store)
            if target in ("all", "docs"):
                result["docs_indexed"] = index_docs(store)

            result["stats"] = store.get_stats()
            return result
        except Exception as e:
            return {"error": f"RAG indexing failed: {e}"}

    # ── Phase 3: Cost Tracking ──

    _cost_tracker_instance = None

    @mcp.tool()
    async def session_cost() -> dict[str, Any]:
        """Get the current session's LLM usage cost breakdown.

        Returns total tokens, cost in USD, and breakdown by agent role.
        """
        nonlocal _cost_tracker_instance
        try:
            if _cost_tracker_instance is None:
                from blender_agent.agent.cost_tracker import CostTracker
                _cost_tracker_instance = CostTracker()
            return _cost_tracker_instance.get_summary()
        except Exception as e:
            return {"error": f"Cost tracker no disponible: {e}"}

    # ── Phase 4: Batch Pipeline ──

    @mcp.tool()
    async def batch_pipeline(steps: str) -> str:
        """Execute a batch pipeline of Blender commands — no LLM calls, zero cost.

        Each step is a JSON object with 'command', 'params', and optional 'label'.
        Steps are executed sequentially in Blender.

        Args:
            steps: JSON string of an array of step objects. Example:
                   [{"command": "create_object", "params": {"type": "cube"}, "label": "Add cube"},
                    {"command": "apply_material", "params": {"object_name": "Cube", "material": {"color": [1,0,0,1]}}}]

        Returns:
            Summary of batch execution results.
        """
        import json

        try:
            steps_list = json.loads(steps)
        except json.JSONDecodeError as e:
            return f"Invalid JSON: {e}"

        try:
            from blender_agent.agent.batch import BatchPipeline
            pipeline = BatchPipeline.from_list(steps_list)
            results = await pipeline.run(stop_on_error=False)
            return pipeline.get_summary(results)
        except Exception as e:
            return f"Error en batch pipeline: {e}"

    # ── Phase 4: Templates ──

    @mcp.tool()
    async def apply_template(template_name: str) -> dict[str, Any]:
        """Apply a pre-built scene template to quickly set up common 3D environments.

        Available templates: studio_lighting, low_poly_landscape,
        architectural_interior, product_showcase.

        Args:
            template_name: Name of the template to apply.

        Returns:
            Execution result.
        """
        from blender_agent.agent.templates import get_template, list_templates
        template = get_template(template_name)
        if not template:
            available = [t["name"] for t in list_templates()]
            return {"error": f"Template '{template_name}' not found. Available: {available}"}

        async def _run_template(c):
            result = await c.execute_python(template["code"])
            return {"template": template_name, "description": template["description"], "result": result}
        return await _safe_blender_call(_run_template)

    @mcp.tool()
    async def get_templates() -> list[dict[str, str]]:
        """List all available scene templates with descriptions.

        Returns:
            List of templates with name, description, and category.
        """
        from blender_agent.agent.templates import list_templates
        return list_templates()

    # ── Phase 4: PolyHaven Assets ──

    @mcp.tool()
    async def search_polyhaven(
        query: str = "",
        asset_type: str = "all",
    ) -> list[dict[str, Any]]:
        """Search PolyHaven for free CC0 3D assets, HDRIs, and textures.

        PolyHaven provides thousands of free assets for commercial use.

        Args:
            query: Search query (e.g., 'forest', 'wooden table', 'sunset').
            asset_type: Filter by type — 'hdris', 'textures', 'models', or 'all'.

        Returns:
            List of matching assets with id, name, type, and categories.
        """
        try:
            from blender_agent.integrations.polyhaven import search_assets as ph_search
            return ph_search(asset_type=asset_type, search=query)
        except Exception as e:
            return [{"error": f"PolyHaven no disponible: {e}"}]

    # ── Phase 5: Skills ──

    @mcp.tool()
    async def get_skills() -> list[dict[str, str]]:
        """List all available skills in the library.

        Skills are reusable 3D modeling recipes that can be executed with parameters.

        Returns:
            List of skills with id, name, description, tags, and author.
        """
        try:
            from blender_agent.skills.manager import SkillManager
            manager = SkillManager()
            return manager.list_skills()
        except Exception as e:
            return [{"error": f"Skills no disponible: {e}"}]

    @mcp.tool()
    async def execute_skill(skill_id: str, parameters: str = "{}") -> list[dict[str, Any]]:
        """Execute a skill from the library in Blender.

        Args:
            skill_id: The skill identifier (e.g., 'low_poly_tree').
            parameters: JSON string of parameter overrides (e.g., '{"height": 5.0}').

        Returns:
            List of step results.
        """
        import json

        try:
            from blender_agent.skills.manager import SkillManager
            manager = SkillManager()
            params = json.loads(parameters) if parameters else {}
        except json.JSONDecodeError:
            params = {}
        except Exception as e:
            return [{"error": f"Skills no disponible: {e}"}]

        return await manager.execute_skill(skill_id, params)

    @mcp.tool()
    async def create_skill(
        name: str,
        description: str,
        code: str,
        tags: str = "",
    ) -> dict[str, str]:
        """Create a new reusable skill from bpy code.

        The code will be saved as a single-step skill that can be executed later.

        Args:
            name: Skill name (e.g., 'Low-Poly Tree').
            description: What the skill does.
            code: The bpy Python code for the skill.
            tags: Comma-separated tags (e.g., 'low-poly,nature,tree').

        Returns:
            The created skill ID.
        """
        from blender_agent.skills.manager import SkillManager
        manager = SkillManager()
        tag_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else []
        skill_id = manager.create_skill(
            name=name,
            description=description,
            steps=[{"type": "code", "code": code}],
            tags=tag_list,
        )
        return {"skill_id": skill_id, "name": name, "message": f"Skill '{name}' created successfully"}

    @mcp.tool()
    async def search_skills(query: str) -> list[dict[str, str]]:
        """Search the skills library by name, description, or tags.

        Args:
            query: Search query.

        Returns:
            Matching skills.
        """
        from blender_agent.skills.manager import SkillManager
        manager = SkillManager()
        return manager.search_skills(query)

    # ── Phase 4: Watch Mode ──

    _watcher = None

    @mcp.tool()
    async def start_watcher(interval: float = 3.0) -> dict[str, str]:
        """Start the scene watcher — monitors Blender for changes and suggests improvements.

        The watcher polls the scene state at the given interval and uses AI to
        provide real-time suggestions for topology, materials, lighting, and performance.

        Args:
            interval: Polling interval in seconds (default 3.0).

        Returns:
            Watcher status.
        """
        nonlocal _watcher
        try:
            if _watcher and _watcher.is_running:
                return {"status": "already_running"}

            from blender_agent.agent.watch import SceneWatcher
            _watcher = SceneWatcher(poll_interval=interval)
            await _watcher.start()
            return {"status": "started", "interval": interval}
        except Exception as e:
            return {"status": "error", "error": str(e)}

    @mcp.tool()
    async def stop_watcher() -> dict[str, str]:
        """Stop the scene watcher."""
        nonlocal _watcher
        if _watcher and _watcher.is_running:
            await _watcher.stop()
            return {"status": "stopped"}
        return {"status": "not_running"}

    return mcp
