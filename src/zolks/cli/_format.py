"""Shared formatting helpers for CLI output."""

from __future__ import annotations


def format_cost(cost: float) -> str:
    """Format cost in USD with precision matching the magnitude."""
    if cost == 0:
        return "$0.00"
    if cost < 0:
        return f"-{format_cost(-cost)}"
    if cost < 0.001:
        return f"${cost:.6f}"
    if cost < 0.01:
        return f"${cost:.4f}"
    if cost < 0.1:
        return f"${cost:.3f}"
    if cost < 1000:
        return f"${cost:.2f}"
    return f"${cost:,.2f}"


def format_tokens(tokens: int) -> str:
    """Format token counts with comma grouping."""
    return f"{tokens:,}"
