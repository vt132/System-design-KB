"""L4 identity checks for new stub drafts (docs/08 §8.3 L4, docs/10 M6-4).

- Lookalikes (T3): a name very close to, or equal to, the name of an existing entry or a more
  important candidate with a different repo; the same repo name under another owner; a README
  nearly identical to theirs.
- Evidence: at least two independent sources (not required of well-known projects), and older
  than 12 months unless an established registry (CNCF landscape or Wikidata) lists it.
Anomaly rules for *changes* (licence or maintenance flips, link-domain changes, diff size,
source-count spikes) apply to updates of existing entries (M7) and to M6-5 risk classes.
Every finding is a reason to quarantine.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Iterable
from dataclasses import dataclass

from rapidfuzz import fuzz
from rapidfuzz.distance import Levenshtein

from kbcore.query import normalise_term
from kbingest.harvest.base import github_repo

SIMILAR_NAME = 88.0  # rapidfuzz ratio, 0-100, for names of LONG_NAME_CHARS or more
LONG_NAME_CHARS = 8  # shorter names: one edit (redis -> redls) is already a lookalike
SIMILAR_README = 90.0
README_COMPARE_CHARS = 1500
MIN_README_CHARS = 200  # shorter READMEs are too generic to compare
MIN_NAME_CHARS = 4
MIN_AGE_DAYS = 365
ESTABLISHED_SOURCES = frozenset({"cncf", "wikidata"})
# Well-known projects may have a single source (maintainer, 2026-12-23). Both are required: stars
# can be bought and repos renamed, but years of history are harder to fake.
WELL_KNOWN_STARS = 25_000
WELL_KNOWN_DAYS = 5 * 365


def repo_path(url: str | None) -> str | None:
    """`owner/name` of a GitHub repo, lowercased."""
    repo = github_repo(url)
    return repo.removeprefix("https://github.com/") if repo else None


@dataclass(frozen=True)
class Reference:
    """Something a new candidate must not imitate: a KB entry or a more important candidate."""

    label: str  # e.g. "KB entry redis", "candidate gh:nginx/nginx"
    names: tuple[str, ...]  # normalised
    repo: str | None  # owner/name
    readme: str | None = None


def lookalikes(
    name: str, repo_url: str | None, readme: str | None, references: Iterable[Reference]
) -> list[str]:
    norm = normalise_term(name)
    repo = repo_path(repo_url)
    found: list[str] = []
    for ref in references:
        if repo and ref.repo == repo:
            continue  # the same project
        for other in ref.names:
            if other == norm and len(norm) >= MIN_NAME_CHARS:
                found.append(f"same name as {ref.label}, but a different repo")
                break
            if _close(norm, other):
                found.append(f"name {name!r} resembles {ref.label}")
                break
        # Copying a repo name only imitates a project when that name *is* the project's name:
        # evil/redis imitates redis/redis, but sync-in/server does not imitate mariadb/server.
        if repo and ref.repo:
            name = repo.split("/")[1]
            if name == ref.repo.split("/")[1] and normalise_term(name) in ref.names:
                found.append(f"same repo name as {ref.label} under another owner ({repo})")
        if (
            readme
            and ref.readme
            and min(len(readme), len(ref.readme)) >= MIN_README_CHARS
            and fuzz.ratio(
                readme[:README_COMPARE_CHARS],
                ref.readme[:README_COMPARE_CHARS],
                score_cutoff=SIMILAR_README,
            )
        ):
            found.append(f"README nearly identical to {ref.label}")
    return list(dict.fromkeys(found))


def _close(a: str, b: str) -> bool:
    """One edit apart (typosquats of short names score low on ratio), or very similar."""
    if min(len(a), len(b)) < MIN_NAME_CHARS:
        return False
    if Levenshtein.distance(a, b) <= 1:
        return True
    return min(len(a), len(b)) >= LONG_NAME_CHARS and fuzz.ratio(a, b) >= SIMILAR_NAME


def well_known(stars: int | None, created: dt.datetime | None, now: dt.datetime) -> bool:
    if stars is None or created is None:
        return False
    return stars >= WELL_KNOWN_STARS and (now - created).days >= WELL_KNOWN_DAYS


def slug_only_name(name: str, sources: Iterable[str], texts: Iterable[str]) -> str | None:
    """GitHub names are repo slugs (prisma/orm -> "orm"). With no other source for the name, the
    generated text must open with it; otherwise the entry would be filed under a wrong name."""
    if set(sources) != {"github"}:
        return None
    wanted = re.sub(r"[^a-z0-9]", "", name.lower())
    if any(re.sub(r"[^a-z0-9]", "", t.lower()).startswith(wanted) for t in texts):
        return None
    return f"name {name!r} is only a repo name; the text calls it something else"


def evidence(
    sources: Iterable[str],
    created: dt.datetime | None,
    now: dt.datetime,
    stars: int | None = None,
) -> list[str]:
    distinct = sorted(set(sources))
    established = bool(ESTABLISHED_SOURCES & set(distinct))
    found = []
    if len(distinct) < 2 and not well_known(stars, created, now):
        found.append(f"only one source ({', '.join(distinct) or 'none'})")
    if created is not None and (now - created).days < MIN_AGE_DAYS and not established:
        found.append(
            f"younger than 12 months (created {created.date().isoformat()}) "
            "and not listed by CNCF or Wikidata"
        )
    return found
