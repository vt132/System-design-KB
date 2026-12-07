"""CNCF landscape (`landscape.yml`): cloud-native projects and products with category and CNCF
maturity (docs/04 §4.2). The file is a data file meant for programs, so robots.txt doesn't apply."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import yaml

from kbingest.harvest.base import Mention, MentionHarvester

SOURCE = "cncf"
URL = "https://raw.githubusercontent.com/cncf/landscape/master/landscape.yml"
MATURITY = frozenset({"sandbox", "incubating", "graduated", "archived"})
# Landscape sections that list organisations rather than components.
SKIP_CATEGORIES = frozenset({"cncf members", "special"})


def _unwrap(node: Any, key: str) -> dict[str, Any]:
    """Entries look like `- category:` followed by sibling keys, or nest under the key."""
    if not isinstance(node, dict):
        return {}
    inner = node.get(key)
    return inner if isinstance(inner, dict) else node


def parse(text: str) -> Iterator[Mention]:
    data = yaml.safe_load(text) or {}
    for raw_cat in data.get("landscape") or []:
        cat = _unwrap(raw_cat, "category")
        cat_name = str(cat.get("name", "")).strip()
        if cat_name.lower() in SKIP_CATEGORIES:
            continue
        for raw_sub in cat.get("subcategories") or []:
            sub = _unwrap(raw_sub, "subcategory")
            sub_name = str(sub.get("name", "")).strip()
            for raw_item in sub.get("items") or []:
                item = _unwrap(raw_item, "item")
                name = str(item.get("name") or "").strip()
                if not name:
                    continue
                project = str(item.get("project") or "").strip().lower()
                yield Mention(
                    source=SOURCE,
                    source_key=f"{cat_name}/{sub_name}/{name}",
                    name=name,
                    repo_url=item.get("repo_url"),
                    homepage=item.get("homepage_url"),
                    category_hint=f"{cat_name} / {sub_name}",
                    maturity=project if project in MATURITY else None,
                    archived=True if project == "archived" else None,
                )


class CncfHarvester(MentionHarvester):
    source = SOURCE

    def items(self) -> Iterator[Mention]:
        yield from parse(self.fetcher.get(URL, api=True).text)
