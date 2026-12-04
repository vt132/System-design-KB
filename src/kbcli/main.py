"""Entry point for the `kb` command.

Subcommands: version, validate, build, serve. `eval` and `ingest` arrive in M3 and M5 (docs/10).
"""

from pathlib import Path
from typing import Annotated

import typer

from kbcore import __version__
from kbcore.build import BuildError, build_all
from kbcore.issues import Issue
from kbcore.validate import validate_kb
from kbcore.vocab import VocabError

app = typer.Typer(help="System Design KB tools.", no_args_is_help=True)

KbOption = Annotated[Path, typer.Option("--kb", help="KB root directory.")]
EvalsOption = Annotated[
    Path, typer.Option("--evals", help="Golden queries file; skipped if it does not exist.")
]


def _evals_or_none(path: Path) -> Path | None:
    return path if path.is_file() else None


def _print_issues(issues: list[Issue]) -> None:
    for issue in issues:
        typer.echo(issue.format(), err=True)


@app.callback()
def main() -> None:
    """System Design KB tools."""


@app.command()
def version() -> None:
    """Print the package version."""
    typer.echo(__version__)


@app.command()
def validate(
    kb: KbOption = Path("kb"),
    evals: EvalsOption = Path("evals/queries.yaml"),
    strict: Annotated[bool, typer.Option(help="Treat warnings as errors.")] = False,
) -> None:
    """Validate every entry, the vocab and the golden queries. Exit code 1 on errors."""
    try:
        report = validate_kb(kb, _evals_or_none(evals))
    except VocabError as exc:
        typer.echo(f"vocab error: {exc}", err=True)
        raise typer.Exit(code=2) from None
    _print_issues(report.issues)
    typer.echo(
        f"{len(report.documents)} entries: {len(report.errors)} errors, "
        f"{len(report.warnings)} warnings"
    )
    if report.errors or (strict and report.warnings):
        raise typer.Exit(code=1)


@app.command()
def build(
    kb: KbOption = Path("kb"),
    out: Annotated[Path, typer.Option("--out", help="Output directory.")] = Path("build"),
    evals: EvalsOption = Path("evals/queries.yaml"),
) -> None:
    """Validate, then write OUT/kb.sqlite, OUT/llms.txt and kb/**/_index.md."""
    try:
        result = build_all(kb, out, _evals_or_none(evals))
    except VocabError as exc:
        typer.echo(f"vocab error: {exc}", err=True)
        raise typer.Exit(code=2) from None
    except BuildError as exc:
        _print_issues(exc.report.issues)
        typer.echo(f"build aborted: {exc}", err=True)
        raise typer.Exit(code=1) from None
    _print_issues(result.report.warnings)
    typer.echo(
        f"build {result.build_id}: {len(result.report.documents)} entries -> {result.index_path}, "
        f"{result.llms_txt_path}, {len(result.index_files)} _index.md files"
    )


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
