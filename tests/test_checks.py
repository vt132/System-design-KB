"""L3 grounding and L4 identity checks on new stub drafts (docs/10 M6-4 exit check:
bad outputs are quarantined)."""

import datetime as dt

from kbingest.checks.grounding import (
    denylisted_links,
    licence_disagreement,
    load_denylist,
    unsupported_claims,
)
from kbingest.checks.identity import Reference, evidence, lookalikes
from kbingest.llm.schemas import TriageOutput
from kbingest.llm.workers.triage import Candidate, Draft, Facts, References, apply_checks

NOW = dt.datetime(2026, 12, 7, tzinfo=dt.UTC)
README = "MemQ is a key-value cache. It speaks HTTP/2, runs on k8s and stores data in S3. " * 4


# ----------------------------------------------------------------------------------------- L3


def test_unsupported_specifics_are_found() -> None:
    sources = [README, '{"licenses": ["MIT"], "stars": 1200}']
    claim = "Handles 10,000 requests per second; Apache 2.0 licensed and open-source."
    assert unsupported_claims(claim, sources) == [
        "number '10,000' is not in the source data",
        "number '2.0' is not in the source data",
        "claim 'open-source' is not in the source data",
        "claim 'Apache 2.0' is not in the source data",
    ]
    supported = "A key-value cache with 1200 stars, MIT licensed, speaking HTTP/2 on k8s and S3."
    assert unsupported_claims(supported, sources) == [], "only claims missing from the sources"


def test_numbers_with_units_and_versions_are_checked() -> None:
    claim = (
        "Version v9.9 handles 10TB with 5 ms latency and 100k connections, up to 40x, on 3.0rc1."
    )
    assert [r.split("'")[1] for r in unsupported_claims(claim, ["nothing"])] == [
        "v9.9", "10TB", "5 ms", "100k", "40x", "3.0rc1"
    ]  # fmt: skip
    source = "v9.9: 10 TB, 5ms, 100,000 connections, 40 times (40x), 3.0"
    assert unsupported_claims(claim, [source]) == []
    assert unsupported_claims("About 1.5M rows.", ["1,500,000 rows"]) == []
    assert unsupported_claims("About 100k rows.", ["100 rows"]) != [], "not the same number"
    assert unsupported_claims("Runs on k8s, S3, EC2 and x86 with 2FA.", ["nothing"]) == [], "names"


def test_licence_claims_need_the_whole_word() -> None:
    unrelated = "Set the memory limit before you commit. Runs on FreeBSD, next to Apache Kafka."
    for claim in ("MIT licensed cache.", "A BSD project.", "An Apache-licensed cache."):
        assert unsupported_claims(claim, [unrelated]) != [], claim
    for claim, source in (
        ("MIT licensed cache.", '{"licenses": ["MIT"]}'),
        ("Apache 2.0 cache.", "Apache License,\nVersion 2.0"),
        ("Under the Elastic License.", '{"licenses": ["Elastic-2.0"]}'),
        ("Open-source cache.", "A cache, open\nsourced in 2020"),
        ("A GPL cache.", "GNU General\nPublic License"),
    ):
        assert unsupported_claims(claim, [source]) == [], claim


def test_licence_sources_must_agree() -> None:
    assert licence_disagreement({"github": {"MIT"}, "wikidata": {"Apache-2.0"}}) == (
        "licence sources disagree (github: MIT; wikidata: Apache-2.0)"
    )
    assert licence_disagreement({"github": {"MIT"}, "awesome": {"MIT", "Apache-2.0"}}) is None
    assert licence_disagreement({"github": {"MIT"}, "cncf": set()}) is None


def test_denylisted_links() -> None:
    deny = load_denylist("domains: [bit.ly]\nurl_prefixes: [https://github.com/vt132/kb]\n")
    links = {"homepage": "https://x.bit.ly/abc", "repo": "https://GitHub.com/vt132/KB/tree/main",
             "docs": "https://notbit.ly/docs"}  # fmt: skip
    assert denylisted_links(links, deny) == [
        "link homepage uses a denylisted source (x.bit.ly)",
        "link repo uses a denylisted source (https://github.com/vt132/kb)",
    ]
    assert load_denylist().hit("https://bit.ly/x") == "bit.ly", "the packaged list loads"


# ----------------------------------------------------------------------------------------- L4

REDIS = Reference("KB entry redis", ("redis",), "redis/redis", README)


def test_lookalikes() -> None:
    assert lookalikes("Redls", "https://github.com/evil/redls", None, [REDIS]) == [
        "name 'Redls' resembles KB entry redis"
    ]
    assert lookalikes("Redis", "https://github.com/evil/redis", None, [REDIS]) == [
        "same name as KB entry redis, but a different repo",
        "same repo name as KB entry redis under another owner (evil/redis)",
    ]
    assert lookalikes("Copycat", "https://github.com/x/copycat", README, [REDIS]) == [
        "README nearly identical to KB entry redis"
    ]
    assert lookalikes("Redis", "https://github.com/redis/redis", README, [REDIS]) == [], "itself"
    assert lookalikes("Valkey", "https://github.com/valkey-io/valkey", None, [REDIS]) == []
    mariadb = Reference("candidate MariaDB", ("mariadb",), "mariadb/server")
    assert lookalikes("Sync-in", "https://github.com/sync-in/server", None, [mariadb]) == [], (
        "a generic repo name like 'server' imitates nobody"
    )
    assert lookalikes("Prometheus", "https://github.com/x/promethues", None,
                      [Reference("KB entry prometheus", ("prometheus",), None)])  # fmt: skip
    assert (
        lookalikes(
            "Kafka UI",
            "https://github.com/x/kafka-ui",
            None,
            [Reference("KB entry kafka", ("kafka",), None)],
        )
        == []
    ), "a suffix isn't a typo"


def test_evidence() -> None:
    young = NOW - dt.timedelta(days=100)
    assert evidence(["github"], None, NOW) == ["only one source (github)"]
    assert evidence(["github", "awesome-selfhosted"], young, NOW) == [
        "younger than 12 months (created 2026-08-29) and not listed by CNCF or Wikidata"
    ]
    assert evidence(["github", "cncf"], young, NOW) == [], "an established registry lists it"


def test_well_known_projects_need_only_one_source() -> None:
    single = ["only one source (github)"]
    old, recent = dt.datetime(2015, 12, 21, tzinfo=dt.UTC), dt.datetime(2023, 7, 19, tzinfo=dt.UTC)
    assert evidence(["github"], old, NOW, stars=111_060) == [], "frp"
    assert evidence(["github"], recent, NOW, stars=58_623) == single, "serviette: a renamed repo"
    assert evidence(["github"], old, NOW, stars=900) == single
    assert evidence(["github"], None, NOW, stars=212_357) == single, "age unknown"


def test_repo_slug_is_not_accepted_as_a_product_name() -> None:
    from kbingest.checks.identity import slug_only_name

    prisma = ["Prisma is an ORM for Node.js.", "Prisma is a library."]
    assert slug_only_name("orm", ["github"], prisma), "prisma/orm must not be filed as 'orm'"
    assert slug_only_name("orm", ["github", "wikidata"], prisma) is None
    assert slug_only_name("uptime-kuma", ["github"], ["Uptime Kuma is a monitor."]) is None


# ------------------------------------------------------------------------- applied to drafts

CANDIDATE = Candidate("gh:o/memq", "MemQ", "https://github.com/o/memq", "https://memq.example",
                      None, 5.0, ["cncf", "github"], [])  # fmt: skip
FACTS = Facts(licenses=["MIT"], stars=1200, license_by_source={"github": {"MIT"}},
              created=NOW - dt.timedelta(days=900))  # fmt: skip


def output(**kw: object) -> TriageOutput:
    base: dict[str, object] = {
        "in_scope": True, "reason": "a cache", "category": "data/kv",
        "abstract": "A key-value cache.", "what_it_is": "MemQ keeps data in memory as a cache.",
        "confidence": 0.9,
    }  # fmt: skip
    return TriageOutput.model_validate(base | kw)


def check(draft: Draft, out: TriageOutput, candidate: Candidate = CANDIDATE,
          facts: Facts = FACTS, refs: list[Reference] | None = None) -> Draft:  # fmt: skip
    return apply_checks(
        draft, candidate, facts, out, readme=README,
        references=References(kb=refs or [], candidates=[]),
        denylist=load_denylist("domains: [bit.ly]"), now=NOW,
    )  # fmt: skip


DRAFT = Draft("gh:o/memq", "memq", "data/kv", "text", "draft", [])


def test_bad_outputs_are_quarantined() -> None:
    assert check(DRAFT, output()) == DRAFT, "a clean draft is untouched"

    invented = check(DRAFT, output(abstract="A cache serving 1,000,000 requests per second."))
    assert invented.status == "quarantined"
    assert invented.reasons == ["L3: number '1,000,000' is not in the source data"]

    disagreeing = Facts(licenses=["MIT", "SSPL-1.0"], license_by_source={
        "github": {"MIT"}, "wikidata": {"SSPL-1.0"}}, created=FACTS.created)  # fmt: skip
    assert check(DRAFT, output(), facts=disagreeing).status == "quarantined"

    shortened = Candidate("gh:o/memq", "MemQ", "https://github.com/o/memq", "https://bit.ly/memq",
                          None, 5.0, ["cncf", "github"], [])  # fmt: skip
    assert check(DRAFT, output(), candidate=shortened).status == "quarantined"

    lookalike = check(DRAFT, output(), refs=[Reference("KB entry memcq", ("memcq",), "a/memcq")])
    assert lookalike.reasons == ["L4: name 'MemQ' resembles KB entry memcq"]

    rejected = Draft("gh:o/memq", "memq", "data/kv", "text", "rejected", ["unknown category"])
    assert check(rejected, output(abstract="Serves 99 users.")) == rejected, "stays rejected"


def test_licence_normalisation() -> None:
    from kbingest.checks.licences import any_osi, normalise

    genid = "http://www.wikidata.org/.well-known/genid/f633ed79"  # Wikidata's "unknown value"
    assert normalise(["GPL-3.0", f"GPL-3.0-only;{genid}", "AGPL-3.0+"]) == {
        "GPL-3.0-only", "AGPL-3.0-or-later"
    }  # fmt: skip
    assert normalise(["GPL-3.0"]) == {"GPL-3.0"}, "GitHub doesn't say only / or-later"
    assert normalise(["⊘ Proprietary"]) == {"proprietary"}, "used to be dropped"
    # the Neo4j case from the first batch: same licence written two ways is not a disagreement
    assert (
        licence_disagreement({"github": {"GPL-3.0"}, "wikidata": {"GPL-3.0-only", genid}}) is None
    )
    assert any_osi(["Apache-2.0"]) and not any_osi(["BUSL-1.1", "SSPL-1.0"])
    assert any_osi(["AGPL-3.0"]) and not any_osi(["Apache-2.0;Commons-Clause"])


def test_open_source_claim_is_supported_by_an_osi_licence() -> None:
    claim = "An open-source metrics database."
    assert unsupported_claims(claim, ["a metrics database"], ["Apache-2.0"]) == []
    assert unsupported_claims(claim, ["a metrics database"], ["BUSL-1.1"]) == [
        "claim 'open-source' is not in the source data"
    ], "a source-available licence doesn't make it open source"
