"""`zolks proxy start` command."""

from __future__ import annotations

import sys

import click


@click.group("proxy")
def proxy_group() -> None:
    """Local proxy for capturing AI API calls."""


@proxy_group.command("start")
@click.option("--host", default="127.0.0.1", show_default=True)
@click.option("--port", default=9191, show_default=True)
@click.option("--upstream", default=None, help="Upstream API base URL")
def start_cmd(host: str, port: int, upstream: str | None) -> None:
    """Run the local proxy in the foreground."""
    try:
        import uvicorn
    except ImportError:
        click.echo(
            "zolks proxy requires extra dependencies. Install with:\n"
            "    pip install 'zolks[proxy]'",
            err=True,
        )
        sys.exit(1)

    from zolks.core.config import get_config, init
    from zolks.proxy.server import DEFAULT_UPSTREAM, create_app

    init(auto_patch=False)
    cfg = get_config()
    effective_upstream = upstream or DEFAULT_UPSTREAM
    app = create_app(upstream_url=effective_upstream)

    click.secho(f"Zolks proxy running on http://{host}:{port}", fg="green", bold=True)
    click.echo(f"  Forwarding to {effective_upstream}")
    click.echo(f"  Capturing events to {cfg.db_path}")
    click.echo()
    click.echo("Point your tools at:")
    click.secho(f"    export ANTHROPIC_BASE_URL=http://{host}:{port}", fg="cyan")
    click.echo()
    click.echo("Press Ctrl-C to stop.")
    uvicorn.run(app, host=host, port=port, log_level="warning", access_log=False)
