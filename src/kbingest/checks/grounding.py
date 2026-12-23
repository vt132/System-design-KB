"""L3 grounding checks for new stub drafts (docs/08 §8.3 L3, docs/10 M6-4).

A stub's key facts (licence, maintenance) come from structured sources, never from the LLM. So
for a new stub, grounding means:
- the structured sources must agree on the licence;
- the LLM's free text may not state specifics (numbers, versions, licence names, "open source")
  that are absent from what it was given: the README excerpt and the candidate data;
- links may not point at denylisted domains (the KB itself, mirrors, link shorteners: T9).
Every finding is a reason to quarantine, never to rewrite the text.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from importlib import resources

import yaml

from kbingest.checks.licences import any_osi, family, normalise
from kbingest.harvest.base import host_of

# Numbers and versions: 3, 2.0, 10,000, v9.9, 3.0rc1, and with a unit: 10TB, 5 ms, 100k, 40x. Other
# digits next to letters are names (S3, k8s, x86, 2FA) and are not matched.
_NUMBER = re.compile(
    r"(?<![\w.])v?(\d+(?:[.,]\d+)*)"
    r"(?:-?(?:alpha|beta|rc)\.?\d*|\s?(x|k|m|bn?|[kmgtpe]i?b(?:ps|it)?|[kmg]?hz|[nmuµμ]?s|sec|min|"
    r"h|hrs?|bit|[rqt]ps))?(?!\w)",
    re.I,
)
_MULTIPLIER = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000, "bn": 1_000_000_000}
_THOUSANDS = re.compile(r"\d{1,3}(?:,\d{3})+")
_OPEN_SOURCE = re.compile(r"\bopen[- ]?sourced?\b", re.I)
# Licence and openness claims. The same pattern must match the source text to support a claim, on
# whole words: "limit" doesn't support MIT, nor does "FreeBSD" support BSD.
_LICENCE_CLAIMS = [
    _OPEN_SOURCE,
    *(
        re.compile(rf"\b(?:{pattern})\b", re.I)
        for pattern in (
            r"source[- ]available",
            r"proprietary",
            r"MIT(?: licen[cs]ed?)?",
            r"Apache(?:[- ]v?2(?:\.0)?|(?: Software| Public)?[- ]licen[cs]ed?)",
            r"A?GPL(?:v?\d(?:\.\d)?)?|GNU (?:Affero )?General Public",
            r"LGPL(?:v?\d(?:\.\d)?)?|GNU Lesser General Public",
            r"BSD",
            r"MPL(?:v?2(?:\.0)?)?|Mozilla Public",
            r"SSPL(?:v?1)?|Server Side Public",
            r"BUSL|Business Source",
            r"Elastic(?: License|-2\.0)",
        )
    ),
]


def _value(match: re.Match[str]) -> str:
    """The number in one form, so that 100k, 100K and 100,000 are equal. Units aren't compared."""
    written, unit = match.group(1), (match.group(2) or "").lower()
    if _THOUSANDS.fullmatch(written):
        written = written.replace(",", "")
    if unit in _MULTIPLIER and re.fullmatch(r"\d+(?:\.\d+)?", written):
        return f"{(Decimal(written) * _MULTIPLIER[unit]).normalize():f}"
    return written


def unsupported_claims(
    generated: str, sources: Iterable[str], licences: Iterable[str] = ()
) -> list[str]:
    """Specifics in LLM text that the source material doesn't contain. An OSI-approved licence in
    the harvested facts supports an "open source" claim."""
    source = re.sub(r"\s+", " ", "\n".join(sources))
    known = {_value(m) for m in _NUMBER.finditer(source)}
    unsupported = [m.group() for m in _NUMBER.finditer(generated) if _value(m) not in known]
    found = [f"number {n!r} is not in the source data" for n in dict.fromkeys(unsupported)]
    osi = any_osi(licences)
    for pattern in _LICENCE_CLAIMS:
        if pattern is _OPEN_SOURCE and osi:
            continue
        if (claim := pattern.search(generated)) and not pattern.search(source):
            found.append(f"claim {claim.group()!r} is not in the source data")
    return found


def licence_disagreement(by_source: Mapping[str, set[str]]) -> str | None:
    """Sources that state a licence must share at least one (dual licences overlap)."""
    stated = {s: norm for s, lic in by_source.items() if (norm := normalise(lic))}
    if len(stated) < 2:
        return None
    # GPL-3.0 (ambiguous) and GPL-3.0-only are not a conflict: compare families
    if set.intersection(*({family(x) for x in lic} for lic in stated.values())):
        return None
    detail = "; ".join(f"{s}: {', '.join(sorted(v))}" for s, v in sorted(stated.items()))
    return f"licence sources disagree ({detail})"


@dataclass(frozen=True)
class Denylist:
    domains: frozenset[str]
    url_prefixes: tuple[str, ...]

    def hit(self, url: str) -> str | None:
        host = host_of(url)
        for d in self.domains:
            if host == d or host.endswith("." + d):
                return host
        lowered = url.lower()
        return next((p for p in self.url_prefixes if lowered.startswith(p)), None)


def load_denylist(text: str | None = None) -> Denylist:
    if text is None:
        text = resources.files("kbingest.checks").joinpath("denylist.yaml").read_text("utf-8")
    data = yaml.safe_load(text) or {}
    return Denylist(
        frozenset(str(d).lower().removeprefix("www.") for d in data.get("domains") or []),
        tuple(str(p).lower() for p in data.get("url_prefixes") or []),
    )


def denylisted_links(links: Mapping[str, str], denylist: Denylist) -> list[str]:
    found = []
    for name, url in sorted(links.items()):
        hit = denylist.hit(url)
        if hit:
            found.append(f"link {name} uses a denylisted source ({hit})")
    return found
