"""Harvesters for the free candidate sources (docs/04 §4.2, docs/10 M5-4).

Every source is a `Harvester` subclass (`kbingest.harvest.base`): it says what to fetch and parse,
and the base class stores the items and records the run.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from kbingest.fetch.client import Fetcher
from kbingest.harvest.awesome_selfhosted import AwesomeSelfhostedHarvester
from kbingest.harvest.base import Harvester, MentionHarvester
from kbingest.harvest.catalogs import catalog_harvesters
from kbingest.harvest.cncf import CncfHarvester
from kbingest.harvest.github import GitHubHarvester
from kbingest.harvest.wikidata import WikidataHarvester

CATALOGS = "catalogs"

SOURCES: dict[str, type[MentionHarvester]] = {
    h.source: h
    for h in (CncfHarvester, AwesomeSelfhostedHarvester, WikidataHarvester, GitHubHarvester)
}

# Per-host spacing (seconds). Wikimedia asks for no parallel and modest serial use.
HOST_INTERVALS = {"query.wikidata.org": 2.0, "api.github.com": 1.0}


def harvesters_for(names: list[str], fetcher: Fetcher, kb_root: Path) -> list[Harvester[Any]]:
    """Harvesters for the given source names; "catalogs" expands to one per anchor catalog.
    Raises KeyError for an unknown name."""
    out: list[Harvester[Any]] = []
    for name in names:
        if name == CATALOGS:
            out += catalog_harvesters(fetcher, kb_root)
        else:
            out.append(SOURCES[name](fetcher))
    return out
