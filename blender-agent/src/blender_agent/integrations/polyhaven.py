"""PolyHaven API client — free CC0 HDRIs, textures, and 3D models.

PolyHaven (polyhaven.com) provides thousands of free CC0-licensed assets:
- HDRIs for environment lighting
- PBR textures for materials
- 3D models (furniture, nature, etc.)

All assets are free for commercial use with no attribution required.
API docs: https://github.com/Poly-Haven/Public-API
"""

from __future__ import annotations

import json
import urllib.request
import urllib.error
from typing import Any

from blender_agent.logging import get_logger

logger = get_logger(__name__)

BASE_URL = "https://api.polyhaven.com"


def _api_get(endpoint: str) -> Any:
    """Make a GET request to the PolyHaven API."""
    url = f"{BASE_URL}{endpoint}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "BlenderAgent/0.1"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
        logger.warning("polyhaven_api_error", endpoint=endpoint, error=str(e))
        return None


def search_assets(
    asset_type: str = "all",
    categories: str = "",
    search: str = "",
) -> list[dict[str, Any]]:
    """Search PolyHaven assets.

    Args:
        asset_type: 'hdris', 'textures', 'models', or 'all'.
        categories: Comma-separated category filter (e.g., 'outdoor', 'furniture').
        search: Search query string.

    Returns:
        List of asset dicts with 'id', 'name', 'type', 'categories' keys.
    """
    endpoint = "/assets"
    params = []
    if asset_type != "all":
        params.append(f"t={asset_type}")
    if categories:
        params.append(f"c={categories}")
    if search:
        params.append(f"s={search}")

    if params:
        endpoint += "?" + "&".join(params)

    data = _api_get(endpoint)
    if not data or not isinstance(data, dict):
        return []

    assets = []
    for asset_id, info in data.items():
        assets.append({
            "id": asset_id,
            "name": info.get("name", asset_id),
            "type": str(info.get("type", "unknown")),
            "categories": info.get("categories", []),
        })

    logger.info("polyhaven_search", query=search, type=asset_type, results=len(assets))
    return assets[:50]  # Limit results


def get_asset_info(asset_id: str) -> dict[str, Any] | None:
    """Get detailed info about a specific asset.

    Args:
        asset_id: The asset identifier (e.g., 'autumn_forest', 'wooden_table').

    Returns:
        Asset details including available resolutions and formats.
    """
    data = _api_get(f"/info/{asset_id}")
    if not data:
        return None

    return {
        "id": asset_id,
        "name": data.get("name", asset_id),
        "type": str(data.get("type", "unknown")),
        "categories": data.get("categories", []),
        "tags": data.get("tags", []),
        "authors": data.get("authors", {}),
    }


def get_download_url(
    asset_id: str,
    asset_type: str = "models",
    resolution: str = "1k",
    file_format: str = "gltf",
) -> str | None:
    """Get the download URL for a specific asset file.

    Args:
        asset_id: Asset identifier.
        asset_type: 'hdris', 'textures', or 'models'.
        resolution: Resolution ('1k', '2k', '4k').
        file_format: File format ('gltf', 'fbx', 'blend', 'hdr', 'exr').

    Returns:
        Direct download URL or None.
    """
    data = _api_get(f"/files/{asset_id}")
    if not data:
        return None

    # Navigate the nested file structure
    try:
        if asset_type == "hdris":
            return data.get(file_format, {}).get(resolution, {}).get("url")
        elif asset_type == "textures":
            # Textures have multiple maps (diffuse, normal, roughness, etc.)
            return data.get("Diffuse", {}).get(resolution, {}).get(file_format, {}).get("url")
        elif asset_type == "models":
            return data.get(file_format, {}).get(resolution, {}).get("url")
    except (AttributeError, TypeError):
        pass

    logger.warning(
        "polyhaven_url_not_found",
        asset_id=asset_id,
        resolution=resolution,
        format=file_format,
    )
    return None


def generate_hdri_code(asset_id: str, resolution: str = "1k") -> str:
    """Generate bpy code to download and apply a PolyHaven HDRI.

    Args:
        asset_id: HDRI asset ID (e.g., 'autumn_forest').
        resolution: Resolution ('1k', '2k', '4k').

    Returns:
        Executable bpy Python code string.
    """
    url = get_download_url(asset_id, "hdris", resolution, "hdr")
    if not url:
        return f"# Error: Could not find HDRI '{asset_id}' at {resolution}"

    return f"""
import bpy
import os
import urllib.request
import tempfile

# Download HDRI
hdri_url = "{url}"
tmp_path = os.path.join(tempfile.gettempdir(), "{asset_id}_{resolution}.hdr")
if not os.path.exists(tmp_path):
    urllib.request.urlretrieve(hdri_url, tmp_path)

# Set up world nodes
world = bpy.context.scene.world
if world is None:
    world = bpy.data.worlds.new("World")
    bpy.context.scene.world = world

world.use_nodes = True
nodes = world.node_tree.nodes
links = world.node_tree.links
nodes.clear()

# Environment texture
env_tex = nodes.new('ShaderNodeTexEnvironment')
env_tex.image = bpy.data.images.load(tmp_path)

bg = nodes.new('ShaderNodeBackground')
bg.inputs['Strength'].default_value = 1.0

output = nodes.new('ShaderNodeOutputWorld')

links.new(env_tex.outputs['Color'], bg.inputs['Color'])
links.new(bg.outputs['Background'], output.inputs['Surface'])

result = "HDRI '{asset_id}' applied"
"""
