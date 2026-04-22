"""Tests for async buffer behavior."""

from __future__ import annotations

from datetime import datetime, timezone
from threading import Lock
import time

from zolks.core.buffer import AsyncBuffer
from zolks.core.event import Event


class FakeWriter:
    def __init__(self) -> None:
        self.calls: list[list[Event]] = []
        self._lock = Lock()

    def write_batch(self, events: list[Event]) -> None:
        with self._lock:
            self.calls.append(events)

    @property
    def total_events(self) -> int:
        with self._lock:
            return sum(len(batch) for batch in self.calls)


def _event(event_id: str) -> Event:
    return Event(
        id=event_id,
        timestamp=datetime.now(timezone.utc),
        provider="anthropic",
        model="claude-haiku-4-5",
        input_tokens=1,
        output_tokens=1,
        cost_usd=0.0,
        latency_ms=1,
    )


def test_enqueue_is_non_blocking() -> None:
    writer = FakeWriter()
    buffer = AsyncBuffer(writer=writer, flush_interval=0.5, batch_size=50)

    start = time.monotonic()
    for i in range(500):
        buffer.enqueue(_event(str(i)))
    elapsed = time.monotonic() - start
    buffer.close()

    assert elapsed < 0.2


def test_background_thread_flushes() -> None:
    writer = FakeWriter()
    buffer = AsyncBuffer(writer=writer, flush_interval=0.05, batch_size=20)
    buffer.enqueue(_event("a"))
    buffer.enqueue(_event("b"))

    deadline = time.monotonic() + 1.5
    while time.monotonic() < deadline:
        if writer.total_events >= 2:
            break
        time.sleep(0.02)
    buffer.close()

    assert writer.total_events >= 2


def test_close_drains_remaining_events() -> None:
    writer = FakeWriter()
    buffer = AsyncBuffer(writer=writer, flush_interval=1.0, batch_size=1000)
    for i in range(10):
        buffer.enqueue(_event(f"ev-{i}"))

    buffer.close()
    assert writer.total_events == 10
