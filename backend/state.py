"""Estado global compartido entre módulos del backend."""

from __future__ import annotations

import os
from typing import Any

# ── API Keys (BYOK) ──────────────────────────────────────────
api_keys: dict[str, str] = {}
preferred_model: str = os.environ.get("DEFAULT_MODEL", "gemini/gemini-3-pro-preview")
fallback_model: str = os.environ.get("FALLBACK_MODEL", "claude-sonnet-4-20250514")

# ── Screenshot cache ──────────────────────────────────────────
last_screenshot: dict[str, Any] = {"data": "", "ts": 0.0}

# ── Pipeline cancellation ─────────────────────────────────────
pipeline_cancel_requested: bool = False

# ── Plan approval gate ────────────────────────────────────────
# asyncio.Event set when user approves the plan; pipeline waits on this
plan_approval_event: Any = None  # Will be created as asyncio.Event per pipeline run
plan_approved_by_user: bool = False
plan_edited_by_user: str | None = None  # If user edits the plan, store new text here

# ── Pipeline retry — stores failed steps from last execution ──
last_failed_steps: list[dict[str, Any]] = []
# Each entry: {"step_number": int, "description": str, "error": str, "last_code": str}

# ── Cost tracking ─────────────────────────────────────────────
session_cost: dict[str, Any] = {
    "total_tokens": 0,
    "total_cost_usd": 0.0,
    "calls": [],
}
