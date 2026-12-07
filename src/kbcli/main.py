"""Entry point for the `kb` command.

Subcommands: version, validate, build, eval, serve, keygen, ingest (harvest, score, report, prices).
"""

import dataclasses
import re
from pathlib import Path
from typing import Annotated

import typer

from kbcli.dotenv import load_dotenv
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
    """System Design KB tools. Settings and keys can also come from a `.env` file."""
    load_dotenv()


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
    index: Annotated[
        Path | None,
        typer.Option("--index", help="kb.sqlite to serve (default: $KB_INDEX or build/kb.sqlite)."),
    ] = None,
    stdio: Annotated[
        bool, typer.Option("--stdio", help="Serve MCP over stdin/stdout for a local agent.")
    ] = False,
) -> None:
    """Run the read-only server: HTTP (MCP at /mcp, REST, raw pages) or MCP over stdio.
    Needs the [server] extra."""
    try:
        import uvicorn

        from kbserver.app import create_app, run_stdio
        from kbserver.settings import Settings, SettingsError
    except ImportError:
        typer.echo("The server needs the [server] extra: uv sync --extra server", err=True)
        raise typer.Exit(code=1) from None
    try:
        settings = Settings.from_env()
        if index is not None:
            settings = dataclasses.replace(settings, index_path=index)
        if stdio:
            run_stdio(settings)
            return
        http_app = create_app(settings)
    except (SettingsError, FileNotFoundError, IndexVersionError) as exc:
        typer.echo(f"serve error: {exc}", err=True)
        raise typer.Exit(code=2) from None
    # No access log: it would record client IPs; the demand log is the anonymous record.
    uvicorn.run(http_app, host=host, port=port, server_header=False, access_log=False)


@app.command()
def keygen(
    key_id: Annotated[str, typer.Argument(help="Label for the key holder, e.g. alice-laptop.")],
) -> None:
    """Create an API key: give the key to the client, add the KB_API_KEYS entry to the server."""
    from kbserver.keys import hash_key, new_key

    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", key_id):
        typer.echo("key id: use 1-64 letters, digits, '.', '_' or '-'", err=True)
        raise typer.Exit(code=2)
    key = new_key()
    typer.echo(f"API key for the client (shown once): {key}")
    typer.echo(f"KB_API_KEYS entry for the server:   {key_id}:{hash_key(key)}")


# ------------------------------------------------------------------------------ kb ingest

ingest_app = typer.Typer(
    help="Ingestion pipeline (needs the [ingest] extra).", no_args_is_help=True
)
app.add_typer(ingest_app, name="ingest")

StateOption = Annotated[
    Path, typer.Option("--state", help="Ingestion state DB (created if missing).")
]
DEFAULT_STATE = Path(".cache/ingest/state.sqlite")


@ingest_app.command("harvest")
def ingest_harvest(
    sources: Annotated[
        list[str] | None,
        typer.Argument(help="cncf, awesome-selfhosted, wikidata, github, catalogs (default: all)"),
    ] = None,
    state: StateOption = DEFAULT_STATE,
    kb: KbOption = Path("kb"),
) -> None:
    """Collect candidates from the free sources into the state DB ($0, no LLM)."""
    from kbingest.fetch.client import Fetcher
    from kbingest.harvest import CATALOGS, HOST_INTERVALS, SOURCES, harvesters_for
    from kbingest.state import connect

    wanted = sources or [*SOURCES, CATALOGS]
    unknown = [s for s in wanted if s not in SOURCES and s != CATALOGS]
    if unknown:
        typer.echo(f"unknown source(s): {', '.join(unknown)}", err=True)
        raise typer.Exit(code=2)
    con = connect(state)
    failed = False
    with Fetcher(con, host_intervals=HOST_INTERVALS) as fetcher:
        for harvester in harvesters_for(wanted, fetcher, kb):
            try:
                typer.echo(f"{harvester.source}: {harvester.run(con)} items")
            except Exception as exc:  # one failed source must not stop the others
                typer.echo(f"{harvester.source}: failed: {type(exc).__name__}: {exc}", err=True)
                failed = True
    con.close()
    if failed:
        raise typer.Exit(code=1)


@ingest_app.command("score")
def ingest_score(state: StateOption = DEFAULT_STATE, kb: KbOption = Path("kb")) -> None:
    """Merge mentions into candidates and compute importance (docs/04 §4.3)."""
    from kbingest.candidates.score import rebuild_candidates
    from kbingest.state import connect

    con = connect(state)
    n = rebuild_candidates(con, kb)
    con.close()
    typer.echo(f"{n} candidates")


@ingest_app.command("report")
def ingest_report(
    state: StateOption = DEFAULT_STATE,
    kb: KbOption = Path("kb"),
    out: Annotated[Path | None, typer.Option("--out", help="Also write the report here.")] = None,
    top: Annotated[int, typer.Option(help="Rows in the top-candidates table.")] = 20,
) -> None:
    """Candidate counts and score distribution per category, and catalog coverage."""
    from kbingest.report import render
    from kbingest.state import connect

    con = connect(state)
    text = render(con, kb, top)
    con.close()
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8", newline="\n")
    typer.echo(text)


@ingest_app.command("prices")
def ingest_prices(state: StateOption = DEFAULT_STATE) -> None:
    """Check models.yaml against Google's live pricing page (D32). LLM spending stays blocked
    unless the latest check for a model passed within the last hour. Exit 1 on any failure."""
    from kbingest.fetch.client import Fetcher
    from kbingest.llm.config import load_models
    from kbingest.llm.pricing import check_prices
    from kbingest.state import connect

    con = connect(state)
    with Fetcher(con) as fetcher:
        results = check_prices(con, fetcher, load_models())
    con.close()
    for r in results:
        live = r.live.model_dump() if r.live else "-"
        typer.echo(f"{r.model}: {'ok' if r.ok else 'BLOCKED'} live={live} {r.error or ''}".rstrip())
    if not all(r.ok for r in results):
        raise typer.Exit(code=1)


@ingest_app.command("llm-check")
def ingest_llm_check(state: StateOption = DEFAULT_STATE) -> None:
    """Verify the LLM setup: settings present, live prices, then two tiny paid calls (< $0.001)
    through the ledger. Prints names and numbers only, never key values."""
    import os

    from kbingest.fetch.client import Fetcher
    from kbingest.llm.check import run_llm_check
    from kbingest.llm.client import GeminiBackend, LLMClient
    from kbingest.llm.config import load_models
    from kbingest.llm.ledger import Ledger, LedgerError
    from kbingest.llm.pricing import check_prices
    from kbingest.state import connect

    for name in ("GEMINI_API_KEY", "KB_LLM_MONTHLY_BUDGET_USD", "KB_LLM_SPLIT",
                 "KB_INGEST_CONTACT", "GITHUB_TOKEN"):  # fmt: skip
        typer.echo(f"{name}: {'set' if os.environ.get(name) else 'missing'}")
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        typer.echo("GEMINI_API_KEY is missing (put it in .env)", err=True)
        raise typer.Exit(code=2)
    con = connect(state)
    try:
        ledger = Ledger.from_env(con)
    except LedgerError as exc:
        typer.echo(f"budget settings: {exc}", err=True)
        raise typer.Exit(code=2) from None
    typer.echo(
        f"budget ${ledger.budget:g}/month; split {ledger.split}; spent ${ledger.spent():.6f}"
    )
    models = load_models()
    model = models.tasks["triage"].model
    with Fetcher(con) as fetcher:
        prices = check_prices(con, fetcher, models)
    for p in prices:
        typer.echo(f"price check {p.model}: {'ok' if p.ok else 'BLOCKED: ' + str(p.error)}")
    if not all(p.ok for p in prices):
        raise typer.Exit(code=1)
    client = LLMClient(GeminiBackend(key), ledger, con, {m: models.price(m) for m in models.models})
    reports = run_llm_check(client, model)
    for r in reports:
        typer.echo(r.line())
    typer.echo(f"spent this month: ${ledger.spent():.6f}")
    con.close()
    if any(r.error or not r.within_worst_case for r in reports):
        raise typer.Exit(code=1)
