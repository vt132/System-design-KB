"""GitHub GraphQL repository search by topic, with star and activity data (docs/04 §4.2).

Needs a token in GITHUB_TOKEN (read-only public access is enough). Topics are grouped by the
taxonomy category they suggest; triage (M6) makes the final placement.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from typing import Any

from kbingest.fetch.client import Fetcher
from kbingest.harvest.base import Mention, MentionHarvester

SOURCE = "github"
ENDPOINT = "https://api.github.com/graphql"
MIN_STARS = 500
PAGE_SIZE = 50
MAX_PAGES = 2  # per topic: the top 100 repositories by stars

TOPICS: dict[str, tuple[str, ...]] = {
    "data/relational": ("relational-database", "sql-database"),
    "data/kv": ("key-value-store", "key-value-database"),
    "data/document": ("document-database",),
    "data/search": ("search-engine", "full-text-search"),
    "data/olap": ("olap", "analytics-database"),
    "data/time-series": ("time-series-database", "tsdb"),
    "data/vector": ("vector-database",),
    "data/graph": ("graph-database",),
    "data/object-storage": ("object-storage",),
    "data/orm": ("orm",),
    "messaging/broker": ("message-broker", "message-queue"),
    "messaging/stream-log": ("event-streaming", "stream-processing"),
    "messaging/task-queue": ("task-queue", "job-queue"),
    "networking/api-gateway": ("api-gateway",),
    "networking/reverse-proxy": ("reverse-proxy", "load-balancer"),
    "networking/service-mesh": ("service-mesh",),
    "networking/dns": ("dns-server",),
    "compute/container-orchestration": ("container-orchestration",),
    "compute/serverless": ("serverless-framework", "faas"),
    "compute/workflow-engine": ("workflow-engine", "workflow-orchestration"),
    "observability/metrics": ("metrics", "monitoring"),
    "observability/logging": ("log-management", "logging"),
    "observability/tracing": ("distributed-tracing",),
    "identity/auth": ("identity-provider", "oauth2-server"),
    "identity/secrets": ("secrets-management",),
}

QUERY = """\
query($q: String!, $first: Int!, $after: String) {
  search(query: $q, type: REPOSITORY, first: $first, after: $after) {
    pageInfo { hasNextPage endCursor }
    nodes {
      ... on Repository {
        nameWithOwner url homepageUrl stargazerCount createdAt pushedAt isArchived isFork
        licenseInfo { spdxId }
        latestRelease { publishedAt }
      }
    }
  }
}
"""


class GitHubTokenMissing(RuntimeError):
    pass


def search_query(topic: str) -> str:
    return f"topic:{topic} stars:>={MIN_STARS} archived:false fork:false sort:stars-desc"


def parse(category: str, topic: str, payload: dict[str, Any]) -> Iterator[Mention]:
    if payload.get("errors"):
        raise RuntimeError(f"GitHub GraphQL error: {payload['errors'][0].get('message')}")
    for node in payload["data"]["search"]["nodes"]:
        if not node or "nameWithOwner" not in node:
            continue
        spdx = (node.get("licenseInfo") or {}).get("spdxId")
        release = node.get("latestRelease") or {}
        yield Mention(
            source=SOURCE,
            source_key=f"{topic}/{node['nameWithOwner'].lower()}",
            name=node["nameWithOwner"].split("/", 1)[1],
            repo_url=node.get("url"),
            homepage=node.get("homepageUrl") or None,
            category_hint=f"topic:{topic}",
            kb_category=category,
            license=spdx if spdx and spdx != "NOASSERTION" else None,
            stars=node.get("stargazerCount"),
            created_at=node.get("createdAt"),
            pushed_at=node.get("pushedAt"),
            last_release=release.get("publishedAt"),
            archived=node.get("isArchived"),
            fork=node.get("isFork"),
        )


class GitHubHarvester(MentionHarvester):
    """Repository search per topic in TOPICS, up to MAX_PAGES pages each."""

    source = SOURCE

    def __init__(self, fetcher: Fetcher, token: str | None = None) -> None:
        super().__init__(fetcher)
        self.token = token or os.environ.get("GITHUB_TOKEN")

    def items(self) -> Iterator[Mention]:
        if not self.token:
            raise GitHubTokenMissing("set GITHUB_TOKEN (a read-only token is enough)")
        headers = {"authorization": f"bearer {self.token}"}
        for category, topics in TOPICS.items():
            for topic in topics:
                after: str | None = None
                for _ in range(MAX_PAGES):
                    variables = {"q": search_query(topic), "first": PAGE_SIZE, "after": after}
                    body = {"query": QUERY, "variables": variables}
                    payload = json.loads(self.fetcher.post_json(ENDPOINT, body, headers).text)
                    yield from parse(category, topic, payload)
                    info = payload["data"]["search"]["pageInfo"]
                    if not info["hasNextPage"]:
                        break
                    after = info["endCursor"]
