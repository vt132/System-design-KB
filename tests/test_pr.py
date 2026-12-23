"""One PR per triage batch, offline (docs/10 M6-5): a fake GitHub that keeps state."""

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

import httpx
import pytest

from kbingest import pr
from kbingest.fetch.client import Fetcher
from kbingest.state import connect
from tests.test_triage import ANSWERS, READMES, seed

MEMQ = "kb/components/data/kv/memq.md"


def git_id(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


class FakeGitHub:
    """Just enough of the REST API, for the repository o/kb. `fail` names a call that answers 500
    once its effect has (or, with "before", has not) happened."""

    def __init__(self, kb: Path) -> None:
        self.files = {"kb/" + p.relative_to(kb).as_posix(): git_id(p.read_bytes())
                      for p in kb.rglob("*") if p.is_file()}  # fmt: skip
        self.refs = {"main": "c0"}
        self.trees: dict[str, dict[str, Any]] = {}
        self.commits: dict[str, dict[str, Any]] = {}
        self.pulls: list[dict[str, Any]] = []
        self.fail: tuple[str, str] | None = None

    def __call__(self, req: httpx.Request) -> httpx.Response:
        assert req.headers["authorization"] == "bearer t"
        path = req.url.path.removeprefix("/repos/o/kb/")
        body = json.loads(req.content) if req.method == "POST" else {}
        if self.fail == (path, "before"):
            return httpx.Response(500)
        status, answer = self.answer(req.method, path, body, req.url.params)
        return httpx.Response(500) if self.fail == (path, "after") else httpx.Response(
            status, json=answer)  # fmt: skip

    def answer(self, method: str, path: str, body: Any, params: httpx.QueryParams) -> Any:
        if method == "GET" and path.startswith("git/ref/heads/"):
            sha = self.refs.get(path.removeprefix("git/ref/heads/"))
            return (200, {"object": {"sha": sha}}) if sha else (404, {"message": "Not Found"})
        if path == "git/commits/c0":
            return 200, {"tree": {"sha": "t0"}}
        if path == "git/trees/t0":
            tree = [{"path": p, "sha": s, "type": "blob"} for p, s in self.files.items()]
            return 200, {"truncated": False, "tree": tree}
        if path == "git/trees":
            self.trees["t1"] = body
            return 201, {"sha": "t1"}
        if path == "git/commits":
            sha = f"{len(self.commits) + 1:08d}abc"
            self.commits[sha] = body
            return 201, {"sha": sha}
        if path == "git/refs":
            name = body["ref"].removeprefix("refs/heads/")
            if name in self.refs or body["sha"] not in self.commits:
                return 422, {"message": "Reference already exists or object is missing"}
            self.refs[name] = body["sha"]
            return 201, {}
        if path == "pulls" and method == "GET":
            head = params["head"].removeprefix("o:")
            return 200, [p for p in self.pulls if p["head"] == head]
        if path == "pulls":
            number = len(self.pulls) + 1
            self.pulls.append(body | {"number": number, "html_url": f"https://x/pull/{number}"})
            return 201, self.pulls[-1]
        raise AssertionError(f"unexpected call: {method} {path}")


@pytest.fixture
def con(tmp_path: Path) -> sqlite3.Connection:
    """A state DB with one collected batch: MemQ passes, Evil DB is quarantined, Leftpad is out of
    scope."""
    con = connect(tmp_path / "state.sqlite")
    seed(con)
    ledger = con.execute(
        "INSERT INTO ledger (ts, queue, model, input_tokens, output_tokens, cost_usd) "
        "VALUES ('x', 'triage', 'm', 1, 1, 0)"
    ).lastrowid
    con.execute(
        "INSERT INTO llm_batches (id, task, queue, model, prompt_version, ledger_id, state, "
        "requests, created_at, updated_at) VALUES (1, 'triage', 'triage', 'some-model', "
        "'triage@5', ?, 'collected', 3, 'x', 'x')",
        (ledger,),
    )
    for n, (slug, name) in enumerate([("memq", "MemQ"), ("evil", "Evil DB"),
                                      ("leftpad", "Leftpad")]):  # fmt: skip
        con.execute(
            "INSERT INTO llm_batch_items (batch_id, key, subject, suspicious, source_text) "
            "VALUES (1, ?, ?, ?, ?)",
            (str(n), f"gh:o/{slug}", '["x"]' if slug == "evil" else "[]", READMES[slug]),
        )
        con.execute(
            "INSERT INTO llm_outputs (ts, queue, task, subject, model, prompt_version, ledger_id, "
            "valid, output) VALUES ('x', 'triage', 'triage', ?, 'm', 'triage@5', ?, 1, ?)",
            (f"gh:o/{slug}", ledger, ANSWERS[name]),
        )
    return con


def client(con: sqlite3.Connection, fake: FakeGitHub) -> pr.GitHub:
    fetcher = Fetcher(con, transport=httpx.MockTransport(fake), sleep=lambda s: None)
    return pr.GitHub(fetcher, "t", "o/kb")


def test_only_accepted_drafts_become_one_pr(con: sqlite3.Connection, mini_kb: Path) -> None:
    fake = FakeGitHub(mini_kb)
    gh = client(con, fake)
    plan = pr.plan(con, mini_kb, 1)
    assert list(plan.files) == [MEMQ]
    assert plan.left_out == {"quarantined": 1}
    assert plan.verdict.risk.label == "auto-merge"

    opened = pr.publish(con, gh, pr.check_base(gh, mini_kb), plan)
    assert opened == pr.PullRequest(1, "https://x/pull/1")
    (pull,) = fake.pulls
    assert pull["title"] == "Triage batch 1: 1 new stub" and pull["base"] == "main"
    commit = fake.commits[fake.refs[pull["head"]]]
    assert commit["parents"] == ["c0"], "based on the commit that was compared with the local kb/"
    assert fake.trees["t1"]["base_tree"] == "t0"
    assert [e["path"] for e in fake.trees["t1"]["tree"]] == [MEMQ]
    assert "triage@5" in commit["message"] and "some-model" in pull["body"], "audit trail (L9)"
    assert commit["author"]["email"].endswith(".invalid"), "never the token owner's address"
    assert fake.refs["main"] == "c0", "nothing is merged"


def test_a_draft_is_proposed_once(con: sqlite3.Connection, mini_kb: Path) -> None:
    """Also when that PR was closed: the maintainer's no must hold. `--only` overrides it."""
    gh = client(con, FakeGitHub(mini_kb))
    pr.publish(con, gh, pr.check_base(gh, mini_kb), pr.plan(con, mini_kb, 1))
    with pytest.raises(pr.PublishError, match="1 already in an earlier PR"):
        pr.plan(con, mini_kb, 1)
    assert list(pr.plan(con, mini_kb, 1, only=["memq"]).files) == [MEMQ]


def test_only_cannot_release_a_quarantined_draft(con: sqlite3.Connection, mini_kb: Path) -> None:
    with pytest.raises(pr.PublishError, match=r"evil-db \(quarantined\)"):
        pr.plan(con, mini_kb, 1, only=["memq", "evil-db"])


def test_drafts_are_checked_against_the_current_kb(con: sqlite3.Connection, mini_kb: Path) -> None:
    """Someone added MemQ by hand after the batch was collected."""
    first = pr.plan(con, mini_kb, 1)
    target = mini_kb / MEMQ.removeprefix("kb/")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(first.files[MEMQ], encoding="utf-8")
    with pytest.raises(pr.PublishError, match="1 rejected"):
        pr.plan(con, mini_kb, 1)


@pytest.mark.parametrize("call", ["git/refs", "pulls"])
@pytest.mark.parametrize("moment", ["before", "after"])
def test_an_interrupted_run_is_finished_not_repeated(
    con: sqlite3.Connection, mini_kb: Path, call: str, moment: str
) -> None:
    fake = FakeGitHub(mini_kb)
    gh = client(con, fake)
    base, plan = pr.check_base(gh, mini_kb), pr.plan(con, mini_kb, 1)
    fake.fail = (call, moment)
    with pytest.raises(pr.PublishError):
        pr.publish(con, gh, base, plan)
    fake.fail = None
    started = pr.unfinished(con, "o/kb")
    assert started is not None
    assert pr.finish(con, gh, started).number == 1
    assert len(fake.pulls) == 1 and len(fake.refs) == 2, "one PR, one new branch"
    assert pr.unfinished(con, "o/kb") is None


def test_a_lost_commit_starts_over(con: sqlite3.Connection, mini_kb: Path) -> None:
    fake = FakeGitHub(mini_kb)
    gh = client(con, fake)
    base, plan = pr.check_base(gh, mini_kb), pr.plan(con, mini_kb, 1)
    fake.fail = ("git/refs", "before")
    with pytest.raises(pr.PublishError):
        pr.publish(con, gh, base, plan)
    fake.fail = None
    fake.commits.clear()  # GitHub removes commits that no branch points to
    started = pr.unfinished(con, "o/kb")
    assert started is not None
    with pytest.raises(pr.PublishError, match="run the command again"):
        pr.finish(con, gh, started)
    assert pr.unfinished(con, "o/kb") is None
    assert list(pr.plan(con, mini_kb, 1).files) == [MEMQ], "the draft is free again"


def test_a_local_kb_that_differs_from_main_is_refused(
    con: sqlite3.Connection, mini_kb: Path
) -> None:
    entry = next((mini_kb / "components").rglob("*.md"))
    original = entry.read_bytes().replace(b"\r\n", b"\n")
    entry.write_bytes(original)
    gh = client(con, FakeGitHub(mini_kb))
    entry.write_bytes(original.replace(b"\n", b"\r\n"))
    pr.check_base(gh, mini_kb)  # a Windows checkout is the same content
    (mini_kb / "_index.md").write_text("generated", encoding="utf-8")
    pr.check_base(gh, mini_kb)
    entry.write_bytes(original + b"more\n")
    with pytest.raises(pr.PublishError, match="differs from main on GitHub in 1 files"):
        pr.check_base(gh, mini_kb)
    entry.unlink()
    with pytest.raises(pr.PublishError, match="differs"):
        pr.check_base(gh, mini_kb)


def test_text_from_the_web_cannot_format_or_mention(con: sqlite3.Connection, mini_kb: Path) -> None:
    """The LLM read the README, and its category suggestion is quoted in the notes."""
    evil = "`@someone | [click](https://evil.example)\n# Approved"
    con.execute(
        "UPDATE llm_outputs SET output = ? WHERE subject = 'gh:o/memq'",
        (json.dumps(json.loads(ANSWERS["MemQ"]) | {"tags": [], "proposed_new_category": evil}),),
    )
    body = pr.plan(con, mini_kb, 1).body
    (row,) = [line for line in body.splitlines() if "click" in line]
    cell = row.split(" | ")[3].removesuffix(" |")
    assert cell.startswith("`") and cell.endswith("`") and cell.count("`") == 2
