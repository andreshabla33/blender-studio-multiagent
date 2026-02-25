"""Tier management — defines Free, Pro, and Enterprise plans with usage limits.

This module handles:
- Tier definitions (features, limits, pricing)
- Usage tracking per session
- Limit enforcement (operations/day, models available, etc.)

In the open-source version, all features are unlocked by default.
Tier enforcement is optional and designed for hosted/SaaS deployments.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class TierName(str, Enum):
    FREE = "free"
    PRO = "pro"
    ENTERPRISE = "enterprise"


@dataclass
class TierLimits:
    """Usage limits for a tier."""

    operations_per_day: int
    max_steps_per_task: int
    autonomous_mode: bool
    batch_mode: bool
    watch_mode: bool
    vision_verification: bool
    multi_angle_vision: bool
    rag_enabled: bool
    skills_create: bool
    skills_execute: bool
    polyhaven_integration: bool
    templates: bool
    models_allowed: list[str]
    max_concurrent_tasks: int
    priority_support: bool


@dataclass
class Tier:
    """A pricing tier with features and limits."""

    name: TierName
    display_name: str
    price_monthly_usd: float
    description: str
    limits: TierLimits


# ── Tier Definitions ──

TIERS: dict[TierName, Tier] = {
    TierName.FREE: Tier(
        name=TierName.FREE,
        display_name="Free",
        price_monthly_usd=0.0,
        description="Basic reactive mode with limited operations",
        limits=TierLimits(
            operations_per_day=50,
            max_steps_per_task=10,
            autonomous_mode=False,
            batch_mode=False,
            watch_mode=False,
            vision_verification=False,
            multi_angle_vision=False,
            rag_enabled=True,
            skills_create=False,
            skills_execute=True,
            polyhaven_integration=True,
            templates=True,
            models_allowed=["*"],  # Any single model
            max_concurrent_tasks=1,
            priority_support=False,
        ),
    ),
    TierName.PRO: Tier(
        name=TierName.PRO,
        display_name="Pro",
        price_monthly_usd=19.0,
        description="Full autonomous mode with multi-agent and vision verification",
        limits=TierLimits(
            operations_per_day=999999,  # Unlimited
            max_steps_per_task=30,
            autonomous_mode=True,
            batch_mode=True,
            watch_mode=True,
            vision_verification=True,
            multi_angle_vision=True,
            rag_enabled=True,
            skills_create=True,
            skills_execute=True,
            polyhaven_integration=True,
            templates=True,
            models_allowed=["*"],  # All models
            max_concurrent_tasks=3,
            priority_support=False,
        ),
    ),
    TierName.ENTERPRISE: Tier(
        name=TierName.ENTERPRISE,
        display_name="Enterprise",
        price_monthly_usd=99.0,
        description="Unlimited everything with batch pipelines, API access, and priority support",
        limits=TierLimits(
            operations_per_day=999999,
            max_steps_per_task=100,
            autonomous_mode=True,
            batch_mode=True,
            watch_mode=True,
            vision_verification=True,
            multi_angle_vision=True,
            rag_enabled=True,
            skills_create=True,
            skills_execute=True,
            polyhaven_integration=True,
            templates=True,
            models_allowed=["*"],
            max_concurrent_tasks=10,
            priority_support=True,
        ),
    ),
}


@dataclass
class UsageTracker:
    """Tracks daily usage for tier limit enforcement."""

    operations_today: int = 0
    tasks_running: int = 0
    _tier: TierName = TierName.PRO  # Default to Pro (open source = all features)

    @property
    def tier(self) -> Tier:
        return TIERS[self._tier]

    @property
    def limits(self) -> TierLimits:
        return self.tier.limits

    def set_tier(self, tier_name: TierName) -> None:
        self._tier = tier_name

    def can_execute(self) -> tuple[bool, str]:
        """Check if the current operation is allowed under the tier limits."""
        if self.operations_today >= self.limits.operations_per_day:
            return False, f"Daily limit reached ({self.limits.operations_per_day} ops/day). Upgrade to Pro for unlimited."

        if self.tasks_running >= self.limits.max_concurrent_tasks:
            return False, f"Max concurrent tasks reached ({self.limits.max_concurrent_tasks}). Wait for current task to finish."

        return True, "OK"

    def can_use_feature(self, feature: str) -> tuple[bool, str]:
        """Check if a specific feature is available in the current tier."""
        feature_map = {
            "autonomous": self.limits.autonomous_mode,
            "batch": self.limits.batch_mode,
            "watch": self.limits.watch_mode,
            "vision": self.limits.vision_verification,
            "multi_angle": self.limits.multi_angle_vision,
            "skills_create": self.limits.skills_create,
        }
        allowed = feature_map.get(feature, True)
        if not allowed:
            return False, f"Feature '{feature}' requires Pro tier (${TIERS[TierName.PRO].price_monthly_usd}/mo)"
        return True, "OK"

    def record_operation(self) -> None:
        self.operations_today += 1

    def reset_daily(self) -> None:
        self.operations_today = 0


class TierManager:
    """Manages tier selection and usage tracking.

    In the open-source self-hosted version, defaults to Pro (all features).
    In the hosted SaaS version, enforces tier limits based on subscription.
    """

    def __init__(self, tier: TierName = TierName.PRO) -> None:
        self._usage = UsageTracker(_tier=tier)

    def get_current_tier(self) -> dict[str, Any]:
        """Get current tier info."""
        tier = self._usage.tier
        return {
            "name": tier.name.value,
            "display_name": tier.display_name,
            "price": f"${tier.price_monthly_usd}/mo",
            "description": tier.description,
            "operations_today": self._usage.operations_today,
            "operations_limit": self._usage.limits.operations_per_day,
        }

    def get_all_tiers(self) -> list[dict[str, Any]]:
        """Get info about all available tiers for comparison."""
        result = []
        for tier in TIERS.values():
            result.append({
                "name": tier.name.value,
                "display_name": tier.display_name,
                "price": f"${tier.price_monthly_usd}/mo",
                "description": tier.description,
                "autonomous": tier.limits.autonomous_mode,
                "batch": tier.limits.batch_mode,
                "watch": tier.limits.watch_mode,
                "vision": tier.limits.vision_verification,
                "skills_create": tier.limits.skills_create,
                "max_steps": tier.limits.max_steps_per_task,
                "ops_per_day": tier.limits.operations_per_day,
            })
        return result

    def check_and_record(self, feature: str | None = None) -> tuple[bool, str]:
        """Check limits and record an operation if allowed."""
        allowed, msg = self._usage.can_execute()
        if not allowed:
            return False, msg

        if feature:
            allowed, msg = self._usage.can_use_feature(feature)
            if not allowed:
                return False, msg

        self._usage.record_operation()
        return True, "OK"
