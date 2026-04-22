"""Tests for event model and pricing."""

from __future__ import annotations

import warnings
import math

from zolks.core.pricing import ANTHROPIC_PRICING_V1, compute_cost


def test_compute_cost_handles_all_declared_models() -> None:
    for model, rates in ANTHROPIC_PRICING_V1.items():
        input_tokens = 2_000
        output_tokens = 1_500
        cache_creation_tokens = 250
        cache_read_tokens = 300
        i_rate, o_rate, cc_rate, cr_rate = rates

        expected = (
            input_tokens * i_rate / 1_000_000
            + output_tokens * o_rate / 1_000_000
            + cache_creation_tokens * cc_rate / 1_000_000
            + cache_read_tokens * cr_rate / 1_000_000
        )
        actual = compute_cost(
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_creation_tokens=cache_creation_tokens,
            cache_read_tokens=cache_read_tokens,
        )
        assert math.isclose(actual, expected, rel_tol=1e-12)


def test_compute_cost_supports_prefix_model_match() -> None:
    derived_model = "claude-opus-4-20250514"
    expected = compute_cost("claude-opus-4", 1000, 2000)
    actual = compute_cost(derived_model, 1000, 2000)
    assert math.isclose(actual, expected, rel_tol=1e-12)


def test_compute_cost_unknown_model_warns_once_and_returns_zero() -> None:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        first = compute_cost("claude-unknown-x", 123, 456)
        second = compute_cost("claude-unknown-x", 999, 111)

    assert first == 0.0
    assert second == 0.0
    assert len(caught) == 1
    assert "Unknown Anthropic model" in str(caught[0].message)
