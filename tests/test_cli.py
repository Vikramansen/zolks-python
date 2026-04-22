"""Tests for CLI commands."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from click.testing import CliRunner

from zolks.cli.main import cli
from zolks.cli import try_cmd as try_module
from zolks.core.event import Event
from zolks.core.writer import SQLiteWriter


def _insert_fixture_events(db_path: Path) -> None:
    now = datetime.now(timezone.utc)
    writer = SQLiteWriter(db_path)
    writer.write_batch(
        [
            Event(
                id="1",
                timestamp=now - timedelta(hours=2),
                provider="anthropic",
                model="claude-sonnet-4",
                input_tokens=100,
                output_tokens=40,
                cost_usd=0.05,
                latency_ms=230,
                agent="refund-bot",
            ),
            Event(
                id="2",
                timestamp=now - timedelta(hours=1),
                provider="anthropic",
                model="claude-haiku-4-5",
                input_tokens=50,
                output_tokens=30,
                cost_usd=0.02,
                latency_ms=120,
                agent="support-triage",
            ),
            Event(
                id="3",
                timestamp=now - timedelta(hours=3),
                provider="anthropic",
                model="claude-sonnet-4",
                input_tokens=70,
                output_tokens=35,
                cost_usd=0.03,
                latency_ms=180,
                agent="refund-bot",
            ),
        ]
    )
    writer.close()


def test_stats_command_output_shape(tmp_path: Path) -> None:
    db = tmp_path / "events.db"
    _insert_fixture_events(db)
    runner = CliRunner()
    result = runner.invoke(cli, ["stats", "--since", "24h", "--db-path", str(db)])
    assert result.exit_code == 0
    assert "zolks — last 24h" in result.output
    assert "calls" in result.output
    assert "tokens" in result.output
    assert "$" in result.output


def test_top_command_output_shape(tmp_path: Path) -> None:
    db = tmp_path / "events.db"
    _insert_fixture_events(db)
    runner = CliRunner()
    result = runner.invoke(
        cli,
        ["top", "--group-by", "agent", "--since", "24h", "--limit", "5", "--db-path", str(db)],
    )
    assert result.exit_code == 0
    assert "refund-bot" in result.output
    assert "support-triage" in result.output
    assert "trend" in result.output.lower()


def test_tail_command_streams_rows(tmp_path: Path) -> None:
    db = tmp_path / "events.db"
    _insert_fixture_events(db)
    runner = CliRunner()
    result = runner.invoke(
        cli,
        ["tail", "--db-path", str(db), "--poll-interval", "0.01", "--max-iterations", "1"],
    )
    assert result.exit_code == 0
    assert "refund-bot" in result.output
    assert "claude-sonnet-4" in result.output


def test_try_command_requires_api_key(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    runner = CliRunner()
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(try_module, "_check_anthropic_installed", lambda: try_module._CheckResult(True, "ok"))
    monkeypatch.setattr(try_module, "_check_proxy_dependencies", lambda: try_module._CheckResult(True, "ok"))
    monkeypatch.setattr(try_module, "_check_keyring_backend", lambda: try_module._CheckResult(True, "ok"))

    result = runner.invoke(cli, ["try"])
    assert result.exit_code == 1
    assert "ANTHROPIC_API_KEY is not set" in result.output


def test_try_command_is_registered_in_help() -> None:
    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "try" in result.output


def test_top_command_formats_microcent_costs(tmp_path: Path) -> None:
    db = tmp_path / "events.db"
    writer = SQLiteWriter(db)
    writer.write_batch(
        [
            Event(
                id="micro",
                timestamp=datetime.now(timezone.utc),
                provider="anthropic",
                model="claude-haiku-4-5",
                input_tokens=10,
                output_tokens=10,
                cost_usd=0.00007,
                latency_ms=42,
                agent="tiny-cost-agent",
            )
        ]
    )
    writer.close()

    runner = CliRunner()
    result = runner.invoke(
        cli,
        ["top", "--group-by", "agent", "--since", "24h", "--limit", "5", "--db-path", str(db)],
    )
    assert result.exit_code == 0
    assert "tiny-cost-agent" in result.output
    assert "$0.000070" in result.output
