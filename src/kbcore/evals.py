"""Retrieval evals over evals/queries.yaml: Recall@5, MRR and nDCG by type and split (docs/09, D26).

Each golden query is answered the way an agent would use the tools for that query type:
- keyword, scenario: `search(query)`;
- alias: `tag(query)` first, then `search(query)`;
- constraint: `search(query)` with the query's filters, then the rest of `match(...)`.
Hits are merged in that order, without duplicates.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from kbcore.query import KbIndex
from kbcore.validate.evals_check import GoldenQuery, load_queries

__all__ = [
    "DEFAULT_TOLERANCE",
    "EvalReport",
    "K",
    "QueryOutcome",
    "Scores",
    "check_gate",
    "rank_for",
    "run_evals",
]

K = 5  # Recall@K, nDCG@K
DEPTH = 10  # results kept per query (for MRR)
DEFAULT_TOLERANCE = 3.0  # D26: fail on a Recall@5 drop of more than 3 percentage points


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True)


class QueryOutcome(_Model):
    id: str
    type: str
    split: str
    hit: bool  # an expected id is in the top K
    rank: int | None  # 1-based rank of the first expected id within DEPTH
    ndcg: float
    unwanted: list[str]  # expect_none_of ids found in the top K
    top: list[str]


class Scores(_Model):
    queries: int
    recall_at_5: float  # percent
    mrr: float
    ndcg_at_5: float
    unwanted_in_top_5: int


class EvalReport(_Model):
    build_id: str
    k: int
    overall: Scores
    by_split: dict[str, Scores]
    by_type: dict[str, dict[str, Scores]]  # type -> split ("all", "dev", "holdout") -> scores
    queries: list[QueryOutcome]


def _merge(*lists: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(i for lst in lists for i in lst))[:DEPTH]


def rank_for(index: KbIndex, q: GoldenQuery) -> list[str]:
    """The ranked ids an agent would see for this query (see the module docstring)."""
    if q.type == "alias":
        tag = index.tag(q.query)
        first = [tag.entry.id] if tag.entry else []
        return _merge(first, (h.entry.id for h in index.search(q.query, limit=DEPTH).hits))
    if q.type == "constraint" and q.filters:
        f = q.filters
        found = index.search(q.query, category=f.category, facets=f.facets, limit=DEPTH)
        matched = index.match(f.category, must=f.facets, limit=DEPTH)
        return _merge((h.entry.id for h in found.hits), (c.entry.id for c in matched.candidates))
    return [h.entry.id for h in index.search(q.query, limit=DEPTH).hits]


def _ndcg(ranked: list[str], relevant: set[str]) -> float:
    dcg = sum(1 / math.log2(i + 2) for i, r in enumerate(ranked[:K]) if r in relevant)
    ideal = sum(1 / math.log2(i + 2) for i in range(min(len(relevant), K)))
    return dcg / ideal if ideal else 0.0


def score_query(q: GoldenQuery, ranked: list[str]) -> QueryOutcome:
    expected = set(q.expect_any_of)
    rank = next((i + 1 for i, r in enumerate(ranked) if r in expected), None)
    return QueryOutcome(
        id=q.id,
        type=q.type,
        split=q.split,
        hit=rank is not None and rank <= K,
        rank=rank,
        ndcg=round(_ndcg(ranked, expected), 4),
        unwanted=[r for r in ranked[:K] if r in set(q.expect_none_of)],
        top=ranked[:K],
    )


def _aggregate(outcomes: list[QueryOutcome]) -> Scores:
    n = len(outcomes)
    if not n:
        return Scores(queries=0, recall_at_5=0.0, mrr=0.0, ndcg_at_5=0.0, unwanted_in_top_5=0)
    return Scores(
        queries=n,
        recall_at_5=round(100 * sum(o.hit for o in outcomes) / n, 2),
        mrr=round(sum(1 / o.rank for o in outcomes if o.rank) / n, 4),
        ndcg_at_5=round(sum(o.ndcg for o in outcomes) / n, 4),
        unwanted_in_top_5=sum(len(o.unwanted) for o in outcomes),
    )


def run_evals(index: KbIndex, queries_path: Path) -> EvalReport:
    outcomes = [score_query(q, rank_for(index, q)) for q in load_queries(queries_path).queries]
    by_split: dict[str, list[QueryOutcome]] = defaultdict(list)
    by_type: dict[str, dict[str, list[QueryOutcome]]] = defaultdict(lambda: defaultdict(list))
    for o in outcomes:
        by_split[o.split].append(o)
        by_type[o.type]["all"].append(o)
        by_type[o.type][o.split].append(o)
    return EvalReport(
        build_id=index.build_id,
        k=K,
        overall=_aggregate(outcomes),
        by_split={s: _aggregate(v) for s, v in sorted(by_split.items())},
        by_type={
            t: {s: _aggregate(v) for s, v in sorted(splits.items())}
            for t, splits in sorted(by_type.items())
        },
        queries=outcomes,
    )


def write_report(report: EvalReport, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def check_gate(
    report: EvalReport, baseline_path: Path, tolerance: float = DEFAULT_TOLERANCE
) -> tuple[bool, str]:
    """(passed, message): fail when overall Recall@5 is more than `tolerance` points below the
    baseline's (D26). The baseline is a committed metrics file from the last accepted build."""
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    before = float(baseline["overall"]["recall_at_5"])
    now = report.overall.recall_at_5
    drop = round(before - now, 2)
    msg = f"Recall@5 {now:.2f} vs. baseline {before:.2f} (tolerance {tolerance:g} points)"
    if drop > tolerance:
        lost = [
            q["id"]
            for q in baseline.get("queries", [])
            if q.get("hit") and not next((o.hit for o in report.queries if o.id == q["id"]), False)
        ]
        detail = f"; lost: {', '.join(lost)}" if lost else ""
        return False, f"FAIL: {msg}{detail}"
    return True, f"ok: {msg}"
