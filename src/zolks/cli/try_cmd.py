"""`zolks try` end-to-end local smoke test command."""

from __future__ import annotations

from dataclasses import dataclass
import importlib.util
import os
from pathlib import Path
import socket
import sqlite3
import threading
import time
from typing import Optional

import click
import httpx

from zolks.cli.top import top_cmd
from zolks.core.buffer import get_buffer
from zolks.core.config import get_config, init
from zolks.core.event import compute_cost
from zolks.proxy.server import create_app


@dataclass
class _CheckResult:
    ok: bool
    message: str
    fix: Optional[str] = None
    optional: bool = False


def _check_anthropic_installed() -> _CheckResult:
    if importlib.util.find_spec("anthropic") is None:
        return _CheckResult(
            ok=False,
            message="anthropic package not installed",
            fix="Install with: pip install anthropic",
        )
    return _CheckResult(ok=True, message="anthropic package installed")


def _check_proxy_dependencies() -> _CheckResult:
    for package_name in ("uvicorn", "starlette", "httpx"):
        if importlib.util.find_spec(package_name) is None:
            return _CheckResult(
                ok=False,
                message=f"{package_name} package not installed",
                fix="Install with: pip install 'zolks[proxy]'",
            )
    return _CheckResult(ok=True, message="proxy dependencies installed")


def _check_api_key_set() -> _CheckResult:
    if os.getenv("ANTHROPIC_API_KEY"):
        return _CheckResult(ok=True, message="ANTHROPIC_API_KEY is set")
    return _CheckResult(
        ok=False,
        message="ANTHROPIC_API_KEY is not set",
        fix="Set it with: export ANTHROPIC_API_KEY='sk-ant-...'",
    )


def _check_keyring_backend() -> _CheckResult:
    if importlib.util.find_spec("keyring") is None:
        return _CheckResult(
            ok=False,
            message="keyring backend unavailable",
            fix="Optional: install with `pip install keyring` for secure local key storage",
            optional=True,
        )

    import keyring

    backend = keyring.get_keyring()
    backend_name = backend.__class__.__name__
    backend_module = backend.__class__.__module__
    if backend_name == "FailKeyring" or backend_module.startswith("keyring.backends.fail"):
        return _CheckResult(
            ok=False,
            message="keyring backend unavailable",
            fix="Install and configure a keyring backend, or continue with env vars",
            optional=True,
        )

    return _CheckResult(ok=True, message="keyring backend available")


def _print_check(result: _CheckResult) -> None:
    if result.ok:
        click.secho(f"  ✓ {result.message}", fg="green")
        return
    if result.optional:
        click.secho(f"  ! {result.message}", fg="yellow")
    else:
        click.secho(f"  ✗ {result.message}", fg="red", err=True)
    if result.fix:
        click.echo(f"    {result.fix}")


def _can_bind(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
        except OSError:
            return False
    return True


def _pick_port(host: str, requested_port: int) -> tuple[int, bool]:
    if _can_bind(host, requested_port):
        return requested_port, False
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        fallback_port = int(sock.getsockname()[1])
    return fallback_port, True


def _is_listening(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.1):
            return True
    except OSError:
        return False


def _event_count(db_path: Path) -> int:
    if not db_path.exists():
        return 0
    conn = sqlite3.connect(str(db_path))
    try:
        return int(conn.execute("SELECT COUNT(*) FROM events").fetchone()[0])
    finally:
        conn.close()


def _wait_for_event(db_path: Path, baseline_count: int, timeout_s: float = 3.0) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if _event_count(db_path) > baseline_count:
            return True
        time.sleep(0.05)
    return False


class _ProxyRunner:
    def __init__(self, host: str, port: int) -> None:
        import uvicorn

        self.host = host
        self.port = port
        self._server = uvicorn.Server(
            uvicorn.Config(
                app=create_app(),
                host=host,
                port=port,
                log_level="warning",
                access_log=False,
            )
        )
        self._thread = threading.Thread(target=self._server.run, daemon=True, name="zolks-try-proxy")

    def start(self, timeout_s: float = 5.0) -> None:
        self._thread.start()
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            if _is_listening(self.host, self.port):
                return
            if not self._thread.is_alive():
                break
            time.sleep(0.05)
        raise RuntimeError("proxy failed to start. Check if your local network stack allows binding.")

    def stop(self, timeout_s: float = 5.0) -> None:
        self._server.should_exit = True
        if self._thread.is_alive():
            self._thread.join(timeout=timeout_s)


@click.command("try")
@click.option("--host", default="127.0.0.1", show_default=True)
@click.option("--port", default=9191, show_default=True)
@click.option("--model", default="claude-haiku-4-5", show_default=True)
@click.option("--prompt", default="Say hello in one short line.", show_default=True)
@click.option("--keep-running", is_flag=True, help="Keep proxy running after the smoke call.")
@click.option("--db-path", type=click.Path(path_type=Path), default=None)
def try_cmd(
    host: str,
    port: int,
    model: str,
    prompt: str,
    keep_running: bool,
    db_path: Path | None,
) -> None:
    """Run one-command end-to-end proxy smoke test."""
    click.echo("Checking your setup...")
    checks = [
        _check_anthropic_installed(),
        _check_api_key_set(),
        _check_proxy_dependencies(),
        _check_keyring_backend(),
    ]
    for result in checks:
        _print_check(result)

    failures = [result for result in checks if not result.ok and not result.optional]
    if failures:
        raise SystemExit(1)

    selected_port, used_fallback = _pick_port(host, port)
    if used_fallback:
        click.secho(
            f"\nPort {port} is already in use. Falling back to {selected_port}.",
            fg="yellow",
        )

    click.echo(f"\nStarting proxy on {host}:{selected_port}...")
    init(db_path=db_path, auto_patch=False)
    cfg = get_config()
    baseline_count = _event_count(cfg.db_path)
    proxy_runner = _ProxyRunner(host=host, port=selected_port)

    try:
        proxy_runner.start()
        click.secho("  ✓ proxy listening", fg="green")

        click.echo(f"\nMaking a test call to {model}...")
        base_url = f"http://{host}:{selected_port}"
        start = time.monotonic()
        with httpx.Client(trust_env=False, timeout=30.0) as http_client:
            response = http_client.post(
                f"{base_url}/v1/messages",
                headers={
                    "x-api-key": os.environ["ANTHROPIC_API_KEY"],
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                    "x-zolks-agent": "zolks-try",
                    "x-zolks-feature": "smoke",
                },
                json={
                    "model": model,
                    "max_tokens": 48,
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
        latency_ms = int((time.monotonic() - start) * 1000)

        if response.status_code >= 400:
            details = response.text.strip()
            raise RuntimeError(
                f"Upstream request failed with HTTP {response.status_code}: {details[:300]}"
            )

        response_json = response.json()
        usage = response_json.get("usage", {}) if isinstance(response_json, dict) else {}
        input_tokens = int(usage.get("input_tokens", 0) or 0)
        output_tokens = int(usage.get("output_tokens", 0) or 0)
        resolved_model = str(response_json.get("model", model))
        cost_usd = compute_cost(
            model=resolved_model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_creation_tokens=int(getattr(usage, "cache_creation_input_tokens", 0) or 0),
            cache_read_tokens=int(getattr(usage, "cache_read_input_tokens", 0) or 0),
        )

        click.secho(
            (
                f"  ✓ got response in {latency_ms}ms "
                f"({input_tokens} input, {output_tokens} output tokens, ${cost_usd:.5f})"
            ),
            fg="green",
        )
    except Exception as exc:
        click.secho(f"\nSmoke test failed: {type(exc).__name__}: {exc}", fg="red", err=True)
        click.echo("Fix tips:")
        click.echo("  - Check ANTHROPIC_API_KEY is valid and has model access")
        click.echo("  - Check your internet connection and Anthropic API availability")
        click.echo("  - Re-run with: zolks try --port 9191")
        raise SystemExit(1)
    else:
        if keep_running:
            event_seen = _wait_for_event(cfg.db_path, baseline_count)
        else:
            get_buffer().close()
            event_seen = _event_count(cfg.db_path) > baseline_count

        if not event_seen:
            click.secho(
                "\nWarning: no new event was found in SQLite yet. Try running `zolks top` again.",
                fg="yellow",
            )

        click.echo("\nCaptured event:")
        top_cmd.main(
            args=[
                "--group-by",
                "agent",
                "--since",
                "24h",
                "--limit",
                "5",
                "--db-path",
                str(cfg.db_path),
            ],
            prog_name="zolks top",
            standalone_mode=False,
        )

        click.echo("\nEverything works. Point your tools at:")
        click.secho(f"  export ANTHROPIC_BASE_URL=http://{host}:{selected_port}", fg="cyan")
        if keep_running:
            click.echo("\nProxy will keep running. Press Ctrl-C to stop.")
            try:
                while True:
                    time.sleep(1.0)
            except KeyboardInterrupt:
                pass
        else:
            click.echo("\nThen run `zolks proxy start` to keep it running.")
    finally:
        proxy_runner.stop()
