"""Tests for SQLite writer behavior."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import threading

from zolks.core.event import Event
from zolks.core.writer import SQLiteWriter


def _event(event_id: str, cost: float = 0.01) -> Event:
    return Event(
        id=event_id,
        timestamp=datetime.now(timezone.utc),
        provider="anthropic",
        model="claude-sonnet-4",
        input_tokens=100,
        output_tokens=50,
        cache_creation_tokens=0,
        cache_read_tokens=0,
        cost_usd=cost,
        latency_ms=123,
    )


def test_schema_migration_is_idempotent(tmp_path: Path) -> None:
    db = tmp_path / "events.db"
    writer = SQLiteWriter(db)
    writer.close()

    # Initialize again on same DB; this should not fail.
    writer2 = SQLiteWriter(db)
    writer2.close()

    conn = sqlite3.connect(str(db))
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='events'"
    ).fetchone()
    conn.close()
    assert row is not None


def test_write_batch_is_transactional_and_idempotent(tmp_path: Path) -> None:
    db = tmp_path / "events.db"
    writer = SQLiteWriter(db)
    writer.write_batch([_event("a"), _event("b"), _event("b", cost=0.02)])
    writer.close()

    conn = sqlite3.connect(str(db))
    count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    replaced = conn.execute("SELECT cost_usd FROM events WHERE id='b'").fetchone()[0]
    conn.close()

    assert count == 2
    assert replaced == 0.02


def test_wal_mode_allows_concurrent_reader(tmp_path: Path) -> None:
    db = tmp_path / "events.db"
    writer = SQLiteWriter(db)
    writer.write_batch([_event("a")])

    reader_result: list[int] = []

    def reader() -> None:
        conn = sqlite3.connect(str(db))
        row_count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        reader_result.append(row_count)
        conn.close()

    t = threading.Thread(target=reader)
    t.start()
    writer.write_batch([_event("b")])
    t.join(timeout=2)
    writer.close()

    assert reader_result
