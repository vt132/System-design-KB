"""One pull request per triage batch (docs/08 §8.3 L6, docs/10 M6-5).

1. `plan`: re-check the batch's stored answers against the current KB ($0, offline), keep the
   drafts that passed every check, assign the risk class, and write the title and description.
2. `check_base`: the local `kb/` must equal the one on the target branch, or the checks in step 1
   were made against something else.
3. `publish`: create the commit, branch and PR through GitHub's API. No local git is involved, and
   the commit's parent is the exact commit that step 2 compared with.

Nothing here merges. Text from candidates (names, notes) is data from the web, so in the
description it only appears as code: no links, no mentions, no formatting.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sqlite3
import tempfile
from collections import Counter
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from kbcore.loader import GENERATED_NAMES
from kbcore.validate import validate_kb
from kbingest.checks.identity import repo_path
from kbingest.checks.risk import Change, Verdict, classify_all
from kbingest.fetch.client import Fetcher
from kbingest.llm.workers.triage import Draft, load_candidate, reprocess
from kbingest.state import transaction, utcnow

API = "https://api.github.com"
# A neutral author: without one, GitHub would publish the token owner's name and email address.
AUTHOR = {"name": "kb ingest", "email": "kb-ingest@system-design-kb.invalid"}
MAX_BODY = 60_000  # GitHub refuses descriptions over 65,536 characters
MAX_NOTE = 160
_REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")


class PublishError(RuntimeError):
    """The PR can't be opened; the message says what to do."""


@dataclass(frozen=True)
class Plan:
    batch_id: int
    drafts: list[Draft]
    left_out: dict[str, int]  # why -> how many
    verdict: Verdict
    title: str
    body: str
    message: str  # commit message
    files: dict[str, str] = field(default_factory=dict)  # path in the repository -> text


@dataclass(frozen=True)
class PullRequest:
    number: int
    url: str


# ---------------------------------------------------------------------------------- planning


def plan(con: sqlite3.Connection, kb_root: Path, batch_id: int, only: Collection[str] = ()) -> Plan:
    """The PR for one collected batch. `only` picks entry ids, and is the only way to propose
    again something that an earlier PR already proposed."""
    _, drafts = reprocess(con, batch_id, kb_root)
    earlier = {r[0] for r in con.execute("SELECT subject FROM pull_request_items")}
    left_out: Counter[str] = Counter()
    chosen: list[Draft] = []
    for d in sorted(drafts, key=lambda d: d.rel_path):
        if only and d.entry_id not in only:
            left_out["not selected with --only"] += 1
        elif d.status != "draft":
            left_out[d.status] += 1
        elif not only and d.subject in earlier:
            left_out["already in an earlier PR"] += 1
        else:
            chosen.append(d)
    if missing := sorted(set(only) - {d.entry_id for d in chosen}):
        why = {d.entry_id: d.status for d in drafts}
        listed = ", ".join(f"{i} ({why.get(i, 'not in this batch')})" for i in missing)
        raise PublishError(f"can't propose: {listed}")
    if not chosen:
        counts = ", ".join(f"{n} {why}" for why, n in left_out.items()) or "no drafts"
        raise PublishError(f"batch {batch_id} has nothing to propose: {counts}")
    _validate_together(chosen, kb_root)

    files = {f"kb/{d.rel_path}": d.text for d in chosen}
    verdict = classify_all(Change(path, None, text) for path, text in files.items())
    model, prompt = con.execute(
        "SELECT model, prompt_version FROM llm_batches WHERE id = ?", (batch_id,)
    ).fetchone()
    noun = "stub" if len(chosen) == 1 else "stubs"
    title = f"Triage batch {batch_id}: {len(chosen)} new {noun}"
    return Plan(
        batch_id=batch_id,
        drafts=chosen,
        left_out=dict(left_out),
        verdict=verdict,
        title=title,
        body=_body(con, chosen, left_out, verdict, batch_id, model, prompt),
        message=(
            f"{title}\n\nWritten by {model} with prompt {prompt}, then checked by code "
            f"(docs/08 L1-L5).\nRisk class: {verdict.risk.label}.\n"
        ),
        files=files,
    )


def _validate_together(drafts: list[Draft], kb_root: Path) -> None:
    """`kb validate` on the KB plus exactly these files, as CI will see it."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "kb"
        shutil.copytree(kb_root, root, ignore=shutil.ignore_patterns(*GENERATED_NAMES))
        for d in drafts:
            target = root / d.rel_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(d.text, encoding="utf-8", newline="\n")
        if errors := validate_kb(root).errors:
            listed = "; ".join(f"{e.path}: {e.rule}: {e.message}" for e in errors[:5])
            raise PublishError(f"the KB with these drafts has {len(errors)} errors: {listed}")


def _code(text: str) -> str:
    """Untrusted text as inline code in a table cell."""
    return "`" + re.sub(r"[`|\s]+", " ", text).strip()[:MAX_NOTE] + "`"


def _body(
    con: sqlite3.Connection,
    drafts: list[Draft],
    left_out: Mapping[str, int],
    verdict: Verdict,
    batch_id: int,
    model: str,
    prompt: str,
) -> str:
    head = [
        f"New stub entries from triage batch {batch_id}, written by `{model}` with prompt "
        f"`{prompt}`. No person has checked the text, so every entry is `reviewed: false`.",
        "",
        f"**Risk class: {verdict.risk.label}** (docs/08 L6). Automatic merging is not switched "
        "on, so a person merges this PR either way.",
        *(f"- {r}" for r in verdict.reasons),
        "",
        "Every draft passed the injection, grounding, identity and serve-safe checks (docs/08 "
        "L1-L5), and the KB with all of them added passes `kb validate`.",
        "",
        "To undo the whole batch, revert this PR.",
        "",
    ]
    if left_out:
        head += ["Left out: " + ", ".join(f"{n} {why}" for why, n in left_out.items()) + ".", ""]
    head += ["| Entry | Repository | Listed by | Notes |", "|---|---|---|---|"]
    rows = []
    for d in drafts:
        c = load_candidate(con, d.subject)
        repo = repo_path(c.repo_url) if c else None
        notes = "<br>".join(_code(r) for r in d.reasons)
        listed = ", ".join(c.sources) if c else ""
        rows.append((f"| `{d.category}/{d.entry_id}` | {_code(repo) if repo else '-'} | {listed}",
                     notes or "-"))  # fmt: skip
    body = "\n".join([*head, *(f"{start} | {notes} |" for start, notes in rows)]) + "\n"
    if len(body) > MAX_BODY:
        short = [f"{start} | {'yes' if notes != '-' else '-'} |" for start, notes in rows]
        body = "\n".join([*head, *short]) + "\n\nThe notes are in `kb ingest drafts --out`.\n"
    return body


# ---------------------------------------------------------------------------------- publishing


@dataclass
class GitHub:
    fetcher: Fetcher
    token: str
    repo: str  # owner/name

    def __post_init__(self) -> None:
        if not _REPO.fullmatch(self.repo):
            raise PublishError(f"not a GitHub repository (owner/name): {self.repo!r}")

    def call(
        self, method: str, path: str, payload: object = None, *, ok: Collection[int] = ()
    ) -> tuple[int, Any]:
        """(status, answer) of an API call. Statuses other than 2xx and `ok` raise."""
        status, body = self.fetcher.request_json(
            method,
            f"{API}/repos/{self.repo}/{path}",
            payload,
            {
                "authorization": f"bearer {self.token}",
                "accept": "application/vnd.github+json",
                "x-github-api-version": "2022-11-28",
            },
        )
        if not 200 <= status < 300 and status not in ok:
            message = body.get("message") if isinstance(body, dict) else None
            hint = (
                ": the token needs write access to contents and pull requests"
                if status in (401, 403, 404) and method == "POST"
                else ""
            )
            raise PublishError(f"GitHub: {method} {path}: HTTP {status} {message or ''}{hint}")
        return status, body


@dataclass(frozen=True)
class Base:
    branch: str
    commit: str
    tree: str


def check_base(gh: GitHub, kb_root: Path, branch: str = "main") -> Base:
    """The target branch, if its `kb/` equals the local one; otherwise PublishError."""
    commit = gh.call("GET", f"git/ref/heads/{branch}")[1]["object"]["sha"]
    tree = gh.call("GET", f"git/commits/{commit}")[1]["tree"]["sha"]
    listing = gh.call("GET", f"git/trees/{tree}?recursive=1")[1]
    if listing.get("truncated"):
        raise PublishError("GitHub's file list is incomplete, so kb/ can't be compared")
    theirs = {
        e["path"]: e["sha"]
        for e in listing["tree"]
        if e["type"] == "blob" and e["path"].startswith("kb/")
    }
    ours = {
        "kb/" + p.relative_to(kb_root).as_posix(): p.read_bytes()
        for p in kb_root.rglob("*")
        if p.is_file() and p.name not in GENERATED_NAMES
    }
    differing = sorted(
        path
        for path in theirs.keys() | ours.keys()
        if path not in ours or theirs.get(path) not in _blob_ids(ours[path])
    )
    if differing:
        raise PublishError(
            f"the local kb/ differs from {branch} on GitHub in {len(differing)} files "
            f"(e.g. {differing[0]}): switch to an up-to-date {branch} first"
        )
    return Base(branch, commit, tree)


def _blob_ids(data: bytes) -> set[str]:
    """Git's id for a file, as it is and with the line endings git stores (Windows checkouts)."""
    return {
        hashlib.sha1(b"blob %d\0" % len(d) + d, usedforsecurity=False).hexdigest()
        for d in (data, data.replace(b"\r\n", b"\n"))
    }


def publish(con: sqlite3.Connection, gh: GitHub, base: Base, p: Plan) -> PullRequest:
    tree = gh.call(
        "POST",
        "git/trees",
        {
            "base_tree": base.tree,
            "tree": [
                {"path": path, "mode": "100644", "type": "blob", "content": text}
                for path, text in p.files.items()
            ],
        },
    )[1]["sha"]
    commit = gh.call(
        "POST",
        "git/commits",
        {"message": p.message, "tree": tree, "parents": [base.commit], "author": AUTHOR,
         "committer": AUTHOR},
    )[1]["sha"]  # fmt: skip
    # Up to here nothing is visible on GitHub. The record comes first, so that an interruption
    # below leads to `finish`, not to a second PR.
    branch = f"ingest/triage-{p.batch_id}-{commit[:8]}"
    with transaction(con):
        pr_id = con.execute(
            "INSERT INTO pull_requests (batch_id, repo, base, branch, commit_sha, risk, title, "
            "body, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (p.batch_id, gh.repo, base.branch, branch, commit, p.verdict.risk.label, p.title,
             p.body, utcnow()),
        ).lastrowid  # fmt: skip
        con.executemany(
            "INSERT INTO pull_request_items VALUES (?, ?)", [(pr_id, d.subject) for d in p.drafts]
        )
    assert pr_id is not None
    return finish(con, gh, pr_id)


def unfinished(con: sqlite3.Connection, repo: str) -> int | None:
    row = con.execute(
        "SELECT id FROM pull_requests WHERE number IS NULL AND repo = ? ORDER BY id LIMIT 1",
        (repo,),
    ).fetchone()
    return int(row[0]) if row else None


def finish(con: sqlite3.Connection, gh: GitHub, pr_id: int) -> PullRequest:
    """Create the branch and the PR of a recorded plan, skipping what already exists."""
    base, branch, commit, title, body = con.execute(
        "SELECT base, branch, commit_sha, title, body FROM pull_requests WHERE id = ?", (pr_id,)
    ).fetchone()
    owner = gh.repo.split("/")[0]
    found = gh.call("GET", f"pulls?state=all&head={owner}:{branch}")[1]
    if not found:
        _create_branch(con, gh, pr_id, branch, commit)
        created = gh.call(
            "POST",
            "pulls",
            {"title": title, "head": branch, "base": base, "body": body},
        )[1]
        found = [created]
    pr = PullRequest(int(found[0]["number"]), str(found[0]["html_url"]))
    con.execute(
        "UPDATE pull_requests SET number = ?, url = ? WHERE id = ?", (pr.number, pr.url, pr_id)
    )
    return pr


def _create_branch(
    con: sqlite3.Connection, gh: GitHub, pr_id: int, branch: str, commit: str
) -> None:
    status, answer = gh.call(
        "POST", "git/refs", {"ref": f"refs/heads/{branch}", "sha": commit}, ok={422}
    )
    if status != 422:
        return
    status, ref = gh.call("GET", f"git/ref/heads/{branch}", ok={404})
    if status == 200 and ref["object"]["sha"] == commit:
        return  # an interrupted run got this far
    # Usually GitHub has cleaned up the commit, because no branch pointed to it.
    con.execute("DELETE FROM pull_requests WHERE id = ?", (pr_id,))
    raise PublishError(
        f"GitHub refused the branch {branch} ({json.dumps(answer.get('message'))}); its record "
        "was removed, so run the command again to start over"
    )
