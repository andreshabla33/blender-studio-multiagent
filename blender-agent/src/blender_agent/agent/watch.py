"""Watch mode — monitors Blender scene changes and provides real-time suggestions.

Polls the scene state at intervals, detects changes, and uses the LLM to
suggest improvements, detect errors, or optimize the scene.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any, Callable

from blender_agent.blender.tcp_client import BlenderTCPClient
from blender_agent.config.settings import get_settings
from blender_agent.llm.provider import LLMProvider
from blender_agent.logging import get_logger

logger = get_logger(__name__)

WATCH_SYSTEM_PROMPT = """\
You are a 3D modeling assistant watching a Blender scene in real-time.
You receive the previous and current scene state and must identify what changed.

Based on the changes, provide ONE brief, actionable suggestion to improve the scene.
Focus on: topology issues, material improvements, lighting suggestions, performance tips.

If nothing significant changed or the scene looks good, respond with:
{"suggestion": null, "category": "none"}

Otherwise respond with:
{"suggestion": "Your brief suggestion here", "category": "topology|material|lighting|performance|error"}

Only return the JSON object, nothing else.
"""


def _diff_scene(prev: dict[str, Any], curr: dict[str, Any]) -> dict[str, Any]:
    """Compute a simple diff between two scene states."""
    prev_objects = {o["name"]: o for o in prev.get("objects", [])}
    curr_objects = {o["name"]: o for o in curr.get("objects", [])}

    added = [name for name in curr_objects if name not in prev_objects]
    removed = [name for name in prev_objects if name not in curr_objects]

    modified = []
    for name in curr_objects:
        if name in prev_objects:
            if curr_objects[name] != prev_objects[name]:
                modified.append(name)

    return {
        "added": added,
        "removed": removed,
        "modified": modified,
        "prev_count": len(prev_objects),
        "curr_count": len(curr_objects),
        "has_changes": bool(added or removed or modified),
    }


class SceneWatcher:
    """Watches Blender scene for changes and provides AI suggestions.

    Usage:
        watcher = SceneWatcher(on_suggestion=print)
        await watcher.start(interval=2.0)
        # ... runs until stopped ...
        await watcher.stop()
    """

    def __init__(
        self,
        on_suggestion: Callable[[dict[str, Any]], None] | None = None,
        poll_interval: float = 3.0,
    ) -> None:
        self._on_suggestion = on_suggestion
        self._poll_interval = poll_interval
        self._running = False
        self._prev_state: dict[str, Any] = {}
        self._task: asyncio.Task | None = None

    async def start(self) -> None:
        """Start watching the scene in the background."""
        if self._running:
            logger.warning("watcher_already_running")
            return

        self._running = True
        self._task = asyncio.create_task(self._watch_loop())
        logger.info("watcher_started", interval=self._poll_interval)

    async def stop(self) -> None:
        """Stop the watcher."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        logger.info("watcher_stopped")

    async def _watch_loop(self) -> None:
        """Main polling loop — checks scene state and generates suggestions."""
        client = BlenderTCPClient()
        llm = LLMProvider()

        while self._running:
            try:
                await client.connect()
                curr_state = await client.get_scene_info()
                await client.disconnect()

                if self._prev_state:
                    diff = _diff_scene(self._prev_state, curr_state)

                    if diff["has_changes"]:
                        logger.debug(
                            "scene_changed",
                            added=len(diff["added"]),
                            removed=len(diff["removed"]),
                            modified=len(diff["modified"]),
                        )

                        suggestion = await self._get_suggestion(llm, diff, curr_state)
                        if suggestion and suggestion.get("suggestion"):
                            logger.info(
                                "watch_suggestion",
                                category=suggestion.get("category"),
                                suggestion=suggestion["suggestion"][:80],
                            )
                            if self._on_suggestion:
                                self._on_suggestion(suggestion)

                self._prev_state = curr_state

            except ConnectionRefusedError:
                logger.debug("watcher_blender_not_connected")
            except Exception as e:
                logger.warning("watcher_error", error=str(e))

            await asyncio.sleep(self._poll_interval)

    async def _get_suggestion(
        self, llm: LLMProvider, diff: dict[str, Any], scene: dict[str, Any]
    ) -> dict[str, Any] | None:
        """Ask the LLM for a suggestion based on scene changes."""
        try:
            scene_summary = f"Objects: {scene.get('object_count', 0)}, Engine: {scene.get('render_engine', 'unknown')}"
            diff_summary = (
                f"Added: {diff['added']}, Removed: {diff['removed']}, Modified: {diff['modified']}"
            )

            response = await llm.completion(
                role="verifier",  # Use the cheapest model
                messages=[
                    {"role": "system", "content": WATCH_SYSTEM_PROMPT},
                    {"role": "user", "content": f"Scene: {scene_summary}\nChanges: {diff_summary}"},
                ],
                temperature=0.2,
                max_tokens=200,
            )

            cleaned = response.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1].rsplit("```", 1)[0]

            return json.loads(cleaned)

        except Exception as e:
            logger.debug("suggestion_parse_failed", error=str(e))
            return None

    @property
    def is_running(self) -> bool:
        return self._running
