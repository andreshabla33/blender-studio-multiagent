"""Batch pipeline mode — execute a sequence of predefined operations without LLM intervention.

Ideal for production workflows: import 50 models, apply materials, export as GLTF, etc.
Each step is a simple command dict, not a natural language prompt.
"""

from __future__ import annotations

from typing import Any

from blender_agent.blender.tcp_client import BlenderTCPClient
from blender_agent.logging import get_logger

logger = get_logger(__name__)


class BatchStep:
    """A single step in a batch pipeline."""

    def __init__(self, command: str, params: dict[str, Any], label: str = "") -> None:
        self.command = command
        self.params = params
        self.label = label or command
        self.result: dict[str, Any] | None = None
        self.error: str | None = None
        self.success: bool = False


class BatchPipeline:
    """Execute a sequence of Blender commands in batch mode.

    No LLM calls — just direct command execution for maximum speed and zero cost.

    Usage:
        pipeline = BatchPipeline()
        pipeline.add_step("create_object", {"type": "cube", "location": [0,0,0]}, "Create base")
        pipeline.add_step("apply_material", {"object_name": "Cube", "material": {...}}, "Red mat")
        pipeline.add_step("execute_python", {"code": "bpy.ops.render.render()"}, "Render")
        results = await pipeline.run()
    """

    def __init__(self) -> None:
        self.steps: list[BatchStep] = []

    def add_step(self, command: str, params: dict[str, Any], label: str = "") -> None:
        """Add a step to the pipeline."""
        self.steps.append(BatchStep(command=command, params=params, label=label))

    @classmethod
    def from_list(cls, steps: list[dict[str, Any]]) -> BatchPipeline:
        """Create a pipeline from a list of step dicts.

        Args:
            steps: List of dicts with 'command', 'params', and optional 'label' keys.

        Returns:
            Configured BatchPipeline.
        """
        pipeline = cls()
        for step_dict in steps:
            pipeline.add_step(
                command=step_dict["command"],
                params=step_dict.get("params", {}),
                label=step_dict.get("label", ""),
            )
        return pipeline

    async def run(self, stop_on_error: bool = False) -> list[dict[str, Any]]:
        """Execute all steps sequentially.

        Args:
            stop_on_error: If True, stop pipeline on first error.

        Returns:
            List of result dicts for each step.
        """
        client = BlenderTCPClient()
        results: list[dict[str, Any]] = []

        try:
            await client.connect()

            for i, step in enumerate(self.steps):
                logger.info(
                    "batch_step_start",
                    step=i + 1,
                    total=len(self.steps),
                    command=step.command,
                    label=step.label,
                )

                try:
                    result = await client.send(step.command, step.params)
                    step.result = result
                    step.success = True

                    results.append({
                        "step": i + 1,
                        "label": step.label,
                        "command": step.command,
                        "success": True,
                        "result": result,
                    })

                    logger.info("batch_step_done", step=i + 1, label=step.label)

                except Exception as e:
                    step.error = str(e)
                    step.success = False

                    results.append({
                        "step": i + 1,
                        "label": step.label,
                        "command": step.command,
                        "success": False,
                        "error": str(e),
                    })

                    logger.warning("batch_step_failed", step=i + 1, label=step.label, error=str(e))

                    if stop_on_error:
                        logger.warning("batch_stopped_on_error", step=i + 1)
                        break

        finally:
            await client.disconnect()

        successful = sum(1 for r in results if r["success"])
        logger.info(
            "batch_complete",
            total=len(self.steps),
            successful=successful,
            failed=len(results) - successful,
        )

        return results

    def get_summary(self, results: list[dict[str, Any]]) -> str:
        """Generate a human-readable summary of batch results."""
        lines = ["## Batch Pipeline Results", ""]
        for r in results:
            status = "✅" if r["success"] else "❌"
            lines.append(f"{status} Step {r['step']}: {r['label']}")
            if not r["success"]:
                lines.append(f"   Error: {r.get('error', 'Unknown')}")
        successful = sum(1 for r in results if r["success"])
        lines.append(f"\n**Result:** {successful}/{len(results)} steps successful")
        return "\n".join(lines)
