"""stats command implementation."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import sqlite3

import click

from zolks.cli._format import format_cost, format_tokens

NANODOLLARS_PER_USD = 1_000_000_000

def _window_start(since: str) -> datetime:
    now = datetime.now(timezone.utc)
    mapping = {"24h": timedelta(hours=24), "7d": timedelta(days=7), "30d": timedelta(days=30)}
    return now - mapping[since]


def _default_db_path() -> Path:
    return Path(os.getenv("ZOLKS_DB_PATH", "~/.zolks/events.db")).expanduser()


@click.command("stats")
@click.option("--since", type=click.Choice(["24h", "7d", "30d"]), default="24h", show_default=True)
@click.option("--db-path", type=click.Path(path_type=Path), default=None)
def stats_cmd(since: str, db_path: Path | None) -> None:
    """Show aggregate totals for a time window."""
    path = (db_path or _default_db_path()).expanduser()
    if not path.exists():
        click.echo(f"zolks — last {since}\n  0 calls · 0 tokens · $0.00 · 0ms p50 latency")
        return

    start = _window_start(since).isoformat()
    conn = sqlite3.connect(str(path))
    row = conn.execute(
        """
        SELECT
            COUNT(*) AS calls,
            COALESCE(SUM(input_tokens + output_tokens + cache_creation_tokens + cache_read_tokens), 0) AS tokens,
            COALESCE(SUM(cost_nanodollars), 0) AS cost_nano,
            COALESCE(CAST(AVG(latency_ms) AS INTEGER), 0) AS p50
        FROM events
        WHERE timestamp >= ?
        """,
        (start,),
    ).fetchone()
    conn.close()

    calls, tokens, cost_nano, p50 = row
    cost_usd = float(cost_nano) / NANODOLLARS_PER_USD
    click.echo(f"zolks — last {since}")
    click.echo(
        f"  {format_tokens(int(calls))} calls · "
        f"{format_tokens(int(tokens))} tokens · "
        f"{format_cost(cost_usd)} · "
        f"{p50}ms p50 latency"
    )
