"""Licence ids: normalisation, comparison and OSI approval (L3 grounding and stub facets).

Rule: never state a licence more precisely, or more permissively, than the sources do.
- `GPL-3.0` and friends don't say "only" or "or later" (GitHub reports both cases that way), so
  they stay ambiguous unless another source gives the exact variant.
- Values the vocabulary doesn't know are reported, never dropped: "Apache-2.0 + Commons-Clause"
  without its second half reads as plain Apache-2.0.
- Only Wikidata's "unknown value" URLs are discarded: they carry no information.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable
from dataclasses import dataclass

_PLUS = re.compile(r"^((?:A|L)?GPL-\d\.\d)\+$")
_GNU = re.compile(r"^((?:A|L)?GPL-\d\.\d)(-only|-or-later)?$")
RESTRICTIONS = frozenset({"Commons-Clause"})  # riders that take away open-source freedoms
OSI_APPROVED = frozenset(
    {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "0BSD", "ISC", "Zlib", "Unlicense",
     "MPL-2.0", "EPL-2.0", "EUPL-1.2", "PostgreSQL",
     "LGPL-2.1", "LGPL-3.0", "GPL-2.0", "GPL-3.0", "AGPL-3.0"}
)  # fmt: skip


def family(licence: str) -> str:
    """`GPL-3.0-only` and `GPL-3.0-or-later` -> `GPL-3.0`; anything else is unchanged."""
    m = _GNU.match(licence)
    return m.group(1) if m else licence


def normalise(values: Iterable[str]) -> set[str]:
    """Licence ids from raw values (`;`-separated lists are split). An ambiguous GNU id is
    replaced by the exact variant when exactly one is stated alongside it."""
    out = set()
    for raw in values:
        for part in str(raw).split(";"):
            v = part.strip().lstrip("⊘").strip()
            if not v or "://" in v:
                continue
            if v.lower() == "proprietary":
                v = "proprietary"
            out.add(_PLUS.sub(r"\1-or-later", v))
    for v in list(out):
        exact = {x for x in out if x != v and family(x) == v}
        if family(v) == v and len(exact) == 1:
            out.discard(v)
    return out


def any_osi(licences: Iterable[str]) -> bool:
    found = normalise(licences)
    return not (found & RESTRICTIONS) and any(family(x) in OSI_APPROVED for x in found)


@dataclass(frozen=True)
class LicenceFacet:
    values: list[str]  # for the facet; empty unless *every* stated licence fits the vocabulary
    ambiguous: list[str]  # GNU ids with no matching vocabulary value: left out, with a note
    unknown: list[str]  # anything else the vocabulary lacks: needs a person


def licence_facet(licences: Iterable[str], vocabulary: Collection[str]) -> LicenceFacet:
    stated = sorted(normalise(licences))
    missing = [x for x in stated if x not in vocabulary]
    return LicenceFacet(
        values=[] if missing else stated,
        ambiguous=[x for x in missing if _GNU.match(x)],
        unknown=[x for x in missing if not _GNU.match(x)],
    )
