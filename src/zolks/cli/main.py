"""CLI entry point."""

import click


@click.group()
def cli() -> None:
    """Zolks command line interface."""


if __name__ == "__main__":
    cli()
