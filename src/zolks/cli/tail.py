"""tail command implementation."""

from __future__ import annotations

import os
from pathlib import Path
import sqlite3
import time

import click

NANODOLLARS_PER_USD = 1_000_000_000


def _default_db_path() -> Path:
    return Path(os.getenv("ZOLKS_DB_PATH", "~/.zolks/events.db")).expanduser()


@click.command("tail")
@click.option("--db-path", type=click.Path(path_type=Path), default=None)
@click.option("--poll-interval", type=float, default=0.5, show_default=True)
@click.option("--max-iterations", type=int, default=None, hidden=True)
def tail_cmd(db_path: Path | None, poll_interval: float, max_iterations: int | None) -> None:
    """Tail events from SQLite like a live stream."""
    path = (db_path or _default_db_path()).expanduser()
    if not path.exists():
        click.echo(f"No events database found at {path}")
        return

    conn = sqlite3.connect(str(path))
    last_seen = 0
    iterations = 0
    try:
        while True:
            rows = conn.execute(
                """
                SELECT rowid, timestamp, model, cost_nanodollars, latency_ms, COALESCE(agent, '(unknown)')
                FROM events
                WHERE rowid > ?
                ORDER BY rowid ASC
                """,
                (last_seen,),
            ).fetchall()
            for rowid, timestamp, model, cost_nano, latency_ms, agent in rows:
                last_seen = max(last_seen, int(rowid))
                cost_usd = float(cost_nano) / NANODOLLARS_PER_USD
                click.echo(
                    f"{timestamp} | {agent} | {model} | ${cost_usd:.6f} | {int(latency_ms)}ms"
                )
            time.sleep(poll_interval)
            iterations += 1
            if max_iterations is not None and iterations >= max_iterations:
                break
    except KeyboardInterrupt:
        pass
    finally:
        conn.close()
