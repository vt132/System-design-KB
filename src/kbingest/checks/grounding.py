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
from importlib import resources

import yaml

from kbingest.checks.licences import any_osi, family, normalise
from kbingest.harvest.base import host_of

# Digit groups such as 3, 2.0, 10,000. A digit inside a word (S3, k8s) is not matched.
_NUMBER = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)*(?![\w])")
# Licence and openness claims, and the key that must appear in the source text to support them.
_LICENCE_CLAIMS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(rf"\b{pattern}\b", re.I), key)
    for pattern, key in (
        (r"open[- ]?source", "opensource"),
        (r"source[- ]available", "sourceavailable"),
        (r"proprietary", "proprietary"),
        (r"MIT(?: licen[cs]e)?", "mit"),
        (r"Apache(?:[- ]2(?:\.0)?| licen[cs]e)", "apache"),
        (r"A?GPL(?:v?\d(?:\.\d)?)?|GNU (?:Affero )?General Public", "gpl"),
        (r"LGPL", "lgpl"),
        (r"BSD", "bsd"),
        (r"MPL|Mozilla Public", "mozilla"),
        (r"SSPL|Server Side Public", "sspl"),
        (r"BUSL|Business Source", "busl"),
        (r"Elastic License", "elastic"),
    )
]
_LICENCE_KEY_ALIASES = {
    "mozilla": ("mozilla", "mpl"),
    "busl": ("busl", "businesssource"),
    "sspl": ("sspl", "serversidepublic"),
    "gpl": ("gpl", "generalpublic"),
}


def _squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def unsupported_claims(
    generated: str, sources: Iterable[str], licences: Iterable[str] = ()
) -> list[str]:
    """Specifics in LLM text that the source material doesn't contain. An OSI-approved licence in
    the harvested facts supports an "open source" claim."""
    source = "\n".join(sources)
    source_numbers = set(_NUMBER.findall(source))
    squashed = _squash(source)
    osi = any_osi(licences)
    found = []
    for n in dict.fromkeys(_NUMBER.findall(generated)):
        if n not in source_numbers:
            found.append(f"number {n!r} is not in the source data")
    for pattern, key in _LICENCE_CLAIMS:
        m = pattern.search(generated)
        if key == "opensource" and osi:
            continue
        if m and not any(k in squashed for k in _LICENCE_KEY_ALIASES.get(key, (key,))):
            found.append(f"claim {m.group()!r} is not in the source data")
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
