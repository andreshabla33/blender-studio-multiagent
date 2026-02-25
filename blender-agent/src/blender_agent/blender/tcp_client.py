"""Async TCP client for communicating with the Blender addon socket server."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from blender_agent.config.settings import get_settings
from blender_agent.logging import get_logger

logger = get_logger(__name__)


class BlenderTCPClient:
    """Async TCP client that sends JSON-RPC commands to the Blender addon.

    The addon runs a TCP socket server inside Blender (main thread via timer),
    accepting JSON commands and returning JSON responses.

    Protocol:
        Request:  {"command": "<name>", "params": {<...>}} + newline
        Response: {"status": "ok"|"error", "data": <...>} + newline
    """

    def __init__(self, host: str | None = None, port: int | None = None) -> None:
        settings = get_settings()
        self.host = host or settings.blender_host
        self.port = port or settings.blender_port
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None

    async def connect(self) -> None:
        """Establish TCP connection to the Blender addon."""
        try:
            self._reader, self._writer = await asyncio.open_connection(
                self.host, self.port, limit=52428800  # 50MB limit for large base64 images
            )
            logger.info("blender_connected", host=self.host, port=self.port)
        except ConnectionRefusedError:
            logger.error(
                "blender_connection_refused",
                host=self.host,
                port=self.port,
                hint="Make sure Blender is running with the addon enabled and server started",
            )
            raise

    async def disconnect(self) -> None:
        """Close the TCP connection."""
        if self._writer:
            try:
                self._writer.close()
                await self._writer.wait_closed()
            except (OSError, ConnectionError):
                pass  # Socket already dead — common on Windows (WinError 64)
            finally:
                self._reader = None
                self._writer = None
            logger.info("blender_disconnected")

    async def send(self, command: str, params: dict[str, Any] | None = None, _max_retries: int = 3) -> dict[str, Any]:
        """Send a command to Blender and return the response.

        Includes automatic retry with reconnection for transient OS errors
        (e.g., WinError 64 on Windows after many rapid connect/disconnect cycles).

        Args:
            command: The command name (e.g., 'get_scene_info', 'execute_python').
            params: Optional parameters for the command.
            _max_retries: Number of retry attempts on connection errors.

        Returns:
            The response data from Blender.

        Raises:
            ConnectionError: If not connected to Blender after all retries.
            RuntimeError: If Blender returns an error response.
        """
        last_error: Exception | None = None

        for attempt in range(_max_retries):
            try:
                if not self._writer or not self._reader:
                    await self.connect()

                assert self._writer is not None
                assert self._reader is not None

                request = {"command": command, "params": params or {}}
                request_bytes = json.dumps(request).encode("utf-8") + b"\n"

                logger.debug("blender_send", command=command, params_keys=list((params or {}).keys()))

                self._writer.write(request_bytes)
                await self._writer.drain()

                response_line = await asyncio.wait_for(self._reader.readline(), timeout=120.0)

                if not response_line:
                    raise ConnectionError("Blender closed the connection unexpectedly")

                response = json.loads(response_line.decode("utf-8"))

                if response.get("status") == "error":
                    error_msg = response.get("data", {}).get("message", "Unknown Blender error")
                    logger.error("blender_error", command=command, error=error_msg)
                    raise RuntimeError(f"Blender error: {error_msg}")

                logger.debug("blender_response", command=command, status=response.get("status"))
                return response.get("data") or {}

            except RuntimeError:
                raise
            except (OSError, ConnectionError, asyncio.TimeoutError) as e:
                last_error = e
                logger.warning(
                    "blender_send_retry",
                    command=command,
                    attempt=attempt + 1,
                    max_retries=_max_retries,
                    error=str(e),
                )
                # Force-close stale connection
                try:
                    await self.disconnect()
                except Exception:
                    self._reader = None
                    self._writer = None
                # Wait before reconnecting — gives Windows time to release the socket
                await asyncio.sleep(0.5 * (attempt + 1))

        raise ConnectionError(
            f"Failed to send '{command}' after {_max_retries} retries: {last_error}"
        )

    async def get_scene_info(self) -> dict[str, Any]:
        """Get current Blender scene information (objects, materials, cameras, lights)."""
        return await self.send("get_scene_info")

    async def execute_python(self, code: str) -> dict[str, Any]:
        """Execute arbitrary Python code inside Blender's context.

        Args:
            code: Python code string to execute in Blender (has access to bpy).

        Returns:
            Execution result with stdout, stderr, and return value.
        """
        return await self.send("execute_python", {"code": code})

    async def take_screenshot(self) -> str:
        """Capture a viewport screenshot and return it as base64-encoded PNG.

        Returns:
            Base64-encoded PNG string of the current 3D viewport.
        """
        result = await self.send("take_screenshot")
        return result.get("image_base64", "")

    async def create_object(
        self,
        obj_type: str,
        name: str | None = None,
        location: tuple[float, float, float] = (0, 0, 0),
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Create a primitive object in Blender.

        Args:
            obj_type: Type of primitive ('cube', 'sphere', 'cylinder', 'plane', 'cone', 'torus').
            name: Optional name for the object.
            location: (x, y, z) position.
            **kwargs: Additional parameters (size, radius, segments, etc.).
        """
        params = {"type": obj_type, "location": list(location), **kwargs}
        if name:
            params["name"] = name
        return await self.send("create_object", params)

    async def modify_object(self, name: str, **transforms: Any) -> dict[str, Any]:
        """Modify an existing object's transforms or properties.

        Args:
            name: Name of the object in Blender.
            **transforms: Properties to modify (location, rotation, scale, etc.).
        """
        return await self.send("modify_object", {"name": name, **transforms})

    async def apply_material(
        self, object_name: str, material_config: dict[str, Any]
    ) -> dict[str, Any]:
        """Apply or create a material on an object.

        Args:
            object_name: Target object name.
            material_config: Material properties (color, metallic, roughness, etc.).
        """
        return await self.send(
            "apply_material", {"object_name": object_name, "material": material_config}
        )

    async def render_scene(self, **settings: Any) -> dict[str, Any]:
        """Render the current scene with given settings.

        Args:
            **settings: Render settings (engine, resolution_x, resolution_y, samples, etc.).
        """
        return await self.send("render_scene", settings)

    async def import_asset(self, source: str, path_or_url: str) -> dict[str, Any]:
        """Import a 3D asset into the scene.

        Args:
            source: Asset source ('file', 'polyhaven', 'sketchfab').
            path_or_url: File path or URL of the asset.
        """
        return await self.send("import_asset", {"source": source, "path_or_url": path_or_url})

    async def ping(self) -> bool:
        """Check if Blender addon is reachable."""
        try:
            result = await self.send("ping")
            return result.get("pong", False)
        except Exception:
            return False
