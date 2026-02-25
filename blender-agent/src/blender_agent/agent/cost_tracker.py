"""Cost tracker — monitors token usage and estimated USD cost per session.

Tracks usage across all LLM calls (planner, coder, verifier) and provides
real-time cost estimates based on published pricing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from blender_agent.logging import get_logger

logger = get_logger(__name__)

# Pricing per 1M tokens (input/output) as of Feb 2026
MODEL_PRICING: dict[str, dict[str, float]] = {
    # Anthropic
    "claude-sonnet-4-20250514": {"input": 3.0, "output": 15.0},
    "claude-3-5-haiku-20241022": {"input": 0.80, "output": 4.0},
    # OpenAI
    "gpt-4o": {"input": 2.50, "output": 10.0},
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    # Google
    "gemini/gemini-2.0-flash": {"input": 0.10, "output": 0.40},
    "gemini/gemini-2.0-pro": {"input": 1.25, "output": 5.0},
    # Ollama (free)
    "ollama/llama3.3": {"input": 0.0, "output": 0.0},
    "ollama/qwen2.5-coder:32b": {"input": 0.0, "output": 0.0},
    "ollama/llava:34b": {"input": 0.0, "output": 0.0},
}


@dataclass
class LLMCall:
    """Record of a single LLM API call."""

    role: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    timestamp: str


@dataclass
class CostTracker:
    """Tracks token usage and cost across a session.

    Usage:
        tracker = CostTracker()
        tracker.record_call("planner", "claude-sonnet-4-20250514", 500, 200)
        tracker.record_call("coder", "gpt-4o", 800, 400)
        print(tracker.get_summary())
    """

    calls: list[LLMCall] = field(default_factory=list)
    session_start: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def _estimate_cost(self, model: str, input_tokens: int, output_tokens: int) -> float:
        """Estimate USD cost for a single call."""
        pricing = MODEL_PRICING.get(model)
        if not pricing:
            # Try partial match (e.g., "claude-sonnet-4-20250514" matches "claude-sonnet-4-20250514")
            for key, val in MODEL_PRICING.items():
                if key in model or model in key:
                    pricing = val
                    break

        if not pricing:
            return 0.0

        input_cost = (input_tokens / 1_000_000) * pricing["input"]
        output_cost = (output_tokens / 1_000_000) * pricing["output"]
        return round(input_cost + output_cost, 6)

    def record_call(
        self, role: str, model: str, input_tokens: int, output_tokens: int
    ) -> float:
        """Record an LLM call and return its estimated cost.

        Args:
            role: Agent role ('planner', 'coder', 'verifier').
            model: Model identifier.
            input_tokens: Number of input tokens.
            output_tokens: Number of output tokens.

        Returns:
            Estimated cost in USD for this call.
        """
        cost = self._estimate_cost(model, input_tokens, output_tokens)

        call = LLMCall(
            role=role,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        self.calls.append(call)

        logger.debug(
            "cost_recorded",
            role=role,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost,
        )

        return cost

    @property
    def total_input_tokens(self) -> int:
        return sum(c.input_tokens for c in self.calls)

    @property
    def total_output_tokens(self) -> int:
        return sum(c.output_tokens for c in self.calls)

    @property
    def total_tokens(self) -> int:
        return self.total_input_tokens + self.total_output_tokens

    @property
    def total_cost_usd(self) -> float:
        return round(sum(c.cost_usd for c in self.calls), 6)

    @property
    def calls_count(self) -> int:
        return len(self.calls)

    def get_cost_by_role(self) -> dict[str, float]:
        """Get total cost breakdown by agent role."""
        costs: dict[str, float] = {}
        for call in self.calls:
            costs[call.role] = costs.get(call.role, 0.0) + call.cost_usd
        return {k: round(v, 6) for k, v in costs.items()}

    def get_summary(self) -> dict[str, Any]:
        """Get a complete cost summary for the session."""
        return {
            "session_start": self.session_start,
            "total_calls": self.calls_count,
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_tokens": self.total_tokens,
            "total_cost_usd": self.total_cost_usd,
            "cost_by_role": self.get_cost_by_role(),
            "models_used": list({c.model for c in self.calls}),
        }

    def format_report(self) -> str:
        """Format a human-readable cost report."""
        summary = self.get_summary()
        lines = [
            "## Session Cost Report",
            f"**Total Cost:** ${summary['total_cost_usd']:.4f}",
            f"**Total Tokens:** {summary['total_tokens']:,}",
            f"**API Calls:** {summary['total_calls']}",
            "",
            "### Cost by Role",
        ]
        for role, cost in summary["cost_by_role"].items():
            lines.append(f"- **{role}:** ${cost:.4f}")

        lines.append("")
        lines.append(f"**Models:** {', '.join(summary['models_used'])}")
        return "\n".join(lines)
