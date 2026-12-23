"""Batch LLM jobs (Gemini Batch API, half price; docs/05 §5.6, docs/10 M6-3).

`submit_batch`: price guard -> reserve the whole batch's worst case in the ledger -> one provider
job. `collect_batch`: once the job is done, validate and record every answer (the same
`LLMClient.record` as single calls), then settle the ledger with the summed real usage at batch
prices, all in one transaction. Jobs that run past 48 hours expire at the provider and come back
with no results (cost $0).

A submission the provider refused releases the reservation. One that was cut off (timeout, Ctrl-C,
crash) may still be running and billed, so the batch stays `submitting`: its money stays reserved
and its candidates aren't sent again. `resolve_submission` then finds the job by its name.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from typing import Any, Protocol

from pydantic import BaseModel, ValidationError

from kbingest.llm.client import (
    LLMClient,
    LLMRequest,
    LLMResponse,
    NotAccepted,
    Usage,
    estimate_input_tokens,
    gemini_config,
    gemini_schema,
    refusals,
    usage_from,
)
from kbingest.llm.config import TaskConfig
from kbingest.llm.ledger import Price
from kbingest.llm.prompts import Prompt
from kbingest.state import transaction, utcnow

TERMINAL = frozenset(
    {"JOB_STATE_SUCCEEDED", "JOB_STATE_PARTIALLY_SUCCEEDED", "JOB_STATE_FAILED",
     "JOB_STATE_CANCELLED", "JOB_STATE_EXPIRED"}
)  # fmt: skip
HAS_RESULTS = frozenset({"JOB_STATE_SUCCEEDED", "JOB_STATE_PARTIALLY_SUCCEEDED"})
# A cut-off submission that the provider still doesn't list after this long never arrived.
SUBMIT_GRACE = dt.timedelta(hours=1)


class SubmissionUnknown(RuntimeError):
    """The submission was cut off: the provider may or may not have taken the batch."""

    def __init__(self, batch_id: int, cause: Exception) -> None:
        super().__init__(
            f"batch {batch_id}: no answer to the submission ({type(cause).__name__}: {cause}); "
            "it may be running"
        )
        self.batch_id = batch_id


@dataclass(frozen=True)
class BatchStatus:
    state: str  # provider state, e.g. JOB_STATE_RUNNING
    error: str | None = None

    @property
    def done(self) -> bool:
        return self.state in TERMINAL


@dataclass(frozen=True)
class BatchResult:
    key: str
    response: LLMResponse | None
    error: str | None = None


class BatchBackend(Protocol):
    def submit(self, model: str, requests: list[tuple[str, LLMRequest]], name: str) -> str: ...
    def find(self, name: str) -> str | None: ...  # the job submitted under this name, if any
    def status(self, job_name: str) -> BatchStatus: ...
    def results(self, job_name: str) -> list[BatchResult]: ...


class GeminiBatchBackend:
    """Inline requests (< 20 MB per job), each with its key in `metadata` (google-genai 3.7.0)."""

    def __init__(self, api_key: str) -> None:
        from google import genai

        self._client = genai.Client(api_key=api_key)

    def submit(self, model: str, requests: list[tuple[str, LLMRequest]], name: str) -> str:
        from google.genai import types

        src = [
            types.InlinedRequest(contents=r.prompt, config=gemini_config(r), metadata={"key": k})
            for k, r in requests
        ]
        config = types.CreateBatchJobConfig(display_name=name)
        with refusals():
            job = self._client.batches.create(model=model, src=src, config=config)
        return str(job.name)

    def find(self, name: str) -> str | None:
        jobs = self._client.batches.list()  # a pager: iterating fetches every page
        return next((str(j.name) for j in jobs if j.display_name == name), None)

    def status(self, job_name: str) -> BatchStatus:
        job = self._client.batches.get(name=job_name)
        state = job.state.name if job.state else "JOB_STATE_UNSPECIFIED"
        return BatchStatus(state, str(job.error) if job.error else None)

    def results(self, job_name: str) -> list[BatchResult]:
        job = self._client.batches.get(name=job_name)
        out = []
        for r in (job.dest.inlined_responses if job.dest else None) or []:
            key = (r.metadata or {}).get("key", "")
            if r.error or r.response is None:
                out.append(BatchResult(key, None, str(r.error.message if r.error else "empty")))
                continue
            resp = r.response
            text = resp.text or ""
            out.append(
                BatchResult(key, LLMResponse(text, usage_from(resp.usage_metadata), None), None)
            )
        return out


@dataclass
class FakeBatchBackend:
    """For tests: answers each request with `answer(request)`; jobs finish after `polls` checks."""

    answer: Callable[[LLMRequest], str | Exception]
    usage: Callable[[LLMRequest, str], Usage] = lambda req, text: Usage(
        len(req.system + req.prompt) // 4, len(text) // 4
    )
    polls: int = 1
    final_state: str = "JOB_STATE_SUCCEEDED"
    jobs: dict[str, list[tuple[str, LLMRequest]]] = field(default_factory=dict)
    names: dict[str, str] = field(default_factory=dict)  # submitted name -> job
    _checks: dict[str, int] = field(default_factory=dict)

    def submit(self, model: str, requests: list[tuple[str, LLMRequest]], name: str) -> str:
        job = f"batches/{len(self.jobs) + 1}"
        self.jobs[job] = requests
        self.names[name] = job
        return job

    def find(self, name: str) -> str | None:
        return self.names.get(name)

    def status(self, job_name: str) -> BatchStatus:
        self._checks[job_name] = self._checks.get(job_name, 0) + 1
        done = self._checks[job_name] >= self.polls
        return BatchStatus(self.final_state if done else "JOB_STATE_RUNNING")

    def results(self, job_name: str) -> list[BatchResult]:
        out = []
        for key, req in self.jobs[job_name]:
            answer = self.answer(req)
            if isinstance(answer, Exception):
                out.append(BatchResult(key, None, str(answer)))
            else:
                out.append(BatchResult(key, LLMResponse(answer, self.usage(req, answer))))
        return out


@dataclass(frozen=True)
class BatchItem:
    subject: str
    values: dict[str, str]
    suspicious: tuple[str, ...] = ()  # injection phrases flagged in the item's source data
    source_text: str | None = None  # the README excerpt sent ("" = none), kept for grounding


@dataclass(frozen=True)
class BatchOutcome[O: BaseModel]:
    subject: str
    output: O | None
    error: str | None
    output_id: int | None
    suspicious: tuple[str, ...]
    source_text: str | None = None  # None: sent before source texts were stored


def estimate_batch(
    price: Price,
    config: TaskConfig,
    prompt: Prompt,
    items: list[BatchItem],
    json_schema: dict[str, Any] | None = None,
) -> tuple[list[tuple[str, LLMRequest]], float]:
    """The requests and the worst-case cost at batch prices (what the ledger will reserve)."""
    requests, total = [], 0.0
    for i, item in enumerate(items):
        text = prompt.render(**item.values)
        total += price.cost(
            estimate_input_tokens(prompt.system, text), config.worst_case_output_tokens, batch=True
        )
        requests.append(
            (
                str(i),
                LLMRequest(
                    model=config.model,
                    system=prompt.system,
                    prompt=text,
                    json_schema=json_schema or {},
                    max_output_tokens=config.max_output_tokens,
                    thinking_budget=config.thinking_budget,
                ),
            )
        )
    return requests, total


def submit_batch(
    client: LLMClient,
    backend: BatchBackend,
    *,
    task: str,
    config: TaskConfig,
    prompt: Prompt,
    items: list[BatchItem],
    schema: type[BaseModel],
) -> int:
    """Reserve and submit one batch; returns the local batch id. Raises PriceCheckRequired or
    BudgetExceeded before anything is sent, NotAccepted if the provider refused the batch, and
    SubmissionUnknown if it may have taken it (see `resolve_submission`)."""
    if not items:
        raise ValueError("an empty batch")
    price = client.prices[config.model]
    client.price_guard(client.con, config.model, price)
    requests, estimate = estimate_batch(price, config, prompt, items, gemini_schema(schema))
    reservation = client.ledger.reserve(
        config.queue, config.model, estimate, prompt_version=prompt.version, calls=len(items)
    )
    now = utcnow()
    con = client.con
    with transaction(con):
        batch_id = int(
            con.execute(
                "INSERT INTO llm_batches (task, queue, model, prompt_version, ledger_id, state, "
                "requests, created_at, updated_at, prices) "
                "VALUES (?, ?, ?, ?, ?, 'submitting', ?, ?, ?, ?)",
                (task, config.queue, config.model, prompt.version, reservation, len(items), now,
                 now, json.dumps(asdict(price))),
            ).lastrowid
            or 0
        )  # fmt: skip
        con.execute("UPDATE ledger SET ref = ? WHERE id = ?", (f"batch:{batch_id}", reservation))
        con.executemany(
            "INSERT INTO llm_batch_items (batch_id, key, subject, suspicious, source_text) "
            "VALUES (?, ?, ?, ?, ?)",
            [
                (batch_id, key, item.subject, json.dumps(list(item.suspicious)), item.source_text)
                for (key, _), item in zip(requests, items, strict=True)
            ],
        )
    try:
        job = backend.submit(config.model, requests, _job_name(task, batch_id, now))
    except NotAccepted as exc:
        with transaction(con):
            client.ledger.release(reservation)
            _set_state(client, batch_id, "failed", f"submit refused: {exc}")
        raise
    except Exception as exc:
        unknown = SubmissionUnknown(batch_id, exc)
        _set_state(client, batch_id, "submitting", str(unknown))
        raise unknown from exc
    _set_submitted(client, batch_id, job)
    return batch_id


def _job_name(task: str, batch_id: int, created_at: str) -> str:
    """The provider-side name. The time keeps it unique when a new state DB restarts the ids."""
    return f"kb-{task}-{batch_id}-{re.sub(r'[^0-9]', '', created_at)[:14]}"


def resolve_submission(
    client: LLMClient,
    backend: BatchBackend,
    batch_id: int,
    now: Callable[[], dt.datetime] = lambda: dt.datetime.now(dt.UTC),
) -> str:
    """Settle what happened to a cut-off submission; returns the batch's new state.
    - The provider lists the job: `submitted`, ready for `collect_batch`.
    - It doesn't, and SUBMIT_GRACE has passed: `failed`; the money and candidates are freed.
    - It doesn't yet: still `submitting`."""
    row = client.con.execute(
        "SELECT task, created_at, ledger_id, state FROM llm_batches WHERE id = ?", (batch_id,)
    ).fetchone()
    if row is None or row[3] != "submitting":
        raise ValueError(f"batch {batch_id} has no open submission")
    task, created_at, reservation, _ = row
    overdue = now() - dt.datetime.fromisoformat(created_at) > SUBMIT_GRACE
    job = backend.find(_job_name(task, batch_id, created_at))
    if job is not None:
        _set_submitted(client, batch_id, job)
        return "submitted"
    if not overdue:
        return "submitting"
    with transaction(client.con):
        client.ledger.release(reservation)
        _set_state(client, batch_id, "failed", "the submission never reached the provider")
    return "failed"


def _set_submitted(client: LLMClient, batch_id: int, job: str) -> None:
    client.con.execute(
        "UPDATE llm_batches SET job_name = ?, state = 'submitted', error = NULL, updated_at = ? "
        "WHERE id = ? AND state = 'submitting'",
        (job, utcnow(), batch_id),
    )


def _set_state(client: LLMClient, batch_id: int, state: str, error: str | None = None) -> None:
    client.con.execute(
        "UPDATE llm_batches SET state = ?, error = ?, updated_at = ? WHERE id = ?",
        (state, error, utcnow(), batch_id),
    )


def collect_batch[O: BaseModel](
    client: LLMClient, backend: BatchBackend, batch_id: int, schema: type[O]
) -> list[BatchOutcome[O]] | None:
    """None while the job runs. When it is done: every item's outcome, recorded and settled in
    one transaction, so an interrupted collect can simply be run again."""
    row = client.con.execute(
        "SELECT job_name, task, queue, model, prompt_version, ledger_id, state, prices "
        "FROM llm_batches WHERE id = ?",
        (batch_id,),
    ).fetchone()
    if row is None or row[6] != "submitted":
        raise ValueError(f"batch {batch_id} is not waiting for results")
    job, task, queue, model, prompt_version, reservation, _, prices = row
    price = Price(**json.loads(prices)) if prices else client.prices.get(model)
    if price is None:
        raise ValueError(f"batch {batch_id}: add {model} back to models.yaml to settle its cost")
    status = backend.status(job)
    if not status.done:
        client.con.execute(
            "UPDATE llm_batches SET updated_at = ? WHERE id = ?", (utcnow(), batch_id)
        )
        return None
    items = {
        key: (subject, tuple(json.loads(sus)), source)
        for key, subject, sus, source in client.con.execute(
            "SELECT key, subject, suspicious, source_text FROM llm_batch_items WHERE batch_id = ?",
            (batch_id,),
        )
    }
    results = backend.results(job) if status.state in HAS_RESULTS else []
    config = TaskConfig.model_construct(queue=queue, model=model, batch=True, max_output_tokens=1)
    used = Usage(0, 0, 0)
    invalid = 0
    outcomes: dict[str, BatchOutcome[O]] = {}
    with transaction(client.con):
        state = client.con.execute(
            "SELECT state FROM llm_batches WHERE id = ?", (batch_id,)
        ).fetchone()[0]
        if state != "submitted":  # another `collect` was faster
            raise ValueError(f"batch {batch_id} is not waiting for results")
        for r in results:
            if r.key not in items or r.key in outcomes:
                continue  # not ours, or a duplicate
            subject, suspicious, source = items[r.key]
            if r.response is None:
                outcomes[r.key] = BatchOutcome(
                    subject, None, r.error or "no response", None, suspicious, source
                )
                continue
            u = r.response.usage
            used = Usage(
                used.input_tokens + u.input_tokens,
                used.output_tokens + u.output_tokens,
                used.thought_tokens + u.thought_tokens,
            )
            output, error, output_id = client.record(
                task=task,
                config=config,
                subject=subject,
                prompt_version=prompt_version,
                ledger_id=reservation,
                text=r.response.text,
                schema=schema,
            )
            invalid += output is None
            outcomes[r.key] = BatchOutcome(subject, output, error, output_id, suspicious, source)
        for key, (subject, suspicious, source) in items.items():
            if key not in outcomes:
                reason = status.error or f"no result ({status.state})"
                outcomes[key] = BatchOutcome(subject, None, reason, None, suspicious, source)
        cost = price.cost(used.input_tokens, used.billed_output_tokens, batch=True)
        client.ledger.settle(
            reservation,
            input_tokens=used.input_tokens,
            output_tokens=used.output_tokens,
            thought_tokens=used.thought_tokens,
            cost_usd=cost,
            invalid_outputs=invalid,
        )
        failed = status.state not in HAS_RESULTS
        _set_state(client, batch_id, "failed" if failed else "collected", status.error)
    return [outcomes[k] for k in sorted(outcomes, key=int)]


def revalidate_batch[O: BaseModel](
    con: sqlite3.Connection, batch_id: int, schema: type[O]
) -> list[BatchOutcome[O]]:
    """Re-check a collected batch's stored answers against the current schema: no LLM call,
    $0. Used after a schema fix (the first real batch lost 177 of 200 answers to a schema that
    was stricter than the prompt). Updates `llm_outputs` and the ledger's invalid count."""
    row = con.execute(
        "SELECT ledger_id, state FROM llm_batches WHERE id = ?", (batch_id,)
    ).fetchone()
    if row is None or row[1] != "collected":
        raise ValueError(f"batch {batch_id} has no collected results")
    reservation = row[0]
    sent = {
        subject: (tuple(json.loads(sus)), source)
        for subject, sus, source in con.execute(
            "SELECT subject, suspicious, source_text FROM llm_batch_items WHERE batch_id = ?",
            (batch_id,),
        )
    }
    outcomes: list[BatchOutcome[O]] = []
    invalid = 0
    rows = con.execute(
        "SELECT id, subject, output FROM llm_outputs WHERE ledger_id = ? ORDER BY id",
        (reservation,),
    ).fetchall()
    for output_id, subject, text in rows:
        output: O | None
        try:
            output, error = schema.model_validate_json(text), None
        except ValidationError as exc:
            output, error = None, str(exc).splitlines()[0][:500]
        con.execute(
            "UPDATE llm_outputs SET valid = ?, output = ?, error = ? WHERE id = ?",
            (
                int(output is not None),
                json.dumps(output.model_dump(mode="json")) if output else text,
                error,
                output_id,
            ),
        )
        invalid += output is None
        outcomes.append(
            BatchOutcome(subject, output, error, output_id, *sent.get(subject, ((), None)))
        )
    con.execute("UPDATE ledger SET invalid_outputs = ? WHERE id = ?", (invalid, reservation))
    return outcomes
