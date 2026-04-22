"""Tests for Anthropic monkey patch integration."""

from __future__ import annotations

from dataclasses import dataclass
import asyncio
import types
import sys

import zolks
from zolks.core.context import current_tags
from zolks.core.config import get_config
from zolks.integrations import anthropic as integration


@dataclass
class _Usage:
    input_tokens: int
    output_tokens: int
    cache_creation_input_tokens: int = 0
    cache_read_input_tokens: int = 0


@dataclass
class _Response:
    usage: _Usage


class _RecorderBuffer:
    def __init__(self) -> None:
        self.events = []

    def enqueue(self, event) -> None:  # type: ignore[no-untyped-def]
        self.events.append(event)


def _install_fake_anthropic(sync_raises: bool = False, async_raises: bool = False) -> None:
    messages_module = types.ModuleType("anthropic.resources.messages")

    class Messages:
        def create(self, *args, **kwargs):  # type: ignore[no-untyped-def]
            if sync_raises:
                raise ValueError("boom")
            return _Response(_Usage(input_tokens=11, output_tokens=7))

    class AsyncMessages:
        async def create(self, *args, **kwargs):  # type: ignore[no-untyped-def]
            if async_raises:
                raise RuntimeError("async boom")
            return _Response(_Usage(input_tokens=13, output_tokens=9))

    messages_module.Messages = Messages
    messages_module.AsyncMessages = AsyncMessages

    anthropic_module = types.ModuleType("anthropic")
    anthropic_module.Anthropic = type("Anthropic", (), {})
    anthropic_module.AsyncAnthropic = type("AsyncAnthropic", (), {})
    anthropic_module.resources = types.SimpleNamespace(messages=messages_module)

    sys.modules["anthropic"] = anthropic_module
    sys.modules["anthropic.resources"] = types.ModuleType("anthropic.resources")
    sys.modules["anthropic.resources.messages"] = messages_module


def _setup_runtime() -> _RecorderBuffer:
    cfg = get_config()
    cfg.enabled = True
    cfg.env = "test"

    recorder = _RecorderBuffer()
    integration.get_buffer = lambda: recorder  # type: ignore[assignment]
    integration._patched = False
    return recorder


def test_sync_messages_create_emits_event() -> None:
    _install_fake_anthropic()
    recorder = _setup_runtime()

    integration.patch_anthropic()

    messages_cls = sys.modules["anthropic.resources.messages"].Messages
    with zolks.tag(agent="refund-bot", feature="checkout", team="growth"):
        response = messages_cls().create(model="claude-haiku-4-5", stream=False)
    assert response.usage.input_tokens == 11
    assert len(recorder.events) == 1
    event = recorder.events[0]
    assert event.provider == "anthropic"
    assert event.agent == "refund-bot"
    assert event.tags["team"] == "growth"
    assert event.success is True


def test_sync_error_path_emits_failure_event() -> None:
    _install_fake_anthropic(sync_raises=True)
    recorder = _setup_runtime()
    integration.patch_anthropic()
    messages_cls = sys.modules["anthropic.resources.messages"].Messages

    try:
        with zolks.tag(agent="failing-bot", feature="checkout", team="core"):
            messages_cls().create(model="claude-haiku-4-5")
    except ValueError:
        pass
    else:  # pragma: no cover
        assert False, "Expected ValueError to be raised"

    assert len(recorder.events) == 1
    assert recorder.events[0].success is False
    assert recorder.events[0].error_type == "ValueError"
    assert recorder.events[0].agent == "failing-bot"
    assert recorder.events[0].tags["team"] == "core"


def test_async_messages_create_emits_event() -> None:
    _install_fake_anthropic()
    recorder = _setup_runtime()
    integration.patch_anthropic()
    async_messages_cls = sys.modules["anthropic.resources.messages"].AsyncMessages

    async def run() -> None:
        with zolks.tag(agent="async-bot", feature="research", team="ml"):
            response = await async_messages_cls().create(model="claude-sonnet-4")
        assert response.usage.output_tokens == 9

    asyncio.run(run())
    assert len(recorder.events) == 1
    assert recorder.events[0].model == "claude-sonnet-4"
    assert recorder.events[0].agent == "async-bot"
    assert recorder.events[0].tags["team"] == "ml"


def test_tag_context_propagates_agent_to_emitted_event() -> None:
    _install_fake_anthropic()
    recorder = _setup_runtime()
    integration.patch_anthropic()
    messages_cls = sys.modules["anthropic.resources.messages"].Messages

    with zolks.tag(agent="test-agent"):
        _ = messages_cls().create(model="claude-haiku-4-5", stream=False)

    assert len(recorder.events) == 1
    assert recorder.events[0].agent == "test-agent"
    assert current_tags() == {}
