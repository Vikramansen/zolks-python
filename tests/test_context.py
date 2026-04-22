"""Tests for context-based attribution helpers."""

from __future__ import annotations

import asyncio

import pytest

from zolks.core.context import current_tags, tag, track


def test_empty_stack_returns_empty_dict() -> None:
    assert current_tags() == {}


def test_single_tag_block() -> None:
    with tag(agent="foo"):
        assert current_tags() == {"agent": "foo"}
    assert current_tags() == {}


def test_nested_merges_with_inner_winning() -> None:
    with tag(agent="outer", user_id="u1"):
        with tag(agent="inner", feature="f1"):
            tags = current_tags()
            assert tags["agent"] == "inner"
            assert tags["user_id"] == "u1"
            assert tags["feature"] == "f1"
        assert current_tags() == {"agent": "outer", "user_id": "u1"}


def test_exception_still_pops_frame() -> None:
    with pytest.raises(ValueError):
        with tag(agent="foo"):
            raise ValueError("boom")
    assert current_tags() == {}


def test_decorator_sync() -> None:
    @track(agent="decorated")
    def wrapped() -> dict[str, object]:
        return current_tags()

    assert wrapped() == {"agent": "decorated"}
    assert current_tags() == {}


def test_decorator_async() -> None:
    @track(agent="async-decorated")
    async def wrapped() -> dict[str, object]:
        return current_tags()

    result = asyncio.run(wrapped())
    assert result == {"agent": "async-decorated"}


def test_concurrent_async_tasks_isolated() -> None:
    observed: dict[str, dict[str, object]] = {}

    async def task(name: str, delay: float) -> None:
        with tag(agent=name):
            await asyncio.sleep(delay)
            observed[name] = current_tags()

    async def runner() -> None:
        await asyncio.gather(task("agent-a", 0.02), task("agent-b", 0.01))

    asyncio.run(runner())
    assert observed["agent-a"] == {"agent": "agent-a"}
    assert observed["agent-b"] == {"agent": "agent-b"}


def test_extra_tags_pass_through() -> None:
    with tag(agent="foo", environment="prod", customer_tier="enterprise"):
        tags = current_tags()
        assert tags["agent"] == "foo"
        assert tags["environment"] == "prod"
        assert tags["customer_tier"] == "enterprise"


def test_empty_tag_call_is_noop() -> None:
    with tag():
        assert current_tags() == {}
