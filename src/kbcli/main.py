"""Entry point for the `kb` command.

Subcommands: version, validate, build, eval, serve. `ingest` arrives in M5 (docs/10).
"""

from pathlib import Path
from typing import Annotated

import typer

from kbcore import __version__
from kbcore.build import BuildError, build_all
from kbcore.evals import DEFAULT_TOLERANCE, check_gate, run_evals, write_report
from kbcore.issues import Issue
from kbcore.query import IndexVersionError, KbIndex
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


@app.command(name="eval")
def eval_(
    index: Annotated[Path, typer.Option("--index", help="kb.sqlite from `kb build`.")] = Path(
        "build/kb.sqlite"
    ),
    queries: Annotated[Path, typer.Option("--queries", help="Golden queries.")] = Path(
        "evals/queries.yaml"
    ),
    out: Annotated[Path, typer.Option("--out", help="Where to write metrics.json.")] = Path(
        "build/metrics.json"
    ),
    baseline: Annotated[
        Path, typer.Option("--baseline", help="Metrics of the last accepted build (D26 gate).")
    ] = Path("evals/baseline.json"),
    tolerance: Annotated[
        float, typer.Option(help="Allowed Recall@5 drop, in percentage points.")
    ] = DEFAULT_TOLERANCE,
    write_baseline: Annotated[
        bool, typer.Option("--write-baseline", help="Accept these results as the new baseline.")
    ] = False,
) -> None:
    """Run the retrieval evals: Recall@5, MRR, nDCG by type and split. Exit 1 if Recall@5 drops
    more than TOLERANCE points below the baseline; the gate is skipped if there is no baseline."""
    try:
        with KbIndex.open(index) as kb_index:
            report = run_evals(kb_index, queries)
    except (FileNotFoundError, IndexVersionError) as exc:
        typer.echo(f"eval error: {exc}", err=True)
        raise typer.Exit(code=2) from None
    write_report(report, out)
    o = report.overall
    typer.echo(
        f"build {report.build_id}: {o.queries} queries, Recall@5 {o.recall_at_5:.2f}, "
        f"MRR {o.mrr:.3f}, nDCG@5 {o.ndcg_at_5:.3f} -> {out}"
    )
    for split, s in report.by_split.items():
        typer.echo(f"  {split:<8} Recall@5 {s.recall_at_5:6.2f}  MRR {s.mrr:.3f}  ({s.queries})")
    for qtype, splits in report.by_type.items():
        s = splits["all"]
        typer.echo(f"  {qtype:<10} Recall@5 {s.recall_at_5:6.2f}  MRR {s.mrr:.3f}  ({s.queries})")
    for miss in (q for q in report.queries if not q.hit or q.unwanted):
        why = "missed" if not miss.hit else f"unwanted {', '.join(miss.unwanted)}"
        typer.echo(f"  {miss.id} ({miss.split}): {why}; top {miss.top}", err=True)
    if write_baseline:
        write_report(report, baseline)
        typer.echo(f"baseline updated: {baseline}")
        return
    if not baseline.is_file():
        typer.echo(f"no baseline at {baseline}; gate skipped")
        return
    passed, message = check_gate(report, baseline, tolerance)
    typer.echo(message, err=not passed)
    if not passed:
        raise typer.Exit(code=1)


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
