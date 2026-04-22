"""Tests for CLI formatting helpers."""

from __future__ import annotations

from zolks.cli._format import format_cost, format_tokens


def test_format_cost_zero() -> None:
    assert format_cost(0) == "$0.00"
    assert format_cost(0.0) == "$0.00"


def test_format_cost_microcent() -> None:
    assert format_cost(0.00007) == "$0.000070"


def test_format_cost_sub_cent() -> None:
    assert format_cost(0.0023) == "$0.0023"


def test_format_cost_cents() -> None:
    assert format_cost(0.047) == "$0.047"


def test_format_cost_dollars() -> None:
    assert format_cost(0.42) == "$0.42"
    assert format_cost(12.40) == "$12.40"


def test_format_cost_thousands() -> None:
    assert format_cost(1240.50) == "$1,240.50"


def test_format_tokens() -> None:
    assert format_tokens(0) == "0"
    assert format_tokens(1234) == "1,234"
    assert format_tokens(1_234_567) == "1,234,567"
