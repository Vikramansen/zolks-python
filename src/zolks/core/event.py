"""Event model and pricing logic."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4
import warnings


@dataclass(frozen=True)
class Event:
    """Single captured inference event."""

    # identity
    id: str
    timestamp: datetime

    # what was called
    provider: str
    model: str

    # token accounting
    input_tokens: int
    output_tokens: int
    cache_creation_tokens: int = 0
    cache_read_tokens: int = 0

    # computed cost
    cost_usd: float = 0.0

    # timing
    latency_ms: int = 0
    ttft_ms: Optional[int] = None

    # attribution
    agent: Optional[str] = None
    user_id: Optional[str] = None
    feature: Optional[str] = None
    session_id: Optional[str] = None
    tags: dict[str, str] = field(default_factory=dict)

    # call metadata
    stream: bool = False
    success: bool = True
    error_type: Optional[str] = None

    # runtime
    sdk_version: str = ""
    env: Optional[str] = None


def new_event(**kwargs: object) -> Event:
    """Construct an Event with generated ID/timestamp defaults."""
    payload = {
        "id": str(uuid4()),
        "timestamp": datetime.now(timezone.utc),
        **kwargs,
    }
    return Event(**payload)  # type: ignore[arg-type]


# prices in USD per million tokens (input, output, cache_create, cache_read)
# source: https://docs.claude.com/en/docs/about-claude/models/overview
# updated: 2026-04-21
ANTHROPIC_PRICING: dict[str, tuple[float, float, float, float]] = {
    "claude-opus-4-7": (15.00, 75.00, 18.75, 1.50),
    "claude-opus-4-6": (15.00, 75.00, 18.75, 1.50),
    "claude-opus-4": (15.00, 75.00, 18.75, 1.50),
    "claude-sonnet-4-6": (3.00, 15.00, 3.75, 0.30),
    "claude-sonnet-4": (3.00, 15.00, 3.75, 0.30),
    "claude-haiku-4-5": (1.00, 5.00, 1.25, 0.10),
}

_warned_unknown_models: set[str] = set()


def _warn_unknown_model(model: str) -> None:
    if model in _warned_unknown_models:
        return
    _warned_unknown_models.add(model)
    warnings.warn(
        f"Unknown Anthropic model '{model}'. Cost set to 0.0.",
        category=RuntimeWarning,
        stacklevel=2,
    )


def _resolve_pricing(model: str) -> Optional[tuple[float, float, float, float]]:
    pricing = ANTHROPIC_PRICING.get(model)
    if pricing is not None:
        return pricing

    for key, value in ANTHROPIC_PRICING.items():
        if model.startswith(key):
            return value
    return None


def compute_cost(
    model: str,
    input_tokens: int,
    output_tokens: int,
    cache_creation_tokens: int = 0,
    cache_read_tokens: int = 0,
) -> float:
    """Compute Anthropic call cost in USD."""
    pricing = _resolve_pricing(model)
    if pricing is None:
        _warn_unknown_model(model)
        return 0.0

    i_rate, o_rate, cc_rate, cr_rate = pricing
    return (
        (input_tokens * i_rate / 1_000_000)
        + (output_tokens * o_rate / 1_000_000)
        + (cache_creation_tokens * cc_rate / 1_000_000)
        + (cache_read_tokens * cr_rate / 1_000_000)
    )
