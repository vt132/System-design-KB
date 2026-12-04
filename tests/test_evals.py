"""Retrieval evals and the D26 CI gate (docs/09, docs/10 M3-7)."""

import json
from pathlib import Path

from typer.testing import CliRunner

from kbcli.main import app
from kbcore.evals import check_gate, run_evals, score_query, write_report
from kbcore.query import KbIndex
from kbcore.validate.evals_check import GoldenQuery
from tests.conftest import Editor

runner = CliRunner()


def _q(**kw: object) -> GoldenQuery:
    base: dict[str, object] = {"id": "q", "type": "keyword", "split": "dev", "query": "x"}
    return GoldenQuery.model_validate(base | kw)


def test_score_query_metrics() -> None:
    q = _q(expect_any_of=["b", "z"], expect_none_of=["a"])
    out = score_query(q, ["a", "b", "c"])
    assert (out.hit, out.rank, out.unwanted) == (True, 2, ["a"])
    # DCG = 1/log2(3) = 0.6309 (hit at rank 2); ideal DCG with 2 relevant = 1 + 0.6309
    assert out.ndcg == 0.3869
    late = score_query(_q(expect_any_of=["f"]), ["a", "b", "c", "d", "e", "f"])
    assert (late.hit, late.rank) == (False, 6), "rank 6 counts for MRR but not Recall@5"
    assert score_query(_q(expect_any_of=["x"]), []).rank is None


def test_run_evals_on_mini_kb(mini_index: KbIndex, mini_evals: Path) -> None:
    report = run_evals(mini_index, mini_evals)
    assert report.build_id == mini_index.build_id
    assert report.overall.queries == 2
    assert report.overall.recall_at_5 == 100.0
    assert report.overall.mrr == 1.0
    assert set(report.by_split) == {"dev", "holdout"}
    assert report.by_type["constraint"]["holdout"].queries == 1
    q2 = next(q for q in report.queries if q.id == "q2")
    assert q2.top == ["cachey"], "storey fails the hard facet filter"
    assert q2.unwanted == []


def _write_baseline(mini_index: KbIndex, mini_evals: Path, tmp_path: Path) -> Path:
    path = tmp_path / "baseline.json"
    write_report(run_evals(mini_index, mini_evals), path)
    return path


def test_gate_passes_within_tolerance(
    mini_index: KbIndex, mini_evals: Path, tmp_path: Path
) -> None:
    baseline = _write_baseline(mini_index, mini_evals, tmp_path)
    data = json.loads(baseline.read_text(encoding="utf-8"))
    data["overall"]["recall_at_5"] = 102.0  # pretend we were 2 points better before
    baseline.write_text(json.dumps(data), encoding="utf-8")
    passed, message = check_gate(run_evals(mini_index, mini_evals), baseline)
    assert passed, message


def test_gate_fails_on_deliberate_regression(
    mini_kb: Path, mini_evals: Path, tmp_path: Path, edit: Editor
) -> None:
    """M3-7 exit check: breaking retrieval for one golden query fails `kb eval`."""
    out = tmp_path / "out"
    baseline = tmp_path / "baseline.json"
    build = ["build", "--kb", str(mini_kb), "--out", str(out), "--evals", str(tmp_path / "x.yaml")]
    args = ["eval", "--index", str(out / "kb.sqlite"), "--queries", str(mini_evals)]
    args += ["--out", str(tmp_path / "metrics.json"), "--baseline", str(baseline)]

    assert runner.invoke(app, build).exit_code == 0
    first = runner.invoke(app, [*args, "--write-baseline"])
    assert first.exit_code == 0, first.output
    assert baseline.is_file()
    same = runner.invoke(app, args)
    assert same.exit_code == 0, same.output
    assert "ok: Recall@5 100.00" in same.output

    # the regression: cachey loses the facet that golden query q2 filters on
    edit("components/data/kv/cachey.md", "persistence: [snapshot]", "persistence: [none]")
    assert runner.invoke(app, build).exit_code == 0
    worse = runner.invoke(app, args)
    assert worse.exit_code == 1, worse.output
    assert "FAIL: Recall@5 50.00 vs. baseline 100.00" in worse.output
    assert "lost: q2" in worse.output
    metrics = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["overall"]["recall_at_5"] == 50.0


def test_eval_cli_without_index_or_baseline(
    tmp_path: Path, mini_kb: Path, mini_evals: Path
) -> None:
    missing = runner.invoke(app, ["eval", "--index", str(tmp_path / "nope.sqlite")])
    assert missing.exit_code == 2
    assert "run `kb build` first" in missing.output
    out = tmp_path / "out"
    built = runner.invoke(
        app, ["build", "--kb", str(mini_kb), "--out", str(out), "--evals", str(mini_evals)]
    )
    assert built.exit_code == 0, built.output
    args = ["eval", "--index", str(out / "kb.sqlite"), "--queries", str(mini_evals)]
    args += ["--out", str(tmp_path / "m.json"), "--baseline", str(tmp_path / "none.json")]
    no_base = runner.invoke(app, args)
    assert no_base.exit_code == 0, no_base.output
    assert "gate skipped" in no_base.output
