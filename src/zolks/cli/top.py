"""top command implementation."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import sqlite3
from typing import Literal

import click
from rich.console import Console
from rich.table import Table

from zolks.cli._format import format_cost, format_tokens

NANODOLLARS_PER_USD = 1_000_000_000

GroupBy = Literal["agent", "user", "feature", "model"]
GROUP_COL = {
    "agent": "COALESCE(agent, 'untagged')",
    "user": "COALESCE(user_id, 'untagged')",
    "feature": "COALESCE(feature, 'untagged')",
    "model": "model",
}


def _window_start(since: str) -> datetime:
    now = datetime.now(timezone.utc)
    mapping = {"24h": timedelta(hours=24), "7d": timedelta(days=7), "30d": timedelta(days=30)}
    return now - mapping[since]


def _default_db_path() -> Path:
    return Path(os.getenv("ZOLKS_DB_PATH", "~/.zolks/events.db")).expanduser()


def _trend_symbol(current: float, previous: float) -> str:
    if previous <= 0 and current > 0:
        return "new"
    if previous <= 0 and current <= 0:
        return "→ flat"
    delta = ((current - previous) / previous) * 100
    if delta > 3:
        return f"↑ {delta:.0f}%"
    if delta < -3:
        return f"↓ {abs(delta):.0f}%"
    return "→ flat"


@click.command("top")
@click.option(
    "--group-by",
    "group_by",
    type=click.Choice(["agent", "user", "feature", "model"]),
    default="agent",
    show_default=True,
)
@click.option("--since", type=click.Choice(["24h", "7d", "30d"]), default="24h", show_default=True)
@click.option("--limit", type=int, default=10, show_default=True)
@click.option("--db-path", type=click.Path(path_type=Path), default=None)
def top_cmd(group_by: GroupBy, since: str, limit: int, db_path: Path | None) -> None:
    """Show top spenders grouped by attribution dimension."""
    path = (db_path or _default_db_path()).expanduser()
    console = Console()
    table = Table()
    table.add_column(group_by, style="bold")
    table.add_column("runs", justify="right")
    table.add_column("tokens", justify="right")
    table.add_column("cost", justify="right")
    table.add_column("trend", justify="right")

    if not path.exists():
        console.print(table)
        return

    start = _window_start(since)
    prev_start = start - (datetime.now(timezone.utc) - start)

    conn = sqlite3.connect(str(path))
    col = GROUP_COL[group_by]
    current_rows = conn.execute(
        f"""
        SELECT
            {col} AS key,
            COUNT(*) AS runs,
            COALESCE(SUM(input_tokens + output_tokens + cache_creation_tokens + cache_read_tokens), 0) AS tokens,
            COALESCE(SUM(cost_nanodollars), 0) AS cost_nano
        FROM events
        WHERE timestamp >= ?
        GROUP BY key
        ORDER BY cost_nano DESC
        LIMIT ?
        """,
        (start.isoformat(), limit),
    ).fetchall()

    previous_rows = conn.execute(
        f"""
        SELECT {col} AS key, COALESCE(SUM(cost_nanodollars), 0) AS cost_nano
        FROM events
        WHERE timestamp >= ? AND timestamp < ?
        GROUP BY key
        """,
        (prev_start.isoformat(), start.isoformat()),
    ).fetchall()
    conn.close()

    previous_map = {
        row[0]: float(row[1]) / NANODOLLARS_PER_USD
        for row in previous_rows
    }

    for key, runs, tokens, cost_nano in current_rows:
        cost_usd = float(cost_nano) / NANODOLLARS_PER_USD
        trend = _trend_symbol(cost_usd, previous_map.get(key, 0.0))
        table.add_row(
            str(key),
            format_tokens(int(runs)),
            format_tokens(int(tokens)),
            format_cost(cost_usd),
            trend,
        )

    console.print(table)
