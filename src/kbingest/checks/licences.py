"""SPDX licence ids: normalisation and OSI approval (used by L3 grounding and stub facets).

- Deprecated SPDX ids are mapped to their current form (`GPL-3.0` -> `GPL-3.0-only`), so the same
  licence from two sources compares equal and matches the facet vocabulary.
- Values that aren't SPDX-style ids are dropped (Wikidata returns a `.well-known/genid/` URL for
  "unknown value").
- OSI_APPROVED lists widely used licences approved by the Open Source Initiative; an "open
  source" claim is supported when the facts carry one of them.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

_SPDX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+-]*$")
DEPRECATED = {
    "GPL-2.0": "GPL-2.0-only", "GPL-2.0+": "GPL-2.0-or-later",
    "GPL-3.0": "GPL-3.0-only", "GPL-3.0+": "GPL-3.0-or-later",
    "LGPL-2.1": "LGPL-2.1-only", "LGPL-2.1+": "LGPL-2.1-or-later",
    "LGPL-3.0": "LGPL-3.0-only", "LGPL-3.0+": "LGPL-3.0-or-later",
    "AGPL-3.0": "AGPL-3.0-only", "AGPL-3.0+": "AGPL-3.0-or-later",
}  # fmt: skip
OSI_APPROVED = frozenset(
    {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "0BSD", "ISC", "Zlib", "Unlicense",
     "MPL-2.0", "EPL-2.0", "EUPL-1.2", "PostgreSQL",
     "LGPL-2.1-only", "LGPL-2.1-or-later", "LGPL-3.0-only", "LGPL-3.0-or-later",
     "GPL-2.0-only", "GPL-2.0-or-later", "GPL-3.0-only", "GPL-3.0-or-later",
     "AGPL-3.0-only", "AGPL-3.0-or-later"}
)  # fmt: skip


def normalise(values: Iterable[str]) -> set[str]:
    """Current SPDX ids from raw licence values (`;`-separated lists are split)."""
    out = set()
    for raw in values:
        for part in str(raw).split(";"):
            v = part.strip()
            if v and _SPDX.match(v):
                out.add(DEPRECATED.get(v, v))
    return out


def any_osi(licences: Iterable[str]) -> bool:
    return bool(normalise(licences) & OSI_APPROVED)
