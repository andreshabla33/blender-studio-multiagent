"""Dynamic rules loader — reads .md files from /rules/ at runtime.

FASE 6: Antigravity-style externalized rules.
Edit .md files without touching code to change agent behavior.
"""

from __future__ import annotations

from pathlib import Path

_RULES_DIR = Path(__file__).parent


def load_rule(name: str) -> str:
    """Load a rule file by name (without .md extension).

    Args:
        name: Rule file name (e.g., 'universal', 'planner', 'coder', 'verifier')

    Returns:
        Content of the rule file, or empty string if not found.
    """
    path = _RULES_DIR / f"{name}.md"
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""


def load_all_rules() -> dict[str, str]:
    """Load all .md rule files from the rules directory.

    Returns:
        Dict mapping rule name to content.
    """
    rules = {}
    for md_file in _RULES_DIR.glob("*.md"):
        rules[md_file.stem] = md_file.read_text(encoding="utf-8")
    return rules
