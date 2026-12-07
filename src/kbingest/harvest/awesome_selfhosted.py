"""awesome-selfhosted-data: one YAML file per self-hosted project, with category tags, licences
and repo statistics (docs/04 §4.2). Fetched as one tarball of the repository instead of
hundreds of single-file requests; members are read in memory, never extracted to disk."""

from __future__ import annotations

import io
import re
import tarfile
from collections.abc import Iterator
from typing import Any

import yaml

from kbingest.harvest.base import Mention, MentionHarvester

SOURCE = "awesome-selfhosted"
URL = (
    "https://github.com/awesome-selfhosted/awesome-selfhosted-data/archive/refs/heads/master.tar.gz"
)
_SOFTWARE = re.compile(r"^[^/]+/software/([a-z0-9._-]+)\.ya?ml$")
MAX_MEMBER = 256 * 1024


def _date(value: Any) -> str | None:
    return str(value) if value else None


def parse_entry(slug: str, data: dict[str, Any]) -> Mention | None:
    name = str(data.get("name") or "").strip()
    if not name:
        return None
    licenses = [str(x) for x in data.get("licenses") or []]
    tags = [str(x) for x in data.get("tags") or []]
    release = data.get("current_release") or {}
    stars = data.get("stargazers_count")
    return Mention(
        source=SOURCE,
        source_key=slug,
        name=name,
        repo_url=data.get("source_code_url"),
        homepage=data.get("website_url"),
        category_hint="; ".join(tags) or None,
        license=";".join(licenses) or None,
        stars=int(stars) if isinstance(stars, int) else None,
        pushed_at=_date(data.get("updated_at")),
        last_release=_date(release.get("published_at")) if isinstance(release, dict) else None,
        archived=bool(data["archived"]) if "archived" in data else None,
    )


def parse_tarball(body: bytes) -> Iterator[Mention]:
    with tarfile.open(fileobj=io.BytesIO(body), mode="r:gz") as tar:
        for member in tar:
            m = _SOFTWARE.match(member.name)
            if not m or not member.isfile() or member.size > MAX_MEMBER:
                continue
            f = tar.extractfile(member)
            if f is None:
                continue
            data = yaml.safe_load(f.read().decode("utf-8", errors="replace"))
            if isinstance(data, dict):
                mention = parse_entry(m.group(1), data)
                if mention:
                    yield mention


class AwesomeSelfhostedHarvester(MentionHarvester):
    source = SOURCE

    def items(self) -> Iterator[Mention]:
        yield from parse_tarball(self.fetcher.get(URL, api=True).body)
