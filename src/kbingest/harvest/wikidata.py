"""Wikidata (CC0) via SPARQL: software items of component-like classes with website, repository and
SPDX licence (docs/04 §4.2).

Class and property ids were checked against the Wikidata API on 2026-12-07 (labels in comments).
Wikimedia throttles clients without contact details, so set KB_INGEST_CONTACT before running.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any
from urllib.parse import urlencode

from kbingest.harvest.base import Mention, MentionHarvester

SOURCE = "wikidata"
ENDPOINT = "https://query.wikidata.org/sparql"

# QID -> (label, taxonomy category when the class implies one). Items of subclasses are included.
CLASSES: dict[str, tuple[str, str | None]] = {
    "Q176165": ("database management system", "data"),
    "Q3932296": ("relational database management system", "data/relational"),
    "Q82231": ("NoSQL database management system", "data"),
    "Q7805429": ("time series database system", "data/time-series"),
    "Q1572823": ("in-memory database system", "data"),
    "Q425567": ("column-oriented DBMS", "data"),
    "Q6821765": ("message broker", "messaging/broker"),
    "Q1092177": ("message-oriented middleware", "messaging"),
    "Q11288": ("web server", None),
    "Q2808660": ("workflow management system", None),
}
MIN_SITELINKS = 3  # Wikipedia articles in >= 3 languages: a cheap notability signal
LIMIT = 500

# P31 instance of, P279 subclass of, P856 official website, P1324 source code repository URL,
# P275 copyright license, P2479 SPDX license ID.
QUERY = """\
SELECT ?item ?itemLabel ?links (SAMPLE(?site) AS ?website) (SAMPLE(?repo) AS ?repository)
       (GROUP_CONCAT(DISTINCT ?spdx; separator=";") AS ?licenses)
WHERE {{
  ?item wdt:P31/wdt:P279* wd:{qid} ;
        wikibase:sitelinks ?links .
  FILTER(?links >= {min_links})
  OPTIONAL {{ ?item wdt:P856 ?site }}
  OPTIONAL {{ ?item wdt:P1324 ?repo }}
  OPTIONAL {{ ?item wdt:P275 ?lic . ?lic wdt:P2479 ?spdx }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}}
GROUP BY ?item ?itemLabel ?links
ORDER BY DESC(?links)
LIMIT {limit}
"""


def query_for(qid: str) -> str:
    return QUERY.format(qid=qid, min_links=MIN_SITELINKS, limit=LIMIT)


def _value(binding: dict[str, Any], key: str) -> str | None:
    node = binding.get(key)
    value = node.get("value") if isinstance(node, dict) else None
    return str(value) if value else None


def parse(class_qid: str, payload: str) -> Iterator[Mention]:
    label, kb_category = CLASSES[class_qid]
    for b in json.loads(payload).get("results", {}).get("bindings", []):
        uri = _value(b, "item") or ""
        qid = uri.rsplit("/", 1)[-1]
        name = _value(b, "itemLabel")
        if not qid.startswith("Q") or not name or name == qid:
            continue  # no English label
        yield Mention(
            source=SOURCE,
            source_key=f"{class_qid}/{qid}",
            name=name,
            wikidata_qid=qid,
            repo_url=_value(b, "repository"),
            homepage=_value(b, "website"),
            license=_value(b, "licenses"),
            category_hint=label,
            kb_category=kb_category,
        )


class WikidataHarvester(MentionHarvester):
    """One SPARQL query per class in CLASSES."""

    source = SOURCE

    def items(self) -> Iterator[Mention]:
        accept = {"accept": "application/sparql-results+json"}
        for qid in CLASSES:
            url = ENDPOINT + "?" + urlencode({"query": query_for(qid), "format": "json"})
            yield from parse(qid, self.fetcher.get(url, api=True, headers=accept).text)
