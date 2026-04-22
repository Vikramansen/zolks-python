"""Async buffering layer."""

from __future__ import annotations

import atexit
import queue
import threading
import time
import warnings
from typing import Optional

from .event import Event
from .writer import Writer


class AsyncBuffer:
    """Queue-based asynchronous write buffer."""

    def __init__(self, writer: Writer, flush_interval: float = 0.5, batch_size: int = 100) -> None:
        self._queue: queue.Queue[Event] = queue.Queue()
        self._writer = writer
        self._flush_interval = flush_interval
        self._batch_size = batch_size
        self._shutdown = threading.Event()
        self._thread = threading.Thread(target=self._flush_loop, daemon=True, name="zolks-flush")
        self._thread.start()
        atexit.register(self.close)

    def enqueue(self, event: Event) -> None:
        """Queue an event without blocking or raising into user code."""
        try:
            self._queue.put_nowait(event)
        except Exception:
            # Never break caller execution for telemetry.
            pass

    def _flush_loop(self) -> None:
        while not self._shutdown.is_set():
            batch: list[Event] = []
            deadline = time.monotonic() + self._flush_interval
            while len(batch) < self._batch_size and time.monotonic() < deadline:
                try:
                    timeout = max(0.0, deadline - time.monotonic())
                    event = self._queue.get(timeout=timeout)
                    batch.append(event)
                except queue.Empty:
                    break

            if not batch:
                continue

            try:
                self._writer.write_batch(batch)
            except Exception as exc:
                warnings.warn(
                    f"zolks writer failed during flush: {exc}",
                    category=RuntimeWarning,
                    stacklevel=2,
                )

    def close(self, timeout: float = 2.0) -> None:
        """Drain all queued events and stop the flush thread."""
        self._shutdown.set()

        remaining: list[Event] = []
        while True:
            try:
                remaining.append(self._queue.get_nowait())
            except queue.Empty:
                break

        if remaining:
            try:
                self._writer.write_batch(remaining)
            except Exception:
                pass

        if self._thread.is_alive():
            self._thread.join(timeout=timeout)


_BUFFER: Optional[AsyncBuffer] = None


def get_buffer() -> AsyncBuffer:
    """Return the singleton buffer.

    Buffer lifecycle is fully wired in milestone 5.
    """
    global _BUFFER
    if _BUFFER is None:
        raise RuntimeError("Buffer has not been initialized yet.")
    return _BUFFER


def set_buffer(buffer: AsyncBuffer) -> None:
    """Set singleton buffer instance."""
    global _BUFFER
    _BUFFER = buffer
