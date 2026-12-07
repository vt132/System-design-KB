"""Importance score and the candidates table (docs/04 §4.3, docs/10 M5-5).

    importance = 1.0·log10(1 + stars) + 1.5·recency + 1.5·source_count
               + 1.0·cncf_maturity + 0.5·age_bonus - penalties

- recency: 1 for activity (push or release) today, falling linearly to 0 at 18 months.
- cncf_maturity: graduated 1, incubating 0.6, sandbox 0.3.
- age_bonus: 1 when the repo is older than 12 months.
- penalties: archived 3, fork 2.
Agreement across sources (source_count) outweighs raw stars, which defends against hype and
bought stars. The weights are a starting point, to be tuned with real data.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from kbcore.loader import load_kb
from kbcore.models import Component
from kbcore.query import normalise_term
from kbingest.candidates.dedupe import MATURITY_RANK, Group, group_mentions, latest_mentions
from kbingest.harvest.base import github_repo, homepage_id

W_STARS, W_RECENCY, W_SOURCES, W_MATURITY, W_AGE = 1.0, 1.5, 1.5, 1.0, 0.5
PENALTY_ARCHIVED, PENALTY_FORK = 3.0, 2.0
STALE_DAYS, AGE_DAYS = 540, 365
MATURITY_VALUE = {"graduated": 1.0, "incubating": 0.6, "sandbox": 0.3}


def _date(value: str | None) -> dt.datetime | None:
    if not value:
        return None
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=dt.UTC)


@dataclass(frozen=True)
class Signals:
    stars: int | None
    last_activity: dt.datetime | None
    created: dt.datetime | None
    source_count: int
    maturity: str | None
    archived: bool
    fork: bool


def signals(g: Group) -> Signals:
    def dates(attr: str) -> list[dt.datetime]:
        return [d for m in g.mentions if (d := _date(getattr(m, attr)))]

    stars = [m.stars for m in g.mentions if m.stars is not None]
    active = dates("pushed_at") + dates("last_release")
    created = dates("created_at")
    maturities = [m.maturity for m in g.mentions if m.maturity in MATURITY_RANK]
    return Signals(
        stars=max(stars) if stars else None,
        last_activity=max(active) if active else None,
        created=min(created) if created else None,
        source_count=len(g.sources),
        maturity=max(maturities, key=MATURITY_RANK.__getitem__) if maturities else None,
        archived=any(m.archived for m in g.mentions),
        fork=any(m.fork for m in g.mentions),
    )


def importance(s: Signals, now: dt.datetime) -> float:
    score = W_STARS * math.log10(1 + s.stars) if s.stars else 0.0
    if s.last_activity:
        days = (now - s.last_activity).days
        score += W_RECENCY * min(1.0, max(0.0, 1 - days / STALE_DAYS))
    score += W_SOURCES * s.source_count
    score += W_MATURITY * MATURITY_VALUE.get(s.maturity or "", 0.0)
    if s.created and (now - s.created).days > AGE_DAYS:
        score += W_AGE
    if s.archived:
        score -= PENALTY_ARCHIVED
    if s.fork:
        score -= PENALTY_FORK
    return round(score, 3)


def kb_identities(kb_root: Path) -> dict[str, str]:
    """Identity keys of existing component entries -> entry id (repo, homepage, names)."""
    out: dict[str, str] = {}
    for d in load_kb(kb_root).documents:
        e = d.entry
        if not isinstance(e, Component):
            continue
        if repo := github_repo(e.links.get("repo")):
            out["gh:" + repo.removeprefix("https://github.com/")] = e.id
        if home := homepage_id(e.links.get("homepage")):
            out["web:" + home] = e.id
        for name in (e.id, *e.aliases):
            out["name:" + normalise_term(name)] = e.id
    return out


def match_kb(g: Group, kb: dict[str, str]) -> str | None:
    keys = []
    for m in g.mentions:
        if m.repo_url:
            keys.append("gh:" + m.repo_url.removeprefix("https://github.com/"))
        if h := homepage_id(m.homepage):
            keys.append("web:" + h)
    keys += ["name:" + normalise_term(m.name) for m in g.mentions]
    return next((kb[k] for k in keys if k in kb), None)


def rebuild_candidates(
    con: sqlite3.Connection, kb_root: Path | None = None, now: dt.datetime | None = None
) -> int:
    """Recompute the candidates table from the latest mentions; returns the candidate count."""
    now = now or dt.datetime.now(dt.UTC)
    kb = kb_identities(kb_root) if kb_root else {}
    groups = group_mentions(latest_mentions(con))
    stamp = now.isoformat(timespec="seconds")
    rows = []
    for g in groups:
        s = signals(g)
        categories = sorted({m.category_hint for m in g.mentions if m.category_hint})
        rows.append(
            (
                g.key,
                g.name,
                g.most_common("repo_url"),
                g.most_common("homepage"),
                g.most_common("wikidata_qid"),
                json.dumps(g.sources),
                s.source_count,
                json.dumps(categories, ensure_ascii=False),
                g.most_common("kb_category"),
                s.stars,
                importance(s, now),
                match_kb(g, kb),
                stamp,
            )
        )
    con.execute("BEGIN")
    con.execute("DELETE FROM candidates")
    con.executemany("INSERT INTO candidates VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    con.execute("COMMIT")
    return len(rows)
