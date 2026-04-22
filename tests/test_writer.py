"""Tests for SQLite writer behavior."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import threading

from zolks.core.event import Event
from zolks.core.writer import CURRENT_SCHEMA_VERSION, USD_TO_NANODOLLARS, SQLiteWriter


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
        pricing_version=1,
        latency_ms=123,
        source="sdk",
    )


def test_schema_is_at_current_version(tmp_path: Path) -> None:
    db = tmp_path / "events.db"
    writer = SQLiteWriter(db)
    writer.close()

    conn = sqlite3.connect(str(db))
    row = conn.execute(
        "SELECT value FROM schema_meta WHERE key='schema_version'"
    ).fetchone()
    conn.close()
    assert row is not None
    assert int(row[0]) == CURRENT_SCHEMA_VERSION


def test_schema_migration_is_idempotent(tmp_path: Path) -> None:
    db = tmp_path / "events.db"
    writer = SQLiteWriter(db)
    writer.close()
    writer2 = SQLiteWriter(db)
    writer2.close()


def test_write_batch_is_transactional_and_idempotent(tmp_path: Path) -> None:
    db = tmp_path / "events.db"
    writer = SQLiteWriter(db)
    writer.write_batch([_event("a"), _event("b"), _event("b", cost=0.02)])
    writer.close()

    conn = sqlite3.connect(str(db))
    count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    replaced = conn.execute("SELECT cost_nanodollars FROM events WHERE id='b'").fetchone()[0]
    conn.close()

    assert count == 2
    assert replaced == int(round(0.02 * USD_TO_NANODOLLARS))


def test_cost_stored_as_nanodollars(tmp_path: Path) -> None:
    db = tmp_path / "events.db"
    writer = SQLiteWriter(db)
    writer.write_batch([_event("a", cost=0.00007)])
    writer.close()

    conn = sqlite3.connect(str(db))
    row = conn.execute("SELECT cost_nanodollars FROM events WHERE id='a'").fetchone()
    conn.close()
    assert row is not None
    assert row[0] == 70_000


def test_sub_cent_cost_roundtrips_without_loss(tmp_path: Path) -> None:
    """Key property: microcent costs must be storable exactly."""
    db = tmp_path / "events.db"
    writer = SQLiteWriter(db)
    for i in range(100):
        writer.write_batch([_event(f"e{i}", cost=0.00007)])
    writer.close()

    conn = sqlite3.connect(str(db))
    total_nano = conn.execute("SELECT SUM(cost_nanodollars) FROM events").fetchone()[0]
    conn.close()
    assert total_nano == 7_000_000


def test_source_field_defaults_and_roundtrips(tmp_path: Path) -> None:
    db = tmp_path / "events.db"
    writer = SQLiteWriter(db)
    writer.write_batch(
        [
            _event("a"),
            Event(
                id="b",
                timestamp=datetime.now(timezone.utc),
                provider="anthropic",
                model="claude-haiku-4-5",
                input_tokens=1,
                output_tokens=1,
                cost_usd=0.0,
                latency_ms=1,
                source="proxy",
            ),
        ]
    )
    writer.close()

    conn = sqlite3.connect(str(db))
    rows = dict(conn.execute("SELECT id, source FROM events").fetchall())
    conn.close()
    assert rows == {"a": "sdk", "b": "proxy"}


def test_legacy_v01_schema_gets_archived(tmp_path: Path) -> None:
    """Old 0.1.0 DBs should have their events table archived, not dropped."""
    db = tmp_path / "events.db"

    conn = sqlite3.connect(str(db))
    conn.executescript(
        """
        CREATE TABLE events (
            id TEXT PRIMARY KEY,
            cost_usd REAL,
            input_tokens INTEGER
        );
        INSERT INTO events (id, cost_usd, input_tokens) VALUES ('old-1', 0.05, 100);
        """
    )
    conn.commit()
    conn.close()

    writer = SQLiteWriter(db)
    writer.close()

    conn = sqlite3.connect(str(db))
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    archived_row = conn.execute("SELECT id, cost_usd FROM events_v01_archive").fetchone()
    events_cols = [r[1] for r in conn.execute("PRAGMA table_info(events)").fetchall()]
    conn.close()

    assert "events" in tables
    assert "events_v01_archive" in tables
    assert "schema_meta" in tables
    assert archived_row == ("old-1", 0.05)
    assert "cost_nanodollars" in events_cols
    assert "cost_usd" not in events_cols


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
