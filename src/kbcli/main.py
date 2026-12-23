"""Entry point for the `kb` command.

Subcommands: version, validate, build, eval, serve, keygen, ingest (harvest, score, report, prices,
llm-check, triage, collect, licences, reprocess,
drafts).
"""

import dataclasses
import os
import re
from pathlib import Path
from typing import Annotated, Any

import typer

from kbcli.dotenv import DotenvError, load_dotenv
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
    try:
        load_dotenv()
    except DotenvError as exc:  # most commands don't need it
        typer.echo(f"warning: {exc}", err=True)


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
    triage = models.tasks["triage"]
    with Fetcher(con) as fetcher:
        prices = check_prices(con, fetcher, models)
    for p in prices:
        typer.echo(f"price check {p.model}: {'ok' if p.ok else 'BLOCKED: ' + str(p.error)}")
    if not all(p.ok for p in prices):
        raise typer.Exit(code=1)
    client = LLMClient(GeminiBackend(key), ledger, con, {m: models.price(m) for m in models.models})
    reports = run_llm_check(client, triage)
    for r in reports:
        typer.echo(r.line())
    typer.echo(f"spent this month: ${ledger.spent():.6f}")
    con.close()
    if any(r.problems for r in reports):
        raise typer.Exit(code=1)


def _llm(state: Path, need_key: bool) -> tuple[Any, Any, Any, Any]:
    """(connection, models, ledger, client) for LLM commands; exits 2 on a settings problem."""
    from kbingest.llm.client import GeminiBackend, LLMClient
    from kbingest.llm.config import load_models
    from kbingest.llm.ledger import Ledger, LedgerError
    from kbingest.state import connect

    key = os.environ.get("GEMINI_API_KEY", "")
    if need_key and not key:
        typer.echo("GEMINI_API_KEY is missing (put it in .env)", err=True)
        raise typer.Exit(code=2)
    con = connect(state)
    try:
        ledger = Ledger.from_env(con)
    except LedgerError as exc:
        typer.echo(f"budget settings: {exc}", err=True)
        raise typer.Exit(code=2) from None
    models = load_models()
    prices = {m: models.price(m) for m in models.models}
    client = LLMClient(GeminiBackend(key), ledger, con, prices) if key else None
    return con, models, ledger, client


@ingest_app.command("triage")
def ingest_triage(
    limit: Annotated[int, typer.Option(help="How many top candidates to send.")] = 50,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Gather and estimate the cost; send nothing.")
    ] = False,
    redo: Annotated[
        list[str] | None,
        typer.Option("--redo", help="Send exactly these candidate keys again (repeatable)."),
    ] = None,
    state: StateOption = DEFAULT_STATE,
    kb: KbOption = Path("kb"),
) -> None:
    """Send the top candidates to LLM triage as one Batch API job (docs/04 §4.4, M6-3).
    Collect the results later with `kb ingest collect`."""
    from kbcore.vocab import load_vocab
    from kbingest.fetch.client import Fetcher
    from kbingest.harvest import HOST_INTERVALS
    from kbingest.llm.batch import (
        GeminiBatchBackend,
        SubmissionUnknown,
        estimate_batch,
        submit_batch,
    )
    from kbingest.llm.client import NotAccepted, estimate_input_tokens
    from kbingest.llm.ledger import BudgetExceeded
    from kbingest.llm.pricing import PriceCheckRequired
    from kbingest.llm.prompts import load_prompt
    from kbingest.llm.schemas import TriageOutput
    from kbingest.llm.workers.triage import (
        build_items,
        load_candidate,
        prompt_context,
        select_candidates,
    )

    con, models, ledger, client = _llm(state, need_key=not dry_run)
    config, prompt = models.tasks["triage"], load_prompt("triage")
    if redo:
        found = {key: load_candidate(con, key) for key in redo}
        unknown = [key for key, c in found.items() if c is None]
        if unknown:
            typer.echo(f"unknown candidate key(s): {', '.join(unknown)}", err=True)
            raise typer.Exit(code=2)
        candidates = [c for c in found.values() if c is not None]
    else:
        candidates = select_candidates(con, limit, prompt.version)
    if not candidates:
        typer.echo("no candidates left to triage with this prompt version")
        return
    ctx = prompt_context(kb, load_vocab(kb))
    with Fetcher(con, host_intervals=HOST_INTERVALS) as fetcher:
        items, unread = build_items(fetcher, con, ctx, candidates)
    if unread:
        typer.echo(
            f"{len(unread)} candidate(s) left for a later run, their README could not be read: "
            f"{', '.join(unread[:5])}{', ...' if len(unread) > 5 else ''}",
            err=True,
        )
    if not items:
        typer.echo("nothing to send", err=True)
        raise typer.Exit(code=1)
    price = models.price(config.model)
    _, worst = estimate_batch(price, config, prompt, items)
    typical = sum(
        price.cost(estimate_input_tokens(prompt.system, prompt.render(**i.values)), 250, batch=True)
        for i in items
    )
    flagged = sum(1 for i in items if i.suspicious)
    headroom = ledger.limit(config.queue) - ledger.spent(config.queue)
    typer.echo(
        f"{len(items)} candidates ({flagged} with flagged source text, "
        f"{sum(not i.source_text for i in items)} without a README), "
        f"prompt {prompt.version}, model {config.model} (batch)\n"
        f"expected cost ~${typical:.4f}; ledger reserves up to ${worst:.4f}; "
        f"{config.queue} queue headroom ${headroom:.4f} this month"
    )
    if dry_run:
        return
    try:
        batch_id = submit_batch(
            client,
            GeminiBatchBackend(os.environ["GEMINI_API_KEY"]),
            task="triage",
            config=config,
            prompt=prompt,
            items=items,
            schema=TriageOutput,
        )
    except (BudgetExceeded, PriceCheckRequired, NotAccepted) as exc:
        typer.echo(f"not sent: {exc}", err=True)
        raise typer.Exit(code=1) from None
    except SubmissionUnknown as exc:
        typer.echo(f"{exc}. Run `kb ingest collect` to find out; don't send it again.", err=True)
        raise typer.Exit(code=1) from None
    typer.echo(f"submitted batch {batch_id}; run `kb ingest collect` later (results within 24 h)")


@ingest_app.command("collect")
def ingest_collect(state: StateOption = DEFAULT_STATE, kb: KbOption = Path("kb")) -> None:
    """Collect finished triage batches: record and settle them, then build stub drafts.
    Batches whose submission was cut off are looked up at the provider first."""
    from collections import Counter

    from kbingest.llm.batch import GeminiBatchBackend, collect_batch, resolve_submission
    from kbingest.llm.schemas import TriageOutput
    from kbingest.llm.workers.triage import drafts_from_outcomes

    con, _, ledger, client = _llm(state, need_key=True)
    backend = GeminiBatchBackend(os.environ["GEMINI_API_KEY"])
    pending = con.execute(
        "SELECT id, state FROM llm_batches WHERE task = 'triage' "
        "AND state IN ('submitting', 'submitted') ORDER BY id"
    ).fetchall()
    if not pending:
        typer.echo("no triage batches waiting")
    for batch_id, batch_state in pending:
        if batch_state == "submitting":
            batch_state = resolve_submission(client, backend, batch_id)
            if batch_state == "failed":
                typer.echo(f"batch {batch_id}: never reached the provider; candidates freed")
                continue
            if batch_state == "submitting":
                typer.echo(f"batch {batch_id}: not listed by the provider yet; try again later")
                continue
        outcomes = collect_batch(client, backend, batch_id, TriageOutput)
        if outcomes is None:
            typer.echo(f"batch {batch_id}: still running")
            continue
        valid = [o for o in outcomes if o.output]
        in_scope = [o for o in valid if o.output and o.output.in_scope]
        drafts = drafts_from_outcomes(con, outcomes, kb)
        by_status = Counter(d.status for d in drafts)
        typer.echo(
            f"batch {batch_id}: {len(outcomes)} answers, {len(valid)} valid, "
            f"{len(in_scope)} in scope -> drafts {dict(by_status)}"
        )
    typer.echo(f"spent this month: ${ledger.spent():.6f}")


@ingest_app.command("drafts")
def ingest_drafts(
    state: StateOption = DEFAULT_STATE,
    out: Annotated[
        Path | None,
        typer.Option(
            "--out",
            help="Export as files: OUT/<status>/<path under kb/>, with OUT/<status>/_reasons.md.",
        ),
    ] = None,
    status: Annotated[
        list[str] | None,
        typer.Option(
            "--status",
            help="Only these statuses (repeatable): draft, quarantined, rejected. Default: all.",
        ),
    ] = None,
    show: Annotated[int, typer.Option(help="List this many drafts per status.")] = 10,
) -> None:
    """Stub drafts from triage, by status, with reasons; optionally export them for review."""
    import json as _json

    from kbingest.llm.workers.triage import STATUSES, ExportExists, export_drafts
    from kbingest.state import connect

    statuses = status or list(STATUSES)
    unknown = [s for s in statuses if s not in STATUSES]
    if unknown:
        typer.echo(f"unknown status: {', '.join(unknown)}", err=True)
        raise typer.Exit(code=2)
    con = connect(state)
    rows = con.execute("SELECT status, rel_path, reasons FROM drafts ORDER BY status, rel_path")
    grouped: dict[str, list[tuple[str, str]]] = {s: [] for s in statuses}
    for st, rel, reasons in rows:
        if st in grouped:
            grouped[st].append((rel, "; ".join(_json.loads(reasons))))
    for st, items in grouped.items():
        typer.echo(f"{st}: {len(items)}")
        for rel, why in items[:show]:
            typer.echo(f"  {rel}" + (f"  ({why})" if why else ""))
    if out is not None:
        try:
            counts = export_drafts(con, out, statuses)
        except ExportExists as exc:
            typer.echo(f"not exported: {exc}", err=True)
            raise typer.Exit(code=1) from None
        written = ", ".join(f"{n} {st}" for st, n in counts.items())
        typer.echo(f"wrote {written} under {out}/<status>/ (reasons in _reasons.md)")
    con.close()


def _rebuild(con: Any, ids: list[int], kb: Path) -> None:
    from collections import Counter

    from kbingest.llm.workers.triage import reprocess

    for batch_id in ids:
        valid, drafts = reprocess(con, batch_id, kb)
        counts = dict(Counter(d.status for d in drafts))
        typer.echo(f"batch {batch_id}: {valid} valid answers -> drafts {counts}")


@ingest_app.command("reprocess")
def ingest_reprocess(
    batch: Annotated[
        int | None, typer.Option("--batch", help="Batch id (default: every collected one).")
    ] = None,
    state: StateOption = DEFAULT_STATE,
    kb: KbOption = Path("kb"),
) -> None:
    """Re-check stored triage answers with the current rules and rebuild their drafts.
    No LLM call and no API key: use it after a schema or check fix."""
    from kbingest.llm.workers.triage import collected_batches
    from kbingest.state import connect

    con = connect(state)
    _rebuild(con, [batch] if batch is not None else collected_batches(con), kb)
    con.close()


@ingest_app.command("licences")
def ingest_licences(
    refresh: Annotated[
        bool, typer.Option("--refresh", help="Read every draft's files again, not only new ones.")
    ] = False,
    state: StateOption = DEFAULT_STATE,
    kb: KbOption = Path("kb"),
) -> None:
    """Read each draft's licence files from its own repository, then rebuild the drafts
    ($0, no LLM; needs GITHUB_TOKEN). A draft stays in quarantine until this has run."""
    from kbingest.checks import licence_files
    from kbingest.checks.identity import repo_path
    from kbingest.fetch.client import Fetcher
    from kbingest.llm.workers.triage import collected_batches
    from kbingest.state import connect

    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        typer.echo("GITHUB_TOKEN is missing (put it in .env)", err=True)
        raise typer.Exit(code=2)
    con = connect(state)
    rows = con.execute("SELECT c.repo_url FROM drafts d JOIN candidates c ON c.key = d.subject")
    repos = [r for (url,) in rows if (r := repo_path(url))]
    todo = [r for r in repos if refresh or licence_files.load(con, r) is None]
    with Fetcher(con) as fetcher:
        stored = licence_files.fetch(con, fetcher, token, todo)
    typer.echo(f"read the licence files of {stored} of {len(todo)} repositories")
    if stored < len(todo):
        typer.echo("the others are gone or GitHub had an error; run this again to retry them")
    _rebuild(con, collected_batches(con), kb)
    con.close()


@ingest_app.command("pr")
def ingest_pr(
    batch: Annotated[
        int | None, typer.Option("--batch", help="Batch id (needed if there are several).")
    ] = None,
    only: Annotated[
        list[str] | None,
        typer.Option("--only", help="Propose just this entry id (repeatable)."),
    ] = None,
    open_pr: Annotated[
        bool, typer.Option("--open", help="Really push a branch to GitHub and open the PR.")
    ] = False,
    repo: Annotated[
        str, typer.Option("--repo", envvar="GITHUB_REPOSITORY", help="owner/name of this KB.")
    ] = "",
    base: Annotated[str, typer.Option("--base", help="Branch the PR should merge into.")] = "main",
    state: StateOption = DEFAULT_STATE,
    kb: KbOption = Path("kb"),
) -> None:
    """Turn a triage batch's accepted drafts into one pull request (docs/08 L6, M6-5).
    Without --open it only shows the PR. Drafts are re-checked first; nothing is ever merged."""
    from kbingest import pr
    from kbingest.fetch.client import Fetcher, FetchError
    from kbingest.llm.workers.triage import collected_batches
    from kbingest.state import connect

    token = os.environ.get("KB_PR_TOKEN", "")
    if open_pr and not (token and repo):
        typer.echo("--open needs KB_PR_TOKEN and --repo (or GITHUB_REPOSITORY)", err=True)
        raise typer.Exit(code=2)
    con = connect(state)
    try:
        with Fetcher(con) as fetcher:
            github = pr.GitHub(fetcher, token, repo) if open_pr else None
            if github and (started := pr.unfinished(con, repo)) is not None:
                done = pr.finish(con, github, started)
                typer.echo(f"finished the PR of an interrupted run: {done.url}")
                typer.echo("nothing new was proposed; run the command again for that")
                return
            batches = collected_batches(con)
            if batch is None and len(batches) != 1:
                listed = ", ".join(map(str, batches)) or "none"
                typer.echo(f"choose a batch with --batch (collected: {listed})", err=True)
                raise typer.Exit(code=2)
            target = pr.check_base(github, kb, base) if github else None
            planned = pr.plan(con, kb, batches[0] if batch is None else batch, only or ())
            if github and target:
                done = pr.publish(con, github, target, planned)
                typer.echo(f"opened {done.url} ({planned.verdict.risk.label})")
            else:
                typer.echo(f"{planned.title}\n\n{planned.body}")
                typer.echo("nothing was sent; add --open to create this PR")
    except (pr.PublishError, FetchError, ValueError) as exc:
        typer.echo(f"no PR: {exc}", err=True)
        if repo and pr.unfinished(con, repo) is not None:
            typer.echo("the PR was started: run the command again to finish it", err=True)
        raise typer.Exit(code=1) from None
    finally:
        con.close()
