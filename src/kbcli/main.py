"""Entry point for the `kb` command.

Subcommands (validate, build, eval, serve, ingest) are added by later milestones; see docs/10.
"""

from typing import Annotated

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


@app.command()
def serve(
    host: Annotated[str, typer.Option(help="Interface to bind (0.0.0.0 inside containers).")] = (
        "127.0.0.1"
    ),
    port: Annotated[int, typer.Option(help="Port to listen on.")] = 8080,
) -> None:
    """Run the read-only HTTP server (needs the [server] extra)."""
    try:
        import uvicorn

        from kbserver.app import create_app
    except ImportError:
        typer.echo("The server needs the [server] extra: uv sync --extra server", err=True)
        raise typer.Exit(code=1) from None
    uvicorn.run(create_app(), host=host, port=port, server_header=False)
