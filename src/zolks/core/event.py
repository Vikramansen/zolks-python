"""Event model - versioned with the storage schema."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

# Re-export for backward compatibility with existing imports.
from .pricing import CURRENT_PRICING_VERSION, compute_cost

__all__ = ["Event", "new_event", "compute_cost", "CURRENT_PRICING_VERSION"]

# Valid values for Event.source. Cloud is reserved for future use.
SOURCE_SDK = "sdk"
SOURCE_PROXY = "proxy"
SOURCE_CLOUD = "cloud"

VALID_SOURCES: frozenset[str] = frozenset({SOURCE_SDK, SOURCE_PROXY, SOURCE_CLOUD})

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

    # computed cost in USD as float for ergonomics. Storage converts to nanodollars.
    cost_usd: float = 0.0

    # pricing table version used to compute cost_usd. Stamped at emit time.
    pricing_version: int = CURRENT_PRICING_VERSION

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

    # capture metadata
    source: str = SOURCE_SDK  # "sdk" | "proxy" | "cloud"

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
