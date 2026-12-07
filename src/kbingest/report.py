"""`kb ingest report`: what the free sources produced (docs/10 M5-6). Markdown for people."""

from __future__ import annotations

import json
import sqlite3
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from kbingest.harvest.catalogs import grounding_report


def _quantiles(values: list[float]) -> str:
    if not values:
        return "-"
    if len(values) < 4:
        return " / ".join(f"{v:.1f}" for v in sorted(values))
    q = statistics.quantiles(values, n=4)
    return f"p25 {q[0]:.1f} · median {q[1]:.1f} · p75 {q[2]:.1f} · max {max(values):.1f}"


def render(con: sqlite3.Connection, kb_root: Path | None = None, top: int = 20) -> str:
    out = ["# Ingestion report", ""]

    runs = con.execute(
        "SELECT source, status, mentions, finished_at, error FROM harvest_runs h "
        "WHERE id = (SELECT max(id) FROM harvest_runs WHERE source = h.source) ORDER BY source"
    ).fetchall()
    out += [
        "## Latest harvest per source",
        "",
        "| Source | Status | Items | Finished |",
        "|---|---|---:|---|",
    ]
    for source, status, mentions, finished, error in runs:
        note = f" ({error[:60]})" if error else ""
        out.append(f"| {source} | {status}{note} | {mentions} | {finished or '-'} |")

    cands = con.execute(
        "SELECT key, name, sources, source_count, categories, kb_category, stars, importance, "
        "in_kb FROM candidates ORDER BY importance DESC, key"
    ).fetchall()
    scores = [float(c[7]) for c in cands]
    in_kb = [c for c in cands if c[8]]
    by_count = Counter(int(c[3]) for c in cands)
    out += [
        "",
        "## Candidates",
        "",
        f"- **{len(cands)}** candidates after duplicate removal; {len(in_kb)} already in the KB.",
        f"- Importance: {_quantiles(scores)}.",
        "- Sources agreeing per candidate: "
        + ", ".join(f"{n} source{'s' if n > 1 else ''}: {by_count[n]}" for n in sorted(by_count)),
    ]
    per_source = Counter(s for c in cands for s in json.loads(c[2]))
    out += [
        "- Candidates per source: " + ", ".join(f"{s} {n}" for s, n in sorted(per_source.items()))
    ]

    groups: dict[str, list[float]] = defaultdict(list)
    for c in cands:
        groups[c[5] or "(no taxonomy hint)"].append(float(c[7]))
    out += ["", "## By taxonomy category (hint from the source query)", "",
            "| Category | Candidates | Importance |", "|---|---:|---|"]  # fmt: skip
    for cat, vals in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        out.append(f"| {cat} | {len(vals)} | {_quantiles(vals)} |")

    hints: Counter[str] = Counter()
    for c in cands:
        for h in json.loads(c[4]):
            hints[h] += 1
    out += [
        "",
        "## Most common source categories",
        "",
        "| Source category | Candidates |",
        "|---|---:|",
    ]
    out += [f"| {h} | {n} |" for h, n in hints.most_common(top)]

    out += ["", f"## Top {top} candidates not yet in the KB", "",
            "| Key | Name | Sources | Stars | Importance |", "|---|---|---|---:|---:|"]  # fmt: skip
    for c in [c for c in cands if not c[8]][:top]:
        stars = c[6] if c[6] is not None else "-"
        out.append(f"| {c[0]} | {c[1]} | {', '.join(json.loads(c[2]))} | {stars} | {c[7]:.2f} |")

    if kb_root is not None:
        coverage = grounding_report(con, kb_root)
        if coverage:
            header = (
                "| Catalog | Items | With a concept | Coverage | Stale groundings | Unchecked |"
            )
            out += [
                "",
                "## Anchor-catalog coverage (D31)",
                "",
                header,
                "|---|---:|---:|---:|---|---:|",
            ]
            for r in coverage:
                stale = ", ".join(f"{cid} → {item}" for cid, item in r.stale) or "-"
                out.append(
                    f"| {r.catalog} | {r.items} | {r.matched} | {r.coverage:.0%} | {stale} "
                    f"| {r.unchecked} |"
                )
            out += ["", "Items with no concept (first 15 per catalog; candidates for review):", ""]
            for r in coverage:
                if r.unmatched:
                    shown = ", ".join(r.unmatched[:15])
                    more = f" (+{len(r.unmatched) - 15} more)" if len(r.unmatched) > 15 else ""
                    out.append(f"- **{r.catalog}:** {shown}{more}")
    return "\n".join(out) + "\n"
