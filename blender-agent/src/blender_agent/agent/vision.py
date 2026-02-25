"""Multi-angle vision verification — captures viewport from multiple camera angles.

Instead of a single screenshot, this module rotates the viewport camera to capture
the scene from front, side, top, and perspective views. This gives the Verifier LLM
a much better understanding of the 3D result.
"""

from __future__ import annotations

import math
from typing import Any

from blender_agent.blender.tcp_client import BlenderTCPClient
from blender_agent.logging import get_logger

logger = get_logger(__name__)

# Camera positions for multi-angle capture (location, rotation_euler in radians)
CAMERA_ANGLES: dict[str, dict[str, list[float]]] = {
    "perspective": {
        "location": [7, -7, 5],
        "rotation": [math.radians(63), 0, math.radians(45)],
    },
    "front": {
        "location": [0, -10, 2],
        "rotation": [math.radians(80), 0, 0],
    },
    "side": {
        "location": [10, 0, 2],
        "rotation": [math.radians(80), 0, math.radians(90)],
    },
    "top": {
        "location": [0, 0, 12],
        "rotation": [0, 0, 0],
    },
}

# bpy code template to move camera and take screenshot
_MOVE_CAMERA_CODE = """
import math
cam = bpy.data.objects.get("Camera")
if cam is None:
    bpy.ops.object.camera_add()
    cam = bpy.context.active_object
    cam.name = "Camera"
    bpy.context.scene.camera = cam

cam.location = ({loc_x}, {loc_y}, {loc_z})
cam.rotation_euler = ({rot_x}, {rot_y}, {rot_z})
bpy.context.view_layer.update()
result = "camera_moved"
"""


async def capture_multi_angle(client: BlenderTCPClient) -> dict[str, str]:
    """Capture viewport screenshots from multiple angles.

    Args:
        client: Connected BlenderTCPClient instance.

    Returns:
        Dict mapping angle name to base64 PNG string.
        Example: {"perspective": "iVBOR...", "front": "iVBOR...", ...}
    """
    screenshots: dict[str, str] = {}

    # Save original camera position
    try:
        scene_info = await client.get_scene_info()
        original_cam = None
        for obj in scene_info.get("objects", []):
            if obj.get("type") == "CAMERA":
                original_cam = {
                    "location": obj["location"],
                    "rotation": obj["rotation"],
                }
                break
    except Exception:
        original_cam = None

    for angle_name, angle_config in CAMERA_ANGLES.items():
        try:
            loc = angle_config["location"]
            rot = angle_config["rotation"]

            code = _MOVE_CAMERA_CODE.format(
                loc_x=loc[0], loc_y=loc[1], loc_z=loc[2],
                rot_x=rot[0], rot_y=rot[1], rot_z=rot[2],
            )
            await client.execute_python(code)
            screenshot = await client.take_screenshot()

            if screenshot:
                screenshots[angle_name] = screenshot
                logger.debug("angle_captured", angle=angle_name)

        except Exception as e:
            logger.warning("angle_capture_failed", angle=angle_name, error=str(e))

    # Restore original camera position
    if original_cam:
        try:
            loc = original_cam["location"]
            rot = original_cam["rotation"]
            restore_code = _MOVE_CAMERA_CODE.format(
                loc_x=loc[0], loc_y=loc[1], loc_z=loc[2],
                rot_x=rot[0], rot_y=rot[1], rot_z=rot[2],
            )
            await client.execute_python(restore_code)
        except Exception:
            pass

    logger.info("multi_angle_capture_complete", angles=len(screenshots))
    return screenshots


def build_multi_angle_prompt(
    screenshots: dict[str, str],
    step_description: str,
    step_index: int,
    total_steps: int,
) -> list[dict[str, Any]]:
    """Build a vision prompt with multiple angle screenshots.

    Args:
        screenshots: Dict of angle_name → base64 PNG.
        step_description: What the step was supposed to do.
        step_index: Current step number (0-indexed).
        total_steps: Total number of steps.

    Returns:
        List of content items for the LLM message (text + images).
    """
    content: list[dict[str, Any]] = [
        {
            "type": "text",
            "text": (
                f"Step {step_index + 1}/{total_steps}: \"{step_description}\"\n\n"
                f"Below are {len(screenshots)} viewport screenshots from different angles. "
                f"Analyze ALL of them to verify the step was executed correctly.\n"
                f"Angles provided: {', '.join(screenshots.keys())}"
            ),
        }
    ]

    for angle_name, image_b64 in screenshots.items():
        content.append({
            "type": "text",
            "text": f"\n--- {angle_name.upper()} VIEW ---",
        })
        content.append({
            "type": "image_url",
            "image_url": {"url": f"data:image/png;base64,{image_b64}"},
        })

    content.append({
        "type": "text",
        "text": (
            "\nReturn a JSON object with: passed (bool), confidence (0-1), "
            "observations (string), issues (array), suggestion (string or null)"
        ),
    })

    return content
