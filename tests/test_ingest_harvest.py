"""Harvesters (M5-4, M5-4b), duplicate removal and scoring (M5-5), report (M5-6)."""

import datetime as dt
import io
import json
import sqlite3
import tarfile
from collections.abc import Iterable, Iterator
from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from kbcli.main import app
from kbcore.vocab import ConceptSource
from kbingest.candidates.dedupe import group_mentions
from kbingest.candidates.score import Signals, importance, rebuild_candidates
from kbingest.fetch.client import Fetcher, FetchError
from kbingest.fetch.sanitize import sanitize_html, sanitize_markdown
from kbingest.harvest import awesome_selfhosted, cncf, github, wikidata
from kbingest.harvest.base import Mention, MentionHarvester, github_repo, homepage_id
from kbingest.harvest.catalogs import (
    CatalogHarvester,
    current_items,
    fetch_index,
    grounding_report,
    item_links,
)
from kbingest.report import render
from kbingest.state import connect
from tests.conftest import Editor

NOW = dt.datetime(2026, 12, 7, tzinfo=dt.UTC)


def m(source: str, key: str, name: str, **kw: object) -> Mention:
    return Mention(source=source, source_key=key, name=name, **kw)  # type: ignore[arg-type]


@pytest.fixture
def con(tmp_path: Path) -> sqlite3.Connection:
    return connect(tmp_path / "state.sqlite")


class StaticHarvester(MentionHarvester):
    """A source whose items are given: exercises Harvester.run without fetching anything."""

    def __init__(self, source: str, mentions: Iterable[Mention]) -> None:
        self.source = source
        self._mentions = mentions

    def items(self) -> Iterator[Mention]:
        yield from self._mentions


def store(con: sqlite3.Connection, source: str, mentions: list[Mention]) -> None:
    StaticHarvester(source, mentions).run(con)


# ------------------------------------------------------------------------------ identity


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://github.com/Redis/Redis", "https://github.com/redis/redis"),
        ("git@github.com:redis/redis.git", None),
        ("http://www.github.com/apache/kafka.git", "https://github.com/apache/kafka"),
        ("https://github.com/nats-io/nats-server/tree/main/docs", "https://github.com/nats-io/nats-server"),
        ("https://github.com/nats-io", None),
        ("https://gitlab.com/a/b", None),
    ],
)  # fmt: skip
def test_github_repo_normalisation(url: str, expected: str | None) -> None:
    assert github_repo(url) == expected


def test_homepage_id_keeps_the_path() -> None:
    assert homepage_id("https://WWW.Postgresql.org/") == "postgresql.org"
    assert homepage_id("https://kafka.apache.org/") != homepage_id("https://apache.org/")
    assert homepage_id("cloud.google.com/pubsub/") == "cloud.google.com/pubsub"
    assert homepage_id("ftp://x.example") is None


# ---------------------------------------------------------------------------- harvesters

LANDSCAPE = """
landscape:
  - category:
    name: App Definition and Development
    subcategories:
      - subcategory:
        name: Database
        items:
          - item:
            name: Vitess
            homepage_url: https://vitess.io/
            repo_url: https://github.com/vitessio/vitess
            project: graduated
          - item:
            name: Some Cloud DB
            homepage_url: https://db.cloud.example/
  - category:
      name: CNCF Members
      subcategories:
        - subcategory:
            name: Platinum
            items:
              - item: {name: Big Vendor, homepage_url: "https://vendor.example/"}
"""


def test_cncf_landscape_parsing() -> None:
    out = list(cncf.parse(LANDSCAPE))
    assert [(x.name, x.repo_url, x.maturity) for x in out] == [
        ("Vitess", "https://github.com/vitessio/vitess", "graduated"),
        ("Some Cloud DB", None, None),
    ]
    assert out[0].category_hint == "App Definition and Development / Database"


def _tarball(files: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, text in files.items():
            data = text.encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def test_awesome_selfhosted_tarball() -> None:
    body = _tarball(
        {
            "repo-master/software/minio.yml": (
                "name: MinIO\nwebsite_url: https://min.io/\n"
                "source_code_url: https://github.com/minio/minio\nlicenses: [AGPL-3.0]\n"
                "tags: [File Transfer - Object Storage & File Servers]\nstargazers_count: 50000\n"
                "updated_at: 2026-11-01\narchived: false\n"
                "current_release: {tag: v1, published_at: 2026-10-01}\n"
            ),
            "repo-master/tags/x.yml": "name: not software\n",
            "repo-master/software/nested/evil.yml": "name: Nested\n",
        }
    )
    (minio,) = list(awesome_selfhosted.parse_tarball(body))
    assert (minio.name, minio.repo_url, minio.stars, minio.license) == (
        "MinIO", "https://github.com/minio/minio", 50000, "AGPL-3.0"
    )  # fmt: skip
    assert (minio.pushed_at, minio.last_release, minio.archived) == (
        "2026-11-01", "2026-10-01", False
    )  # fmt: skip


def test_wikidata_bindings() -> None:
    payload = json.dumps(
        {"results": {"bindings": [
            {"item": {"value": "http://www.wikidata.org/entity/Q192490"},
             "itemLabel": {"value": "PostgreSQL"},
             "website": {"value": "https://www.postgresql.org/"},
             "repository": {"value": "https://github.com/postgres/postgres"},
             "licenses": {"value": "PostgreSQL"}},
            {"item": {"value": "http://www.wikidata.org/entity/Q999"},
             "itemLabel": {"value": "Q999"}},
        ]}}
    )  # fmt: skip
    (pg,) = list(wikidata.parse("Q3932296", payload))
    assert (pg.wikidata_qid, pg.kb_category, pg.license) == (
        "Q192490",
        "data/relational",
        "PostgreSQL",
    )
    assert (
        pg.source_key == "Q3932296/Q192490"
        and pg.repo_url == "https://github.com/postgres/postgres"
    )
    assert "Q106201926" not in wikidata.CLASSES, "Q106201926 is Weaviate, not a class"


def _gh_page(names: list[str], has_next: bool) -> dict[str, object]:
    nodes = [
        {"nameWithOwner": f"org/{n}", "url": f"https://github.com/org/{n}", "homepageUrl": "",
         "stargazerCount": 900, "createdAt": "2020-01-01T00:00:00Z",
         "pushedAt": "2026-12-01T00:00:00Z", "isArchived": False, "isFork": False,
         "licenseInfo": {"spdxId": "NOASSERTION"}, "latestRelease": None}
        for n in names
    ]  # fmt: skip
    info = {"hasNextPage": has_next, "endCursor": "c1" if has_next else None}
    return {"data": {"search": {"pageInfo": info, "nodes": nodes}}}


def test_github_pagination_and_fields(
    con: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(github, "TOPICS", {"data/kv": ("key-value-store",)})
    pages = iter([_gh_page(["a"], True), _gh_page(["b"], False)])
    calls: list[dict[str, object]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(json.loads(req.content))
        assert req.headers["authorization"] == "bearer t0ken"
        return httpx.Response(200, json=next(pages))

    with Fetcher(con, transport=httpx.MockTransport(handler), sleep=lambda s: None) as f:
        out = list(github.GitHubHarvester(f, token="t0ken").items())
    assert [x.name for x in out] == ["a", "b"]
    assert calls[1]["variables"]["after"] == "c1"  # type: ignore[index]
    assert out[0].license is None, "NOASSERTION is not a licence"
    assert out[0].kb_category == "data/kv" and out[0].homepage is None
    with pytest.raises(github.GitHubTokenMissing):
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)
        list(github.GitHubHarvester(f).items())


def test_failed_run_keeps_the_previous_mentions(con: sqlite3.Connection) -> None:
    store(con, "cncf", [m("cncf", "a", "A", repo_url="https://github.com/o/a")])

    def broken() -> Iterator[Mention]:
        yield m("cncf", "b", "B")
        raise RuntimeError("source down")

    with pytest.raises(RuntimeError):
        StaticHarvester("cncf", broken()).run(con)
    assert con.execute("SELECT source_key FROM mentions").fetchall() == [("a",)]
    assert con.execute("SELECT status, error FROM harvest_runs ORDER BY id").fetchall() == [
        ("ok", None), ("failed", "RuntimeError: source down")
    ]  # fmt: skip


# --------------------------------------------------------------------------------- catalogs


def test_catalog_items_from_html_and_markdown() -> None:
    src = ConceptSource(id="c", title="C", url="https://cat.example/patterns/", license="x",
                        usage="reference")  # fmt: skip
    html = (
        '<a href="/patterns/">Patterns</a><a href="/patterns/saga.html">Saga</a>'
        '<a href="saga.html">Saga</a><a href="/about.html">About this site</a>'
        '<a href="https://other.example/patterns/x">Elsewhere</a>'
        '<a href="/patterns/cn/index.html">Click here for Chinese translation</a>'
        '<a href="/patterns/cqrs.html#top">CQRS</a>'
    )
    page = sanitize_html(html, src.url)
    assert [(i.text, i.url) for i in item_links(src, page)] == [
        ("Saga", "https://cat.example/patterns/saga.html")
    ]
    repo = ConceptSource(
        id="r", title="R", url="https://github.com/o/r", license="x", usage="adaptable"
    )
    md = "- [Consistency patterns](#consistency-patterns)\n- [Other repo](https://github.com/x/y#a)\n"
    items = item_links(repo, sanitize_markdown(md, repo.url))
    assert [i.text for i in items] == ["Consistency patterns"]


def test_catalog_readme_spelling_fallback(con: sqlite3.Connection) -> None:
    repo = ConceptSource(
        id="r", title="R", url="https://github.com/o/r", license="x", usage="reference"
    )
    asked: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        asked.append(req.url.path.rsplit("/", 1)[1])
        ok = req.url.path == "/o/r/HEAD/readme.md"
        return httpx.Response(200 if ok else 404, text="# Items")

    with Fetcher(con, transport=httpx.MockTransport(handler), sleep=lambda s: None) as f:
        assert fetch_index(f, repo) == ("# Items", True)
        assert asked == ["README.md", "readme.md"], "stops at the first spelling that exists"
        missing = ConceptSource(id="m", title="M", url="https://github.com/o/none", license="x",
                                usage="reference")  # fmt: skip
        with pytest.raises(FetchError) as err:
            fetch_index(f, missing)
    assert err.value.status == 404


def test_catalog_with_another_readme_format_fails(con: sqlite3.Connection) -> None:
    """Its links aren't recognised: 0 items and "ok" would hide that the catalog is stale."""

    def server(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200 if req.url.path.endswith("/README.rst") else 404, text="x")

    source = ConceptSource(id="c", title="C", url="https://github.com/o/list", license="x",
                           usage="reference")  # fmt: skip
    with (
        Fetcher(con, transport=httpx.MockTransport(server), sleep=lambda s: None) as f,
        pytest.raises(FetchError, match="no Markdown README"),
    ):
        fetch_index(f, source)


def test_catalog_harvester_run(con: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch) -> None:
    cat = ConceptSource(
        id="c", title="C", url="https://cat.example/p/", license="x", usage="reference"
    )
    pages = iter(
        ['<a href="/p/saga">Saga</a><a href="/p/cqrs">CQRS</a>', '<a href="/p/saga">Saga</a>']
    )

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, text=next(pages))

    stamps = iter(["t0", "t1", "t2", "t3", "t4", "t5"])
    monkeypatch.setattr("kbingest.harvest.base.utcnow", lambda: next(stamps))
    with Fetcher(con, transport=httpx.MockTransport(handler), sleep=lambda s: None) as f:
        harvester = CatalogHarvester(f, cat)
        assert (harvester.source, harvester.run(con), harvester.run(con)) == ("catalog:c", 2, 1)
    rows = con.execute("SELECT item, first_seen, last_seen FROM catalog_items ORDER BY item")
    # one timestamp per run (t1, t4); CQRS was not listed by the second run
    assert rows.fetchall() == [("CQRS", "t1", "t1"), ("Saga", "t1", "t4")]
    assert current_items(con) == {"c": [("Saga", "https://cat.example/p/saga")]}


def test_grounding_report(con: sqlite3.Connection, mini_kb: Path, edit: Editor) -> None:
    def harvest(day: str, rows: list[tuple[str, str]]) -> None:
        con.executemany(
            "INSERT INTO catalog_items VALUES ('catalog-a', ?, ?, ?, ?)",
            [(item, url, day, day) for item, url in rows],
        )

    harvest("2026-12-01", [("Idempotent", "https://catalog-a.example/idem"),
                           ("Sharding", "https://catalog-a.example/sharding")])  # fmt: skip
    (r,) = grounding_report(con, mini_kb)
    # "Idempotent" is an alias of idempotency; cache-aside's grounding item is no longer listed
    assert (r.items, r.matched, r.unmatched) == (2, 1, ["Sharding"])
    assert r.stale == [("cache-aside", "Cache-Aside")] and r.unchecked == 0

    # a later harvest lists the item under a shortened name at the grounding's URL
    harvest("2026-12-07", [("Cache-Asd.", "https://catalog-a.example/cache-aside/")])
    (r,) = grounding_report(con, mini_kb)
    assert (r.items, r.matched, r.stale) == (1, 1, []), "matched by URL despite the name"

    # a grounding outside the catalog's index (another site) can't be checked, so isn't stale
    edit("concepts/pattern/cache-aside.md", "https://catalog-a.example/cache-aside",
         "https://elsewhere.example/cache-aside")  # fmt: skip
    (r,) = grounding_report(con, mini_kb)
    assert (r.stale, r.unchecked) == ([], 1)


# ---------------------------------------------------------------------- dedupe and score


def test_mentions_merge_by_repo_and_qid_but_not_by_shared_homepage() -> None:
    groups = group_mentions([
        m("cncf", "1", "Prometheus", repo_url="https://github.com/prometheus/prometheus",
          homepage="https://prometheus.io/"),
        m("wikidata", "c/Q1", "Prometheus", wikidata_qid="Q1",
          repo_url="https://github.com/Prometheus/prometheus"),
        m("wikidata", "d/Q1", "Prometheus (software)", wikidata_qid="Q1"),
        m("awesome-selfhosted", "p", "Prometheus", homepage="https://www.prometheus.io"),
        m("cncf", "2", "Product A", repo_url="https://github.com/v/a", homepage="https://vendor.example/"),
        m("cncf", "3", "Product B", repo_url="https://github.com/v/b", homepage="https://vendor.example/"),
        m("github", "x", "Lonely", homepage="https://vendor.example/"),
    ])  # fmt: skip
    by_key = {g.key: g for g in groups}
    prom = by_key["gh:prometheus/prometheus"]
    assert len(prom.mentions) == 4 and prom.sources == ["awesome-selfhosted", "cncf", "wikidata"]
    assert prom.name == "Prometheus"
    elastic = group_mentions([
        m("cncf", "e", "Elastic", repo_url="https://github.com/elastic/elasticsearch"),
        m("cncf", "e2", "Elastic", repo_url="https://github.com/elastic/elasticsearch"),
        m("awesome-selfhosted", "es", "Elasticsearch", repo_url="https://github.com/elastic/elasticsearch"),
    ])  # fmt: skip
    assert elastic[0].name == "Elasticsearch", "the name matching the repo beats the vendor name"
    mariadb = group_mentions([
        m("github", "t/mariadb/server", "server", repo_url="https://github.com/mariadb/server"),
        m("wikidata", "c/Q1", "MariaDB", repo_url="https://github.com/mariadb/server"),
    ])  # fmt: skip
    assert mariadb[0].name == "MariaDB", "a GitHub repo slug is only a fallback name"
    assert {"gh:v/a", "gh:v/b", "web:vendor.example"} <= by_key.keys(), (
        "a homepage shared by two repos must not merge them, nor attach a third mention"
    )


def test_importance_formula() -> None:
    s = Signals(
        stars=999,  # log10(1000) = 3            -> 3.0
        last_activity=NOW - dt.timedelta(days=270),  # 1.5 x (1 - 270/540) = 0.75
        created=NOW - dt.timedelta(days=800),  # older than 12 months -> 0.5
        source_count=2,  # 1.5 x 2 = 3.0
        maturity="graduated",  # 1.0
        archived=False,
        fork=False,
    )
    assert importance(s, NOW) == 8.25
    assert importance(Signals(None, None, None, 1, None, archived=True, fork=True), NOW) == -3.5


def test_rebuild_candidates_and_report(con: sqlite3.Connection, mini_kb: Path) -> None:
    store(con, "cncf", [
        m("cncf", "a", "Cachey", homepage="https://www.cachey.example", maturity="sandbox"),
        m("cncf", "b", "Newdb", repo_url="https://github.com/n/newdb", maturity="incubating"),
        m("cncf", "c", "Gone", repo_url="https://github.com/g/gone"),
    ])  # fmt: skip
    store(con, "github", [m("github", "t/n/newdb", "newdb", repo_url="https://github.com/n/newdb",
                            stars=99, kb_category="data/kv")])  # fmt: skip
    store(con, "cncf", [  # second run: "Gone" is no longer listed
        m("cncf", "a", "Cachey", homepage="https://www.cachey.example", maturity="sandbox"),
        m("cncf", "b", "Newdb", repo_url="https://github.com/n/newdb", maturity="incubating"),
    ])  # fmt: skip
    assert rebuild_candidates(con, mini_kb, now=NOW) == 2
    rows = dict(con.execute("SELECT key, in_kb FROM candidates").fetchall())
    assert rows == {"web:cachey.example": "cachey", "gh:n/newdb": None}
    newdb = con.execute(
        "SELECT name, source_count, kb_category, importance FROM candidates WHERE key='gh:n/newdb'"
    ).fetchone()
    # 1.0 x log10(100) + 1.5 x 2 sources + 1.0 x 0.6 incubating = 5.6
    assert newdb == ("Newdb", 2, "data/kv", 5.6)

    text = render(con, mini_kb, top=5)
    assert "**2** candidates after duplicate removal; 1 already in the KB." in text
    assert "| gh:n/newdb | Newdb | cncf, github | 99 | 5.60 |" in text
    assert "web:cachey.example |" not in text.split("not yet in the KB")[1], "in-KB rows hidden"


def test_cli_score_and_report(tmp_path: Path, mini_kb: Path) -> None:
    state = tmp_path / "state.sqlite"
    c = connect(state)
    store(c, "cncf", [m("cncf", "b", "Newdb", repo_url="https://github.com/n/newdb")])
    c.close()
    runner = CliRunner()
    scored = runner.invoke(app, ["ingest", "score", "--state", str(state), "--kb", str(mini_kb)])
    assert scored.exit_code == 0 and "1 candidates" in scored.output
    out = tmp_path / "report.md"
    rep = runner.invoke(app, ["ingest", "report", "--state", str(state), "--kb", str(mini_kb),
                              "--out", str(out)])  # fmt: skip
    assert rep.exit_code == 0 and "| gh:n/newdb | Newdb |" in out.read_text(encoding="utf-8")
    bad = runner.invoke(app, ["ingest", "harvest", "nope", "--state", str(state)])
    assert bad.exit_code == 2
