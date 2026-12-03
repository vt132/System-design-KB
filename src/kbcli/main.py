"""Entry point for the `kb` command.

Subcommands (validate, build, eval, serve, ingest) are added by later milestones; see docs/10.
"""

import typer

from kbcore import __version__

app = typer.Typer(help="System Design KB tools.", no_args_is_help=True)


@app.callback()
def main() -> None:
    """System Design KB tools."""


@app.command()
def version() -> None:
    """Print the package version."""
    typer.echo(__version__)
