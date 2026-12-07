"""Harvesters for the free candidate sources (docs/04 §4.2, docs/10 M5-4)."""

from __future__ import annotations

from collections.abc import Callable, Iterator

from kbingest.fetch.client import Fetcher
from kbingest.harvest import awesome_selfhosted, cncf, github, wikidata
from kbingest.harvest.base import Mention

Harvester = Callable[[Fetcher], Iterator[Mention]]

SOURCES: dict[str, Harvester] = {
    cncf.SOURCE: cncf.harvest,
    awesome_selfhosted.SOURCE: awesome_selfhosted.harvest,
    wikidata.SOURCE: wikidata.harvest,
    github.SOURCE: github.harvest,
}

# Per-host spacing (seconds). Wikimedia asks for no parallel and modest serial use.
HOST_INTERVALS = {"query.wikidata.org": 2.0, "api.github.com": 1.0}
