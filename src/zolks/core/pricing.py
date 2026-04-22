"""Pricing table for supported providers. Versioned for historical accuracy."""

from __future__ import annotations

import warnings
from typing import Optional

# Current pricing version. Bump this whenever ANTHROPIC_PRICING changes.
# Every Event emitted under the current pricing is stamped with this number,
# so historical costs remain attributable to the prices that existed at the time.
CURRENT_PRICING_VERSION: int = 1

# Prices in USD per million tokens: (input, output, cache_create, cache_read)
# Source: https://docs.claude.com/en/docs/about-claude/models/overview
# Updated: 2026-04-22
ANTHROPIC_PRICING_V1: dict[str, tuple[float, float, float, float]] = {
    "claude-opus-4-7": (15.00, 75.00, 18.75, 1.50),
    "claude-opus-4-6": (15.00, 75.00, 18.75, 1.50),
    "claude-opus-4": (15.00, 75.00, 18.75, 1.50),
    "claude-sonnet-4-6": (3.00, 15.00, 3.75, 0.30),
    "claude-sonnet-4": (3.00, 15.00, 3.75, 0.30),
    "claude-haiku-4-5": (1.00, 5.00, 1.25, 0.10),
}

# Registry of all pricing versions. Append new tables here, never modify old ones.
# This is what makes historical cost queries reproducible.
ANTHROPIC_PRICING_BY_VERSION: dict[int, dict[str, tuple[float, float, float, float]]] = {
    1: ANTHROPIC_PRICING_V1,
}


_warned_unknown_models: set[str] = set()


def _warn_unknown_model(model: str) -> None:
    if model in _warned_unknown_models:
        return
    _warned_unknown_models.add(model)
    warnings.warn(
        f"Unknown Anthropic model '{model}'. Cost set to 0.0.",
        category=RuntimeWarning,
        stacklevel=3,
    )


def _resolve_pricing(model: str, version: int) -> Optional[tuple[float, float, float, float]]:
    table = ANTHROPIC_PRICING_BY_VERSION.get(version)
    if table is None:
        return None
    pricing = table.get(model)
    if pricing is not None:
        return pricing
    for key, value in table.items():
        if model.startswith(key):
            return value
    return None


def compute_cost(
    model: str,
    input_tokens: int,
    output_tokens: int,
    cache_creation_tokens: int = 0,
    cache_read_tokens: int = 0,
    pricing_version: int = CURRENT_PRICING_VERSION,
) -> float:
    """Compute Anthropic call cost in USD against a specific pricing version."""
    pricing = _resolve_pricing(model, pricing_version)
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
