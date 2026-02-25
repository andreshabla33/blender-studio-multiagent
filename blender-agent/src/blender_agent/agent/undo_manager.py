"""Undo/Rollback manager — saves and restores Blender scene state between steps.

Uses Blender's built-in undo system (bpy.ops.ed.undo) combined with
.blend file snapshots for reliable rollback when a step fails.
"""

from __future__ import annotations

import os
import tempfile
from typing import Any

from blender_agent.blender.tcp_client import BlenderTCPClient
from blender_agent.logging import get_logger

logger = get_logger(__name__)

# bpy code to save a snapshot
_SAVE_SNAPSHOT_CODE = """
import bpy
filepath = r"{filepath}"
bpy.ops.wm.save_as_mainfile(filepath=filepath, copy=True)
result = "snapshot_saved"
"""

# bpy code to restore a snapshot
_RESTORE_SNAPSHOT_CODE = """
import bpy
filepath = r"{filepath}"
bpy.ops.wm.open_mainfile(filepath=filepath)
result = "snapshot_restored"
"""

# bpy code to push an undo step
_PUSH_UNDO_CODE = """
import bpy
bpy.ops.ed.undo_push(message="{message}")
result = "undo_pushed"
"""

# bpy code to perform undo
_UNDO_CODE = """
import bpy
bpy.ops.ed.undo()
result = "undo_done"
"""


class UndoManager:
    """Manages undo/rollback for the agent pipeline.

    Two strategies:
    1. **Lightweight undo** — Uses bpy.ops.ed.undo() for quick single-step rollback
    2. **Snapshot restore** — Saves .blend file snapshots for reliable multi-step rollback

    Usage:
        undo = UndoManager()
        await undo.push_undo(client, "Before step 3")
        # ... execute step 3 ...
        # If step fails:
        await undo.undo_last(client)
    """

    def __init__(self) -> None:
        self._snapshot_dir = os.path.join(tempfile.gettempdir(), "blenderagent_snapshots")
        os.makedirs(self._snapshot_dir, exist_ok=True)
        self._snapshots: list[str] = []
        self._undo_count = 0

    async def push_undo(self, client: BlenderTCPClient, message: str = "BlenderAgent step") -> None:
        """Push an undo point in Blender before executing a step.

        Args:
            client: Connected BlenderTCPClient.
            message: Description for the undo point.
        """
        try:
            code = _PUSH_UNDO_CODE.format(message=message.replace('"', '\\"'))
            await client.execute_python(code)
            self._undo_count += 1
            logger.debug("undo_pushed", message=message, total=self._undo_count)
        except Exception as e:
            logger.warning("undo_push_failed", error=str(e))

    async def undo_last(self, client: BlenderTCPClient) -> bool:
        """Undo the last operation in Blender.

        Returns:
            True if undo succeeded, False otherwise.
        """
        if self._undo_count <= 0:
            logger.warning("nothing_to_undo")
            return False

        try:
            await client.execute_python(_UNDO_CODE)
            self._undo_count -= 1
            logger.info("undo_executed", remaining=self._undo_count)
            return True
        except Exception as e:
            logger.error("undo_failed", error=str(e))
            return False

    async def save_snapshot(self, client: BlenderTCPClient, label: str = "") -> str | None:
        """Save a .blend file snapshot for reliable rollback.

        Args:
            client: Connected BlenderTCPClient.
            label: Optional label for the snapshot.

        Returns:
            Snapshot filepath if saved, None on failure.
        """
        idx = len(self._snapshots)
        filename = f"snapshot_{idx:03d}_{label}.blend" if label else f"snapshot_{idx:03d}.blend"
        filepath = os.path.join(self._snapshot_dir, filename)

        try:
            code = _SAVE_SNAPSHOT_CODE.format(filepath=filepath.replace("\\", "\\\\"))
            await client.execute_python(code)
            self._snapshots.append(filepath)
            logger.info("snapshot_saved", filepath=filepath, index=idx)
            return filepath
        except Exception as e:
            logger.error("snapshot_save_failed", error=str(e))
            return None

    async def restore_snapshot(self, client: BlenderTCPClient, index: int = -1) -> bool:
        """Restore a previously saved .blend snapshot.

        Args:
            client: Connected BlenderTCPClient.
            index: Snapshot index (-1 for latest).

        Returns:
            True if restored, False otherwise.
        """
        if not self._snapshots:
            logger.warning("no_snapshots_available")
            return False

        filepath = self._snapshots[index]
        if not os.path.exists(filepath):
            logger.error("snapshot_file_missing", filepath=filepath)
            return False

        try:
            code = _RESTORE_SNAPSHOT_CODE.format(filepath=filepath.replace("\\", "\\\\"))
            await client.execute_python(code)
            logger.info("snapshot_restored", filepath=filepath)
            return True
        except Exception as e:
            logger.error("snapshot_restore_failed", error=str(e))
            return False

    def cleanup(self) -> None:
        """Remove all snapshot files."""
        for filepath in self._snapshots:
            try:
                if os.path.exists(filepath):
                    os.remove(filepath)
            except OSError:
                pass
        self._snapshots.clear()
        logger.debug("snapshots_cleaned")

    @property
    def snapshot_count(self) -> int:
        return len(self._snapshots)
