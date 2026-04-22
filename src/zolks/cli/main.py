"""CLI entry point."""

from __future__ import annotations

import click

from zolks.cli.stats import stats_cmd
from zolks.cli.tail import tail_cmd
from zolks.cli.top import top_cmd

@click.group()
def cli() -> None:
    """Zolks command line interface."""


cli.add_command(stats_cmd)
cli.add_command(top_cmd)
cli.add_command(tail_cmd)


if __name__ == "__main__":
    cli()
