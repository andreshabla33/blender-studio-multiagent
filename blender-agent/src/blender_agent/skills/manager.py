"""Skill Manager — create, save, load, share, and execute reusable 3D modeling recipes.

Skills are JSON files that describe a sequence of Blender operations.
They can be shared between users, stored in the RAG library, and executed
via the MCP server.

Skill format:
{
    "name": "Low-Poly Tree",
    "description": "Creates a stylized low-poly tree with trunk and canopy",
    "author": "BlenderAgent Community",
    "version": "1.0.0",
    "tags": ["low-poly", "nature", "tree"],
    "parameters": {
        "height": {"type": "float", "default": 3.0, "description": "Tree height"},
        "trunk_radius": {"type": "float", "default": 0.15, "description": "Trunk radius"}
    },
    "steps": [
        {"type": "code", "code": "bpy.ops.mesh.primitive_cylinder_add(...)"},
        {"type": "code", "code": "bpy.ops.mesh.primitive_cone_add(...)"}
    ]
}
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from blender_agent.blender.tcp_client import BlenderTCPClient
from blender_agent.logging import get_logger

logger = get_logger(__name__)

SKILLS_DIR = Path(__file__).parent / "library"


class Skill:
    """A reusable 3D modeling recipe."""

    def __init__(self, data: dict[str, Any]) -> None:
        self.name: str = data["name"]
        self.description: str = data.get("description", "")
        self.author: str = data.get("author", "Unknown")
        self.version: str = data.get("version", "1.0.0")
        self.tags: list[str] = data.get("tags", [])
        self.parameters: dict[str, Any] = data.get("parameters", {})
        self.steps: list[dict[str, Any]] = data.get("steps", [])
        self._raw = data

    def to_dict(self) -> dict[str, Any]:
        return self._raw

    def to_json(self) -> str:
        return json.dumps(self._raw, indent=2)

    def resolve_parameters(self, user_params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Merge user-provided parameters with defaults."""
        resolved = {}
        for key, spec in self.parameters.items():
            if user_params and key in user_params:
                resolved[key] = user_params[key]
            else:
                resolved[key] = spec.get("default")
        return resolved


class SkillManager:
    """Manages the skill library — CRUD operations and execution.

    Skills are stored as JSON files in the library/ directory.
    """

    def __init__(self, skills_dir: Path | str | None = None) -> None:
        self._dir = Path(skills_dir) if skills_dir else SKILLS_DIR
        self._dir.mkdir(parents=True, exist_ok=True)

    def list_skills(self) -> list[dict[str, str]]:
        """List all available skills with name, description, and tags."""
        skills = []
        for filepath in self._dir.glob("*.json"):
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                skills.append({
                    "id": filepath.stem,
                    "name": data.get("name", filepath.stem),
                    "description": data.get("description", ""),
                    "tags": ", ".join(data.get("tags", [])),
                    "author": data.get("author", "Unknown"),
                })
            except (json.JSONDecodeError, KeyError):
                continue
        return skills

    def get_skill(self, skill_id: str) -> Skill | None:
        """Load a skill by ID (filename without .json)."""
        filepath = self._dir / f"{skill_id}.json"
        if not filepath.exists():
            return None
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                return Skill(json.load(f))
        except (json.JSONDecodeError, KeyError) as e:
            logger.warning("skill_load_failed", skill_id=skill_id, error=str(e))
            return None

    def save_skill(self, skill: Skill) -> str:
        """Save a skill to the library.

        Returns:
            The skill ID (filename stem).
        """
        skill_id = skill.name.lower().replace(" ", "_").replace("-", "_")
        filepath = self._dir / f"{skill_id}.json"

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(skill.to_dict(), f, indent=2)

        logger.info("skill_saved", skill_id=skill_id, name=skill.name)
        return skill_id

    def create_skill(
        self,
        name: str,
        description: str,
        steps: list[dict[str, Any]],
        tags: list[str] | None = None,
        parameters: dict[str, Any] | None = None,
        author: str = "BlenderAgent User",
    ) -> str:
        """Create and save a new skill.

        Args:
            name: Skill name.
            description: What the skill does.
            steps: List of step dicts with 'type' and 'code' keys.
            tags: Optional tags for search.
            parameters: Optional configurable parameters.
            author: Author name.

        Returns:
            The skill ID.
        """
        data = {
            "name": name,
            "description": description,
            "author": author,
            "version": "1.0.0",
            "tags": tags or [],
            "parameters": parameters or {},
            "steps": steps,
        }
        skill = Skill(data)
        return self.save_skill(skill)

    def delete_skill(self, skill_id: str) -> bool:
        """Delete a skill from the library."""
        filepath = self._dir / f"{skill_id}.json"
        if filepath.exists():
            filepath.unlink()
            logger.info("skill_deleted", skill_id=skill_id)
            return True
        return False

    async def execute_skill(
        self,
        skill_id: str,
        parameters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Execute a skill in Blender.

        Args:
            skill_id: Skill identifier.
            parameters: Optional parameter overrides.

        Returns:
            List of step results.
        """
        skill = self.get_skill(skill_id)
        if not skill:
            return [{"error": f"Skill '{skill_id}' not found"}]

        resolved_params = skill.resolve_parameters(parameters)
        client = BlenderTCPClient()
        results: list[dict[str, Any]] = []

        try:
            await client.connect()

            for i, step in enumerate(skill.steps):
                step_type = step.get("type", "code")
                code = step.get("code", "")

                # Substitute parameters in code
                for key, value in resolved_params.items():
                    code = code.replace(f"{{{{{key}}}}}", str(value))

                if step_type == "code":
                    try:
                        result = await client.execute_python(code)
                        results.append({
                            "step": i + 1,
                            "success": True,
                            "result": result,
                        })
                    except Exception as e:
                        results.append({
                            "step": i + 1,
                            "success": False,
                            "error": str(e),
                        })

            logger.info(
                "skill_executed",
                skill_id=skill_id,
                steps=len(skill.steps),
                successful=sum(1 for r in results if r.get("success")),
            )

        finally:
            await client.disconnect()

        return results

    def search_skills(self, query: str) -> list[dict[str, str]]:
        """Search skills by name, description, or tags."""
        query_lower = query.lower()
        results = []
        for skill_info in self.list_skills():
            searchable = f"{skill_info['name']} {skill_info['description']} {skill_info['tags']}".lower()
            if query_lower in searchable:
                results.append(skill_info)
        return results
