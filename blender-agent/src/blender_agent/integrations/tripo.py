"""Tripo AI API integration — text/image to 3D model generation.

Tripo AI generates high-fidelity 3D models from text or image prompts.
This module provides async functions to:
1. Submit generation tasks (text_to_model, image_to_model)
2. Poll task status until completion
3. Download the resulting GLB/FBX model
4. Import the model into Blender via MCPToolClient

API Reference: https://platform.tripo3d.ai/docs/generation
Requires: TRIPO_API_KEY environment variable or settings configuration.
"""

from __future__ import annotations

import asyncio
import os
import tempfile
from pathlib import Path
from typing import Any

import httpx

from blender_agent.logging import get_logger

logger = get_logger(__name__)

TRIPO_API_BASE = "https://api.tripo3d.ai/v2/openapi"
TRIPO_POLL_INTERVAL = 5  # seconds between status checks
TRIPO_MAX_WAIT = 300  # max seconds to wait for generation (5 min)

# Model versions available
TRIPO_MODEL_VERSIONS = [
    "v2.5-20250123",
    "v2.0-20240919",
    "default",
]


def _get_api_key() -> str:
    """Get the Tripo AI API key from environment or settings."""
    key = os.environ.get("TRIPO_API_KEY", "")
    if not key:
        try:
            from blender_agent.config.settings import get_settings
            key = getattr(get_settings(), "tripo_api_key", "")
        except Exception:
            pass
    if not key:
        raise ValueError(
            "TRIPO_API_KEY not configured. Set it as environment variable "
            "or in settings."
        )
    return key


async def generate_from_text(
    prompt: str,
    model_version: str = "v2.5-20250123",
    texture: bool = True,
    pbr: bool = True,
    auto_size: bool = True,
    face_limit: int | None = None,
) -> dict[str, Any]:
    """Submit a text-to-model generation task to Tripo AI.

    Args:
        prompt: Text description of the 3D model to generate.
        model_version: Tripo model version to use.
        texture: Enable texture generation.
        pbr: Enable PBR materials.
        auto_size: Auto-scale to real-world dimensions.
        face_limit: Optional face count limit.

    Returns:
        Task info dict with task_id.
    """
    api_key = _get_api_key()

    payload: dict[str, Any] = {
        "type": "text_to_model",
        "prompt": prompt,
        "model_version": model_version,
        "texture": texture,
        "pbr": pbr,
        "auto_size": auto_size,
    }
    if face_limit:
        payload["face_limit"] = face_limit

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            f"{TRIPO_API_BASE}/task",
            json=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
        )
        resp.raise_for_status()
        data = resp.json()

    if data.get("code") != 0:
        raise RuntimeError(f"Tripo API error: {data}")

    task_id = data["data"]["task_id"]
    logger.info("tripo_task_submitted", task_id=task_id, prompt=prompt[:80])
    return {"task_id": task_id, "type": "text_to_model"}


async def generate_from_image(
    image_url: str = "",
    image_file_token: str = "",
    model_version: str = "v2.5-20250123",
    texture: bool = True,
    pbr: bool = True,
    auto_size: bool = True,
) -> dict[str, Any]:
    """Submit an image-to-model generation task to Tripo AI.

    Args:
        image_url: Public URL of the image.
        image_file_token: File token from Tripo upload API.
        model_version: Tripo model version.
        texture: Enable texture.
        pbr: Enable PBR.
        auto_size: Auto-scale.

    Returns:
        Task info dict with task_id.
    """
    api_key = _get_api_key()

    file_entry: dict[str, str] = {}
    if image_url:
        file_entry = {"type": "jpg", "url": image_url}
    elif image_file_token:
        file_entry = {"type": "jpg", "file_token": image_file_token}
    else:
        raise ValueError("Either image_url or image_file_token is required")

    payload: dict[str, Any] = {
        "type": "image_to_model",
        "file": file_entry,
        "model_version": model_version,
        "texture": texture,
        "pbr": pbr,
        "auto_size": auto_size,
    }

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            f"{TRIPO_API_BASE}/task",
            json=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
        )
        resp.raise_for_status()
        data = resp.json()

    if data.get("code") != 0:
        raise RuntimeError(f"Tripo API error: {data}")

    task_id = data["data"]["task_id"]
    logger.info("tripo_image_task_submitted", task_id=task_id)
    return {"task_id": task_id, "type": "image_to_model"}


async def check_task_status(task_id: str) -> dict[str, Any]:
    """Check the status of a Tripo AI task.

    Returns:
        Task status dict with status, progress, and output data.
    """
    api_key = _get_api_key()

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            f"{TRIPO_API_BASE}/task/{task_id}",
            headers={"Authorization": f"Bearer {api_key}"},
        )
        resp.raise_for_status()
        data = resp.json()

    if data.get("code") != 0:
        raise RuntimeError(f"Tripo API error: {data}")

    return data.get("data", {})


async def wait_for_completion(
    task_id: str,
    poll_interval: float = TRIPO_POLL_INTERVAL,
    max_wait: float = TRIPO_MAX_WAIT,
) -> dict[str, Any]:
    """Poll a Tripo AI task until it completes or fails.

    Args:
        task_id: The task ID to poll.
        poll_interval: Seconds between polls.
        max_wait: Maximum seconds to wait.

    Returns:
        Final task data with model output URLs.

    Raises:
        TimeoutError: If max_wait is exceeded.
        RuntimeError: If the task fails.
    """
    elapsed = 0.0
    while elapsed < max_wait:
        task_data = await check_task_status(task_id)
        status = task_data.get("status", "unknown")

        if status == "success":
            logger.info("tripo_task_complete", task_id=task_id, elapsed=elapsed)
            return task_data

        if status in ("failed", "cancelled", "unknown"):
            error = task_data.get("error", "Unknown error")
            raise RuntimeError(f"Tripo task {task_id} failed: {status} — {error}")

        progress = task_data.get("progress", 0)
        logger.debug("tripo_task_polling", task_id=task_id, status=status, progress=progress)

        await asyncio.sleep(poll_interval)
        elapsed += poll_interval

    raise TimeoutError(f"Tripo task {task_id} timed out after {max_wait}s")


async def download_model(
    task_data: dict[str, Any],
    output_dir: str | None = None,
    format: str = "glb",
) -> str:
    """Download the generated 3D model from Tripo AI.

    Args:
        task_data: Completed task data from wait_for_completion().
        output_dir: Directory to save the model. Uses temp dir if None.
        format: Preferred format (glb, fbx).

    Returns:
        Local file path to the downloaded model.
    """
    output = task_data.get("output", {})
    model_url = output.get("model", "")

    if not model_url:
        # Try rendered_model for textured output
        model_url = output.get("rendered_model", "")
    if not model_url:
        raise RuntimeError(f"No model URL in task output: {output}")

    if output_dir is None:
        output_dir = tempfile.mkdtemp(prefix="tripo_")

    ext = "fbx" if "fbx" in model_url.lower() or format == "fbx" else "glb"
    file_path = str(Path(output_dir) / f"tripo_model.{ext}")

    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.get(model_url)
        resp.raise_for_status()
        with open(file_path, "wb") as f:
            f.write(resp.content)

    logger.info("tripo_model_downloaded", path=file_path, size=len(resp.content))
    return file_path


async def generate_and_import(
    prompt: str,
    model_version: str = "v2.5-20250123",
    texture: bool = True,
    pbr: bool = True,
    auto_size: bool = True,
) -> dict[str, Any]:
    """Full pipeline: generate 3D model from text and import into Blender.

    Args:
        prompt: Text description of the model.
        model_version: Tripo model version.
        texture: Enable texture.
        pbr: Enable PBR.
        auto_size: Auto-scale to real dimensions.

    Returns:
        Dict with task_id, model_path, and import result.
    """
    # 1. Submit generation task
    task_info = await generate_from_text(
        prompt=prompt,
        model_version=model_version,
        texture=texture,
        pbr=pbr,
        auto_size=auto_size,
    )
    task_id = task_info["task_id"]

    # 2. Wait for completion
    task_data = await wait_for_completion(task_id)

    # 3. Download model
    model_path = await download_model(task_data)

    # 4. Import into Blender via MCP
    from blender_agent.mcp.tool_client import MCPToolClient
    async with MCPToolClient() as mcp:
        import_result = await mcp.import_asset("file", model_path)

    logger.info("tripo_generate_and_import_complete", task_id=task_id, path=model_path)

    return {
        "task_id": task_id,
        "model_path": model_path,
        "import_result": import_result,
        "status": "success",
    }
