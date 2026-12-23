"""The single way to call an LLM (docs/04 §4.7, docs/08 L2, docs/10 M6-1).

`LLMClient.call` always runs the same steps:
0. require a recent, successful live price check for the model (`pricing.py`; PriceCheckRequired);
1. estimate the worst-case cost and *reserve* it in the ledger (BudgetExceeded: nothing is sent);
2. call the backend with a JSON schema and no tools (workers only return structured data);
3. validate the output with the Pydantic schema (Gemini does not enforce string lengths);
4. *settle* the ledger with the real usage, valid or not, and record the output with its prompt
   version in `llm_outputs`.
A backend error before an answer releases the reservation.

Backends: `GeminiBackend` (google-genai) and `FakeBackend` (tests; never touches the network).
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Protocol

from pydantic import BaseModel, ValidationError

from kbingest.llm.config import TaskConfig
from kbingest.llm.ledger import Ledger, Price
from kbingest.llm.pricing import require_current_prices
from kbingest.llm.prompts import Prompt
from kbingest.state import utcnow

# JSON-Schema keywords Gemini structured output documents as supported (spike M6-0). Others are
# dropped before sending; the Pydantic schema re-checks them on the way back.
GEMINI_SCHEMA_KEYS = frozenset(
    {"type", "properties", "required", "additionalProperties", "items", "prefixItems", "enum",
     "format", "minimum", "maximum", "minItems", "maxItems", "anyOf", "$ref", "$defs"}
)  # fmt: skip
CHARS_PER_TOKEN_FLOOR = 3  # conservative: real text averages ~4 characters per token
INPUT_MARGIN_TOKENS = 100


def gemini_schema(model: type[BaseModel]) -> dict[str, Any]:
    """The model's JSON schema reduced to the keywords Gemini supports."""

    def strip(node: Any, in_properties: bool = False) -> Any:
        if isinstance(node, dict):
            if in_properties:  # keys are property names, not keywords
                return {k: strip(v) for k, v in node.items()}
            return {
                k: strip(v, in_properties=k in ("properties", "$defs"))
                for k, v in node.items()
                if k in GEMINI_SCHEMA_KEYS
            }
        if isinstance(node, list):
            return [strip(v) for v in node]
        return node

    result: dict[str, Any] = strip(model.model_json_schema())
    return result


def estimate_input_tokens(*texts: str) -> int:
    return sum(len(t) for t in texts) // CHARS_PER_TOKEN_FLOOR + INPUT_MARGIN_TOKENS


@dataclass(frozen=True)
class LLMRequest:
    model: str
    system: str
    prompt: str
    json_schema: dict[str, Any]
    max_output_tokens: int
    thinking_budget: int | None = None
    temperature: float = 0.0


@dataclass(frozen=True)
class Usage:
    input_tokens: int
    output_tokens: int
    thought_tokens: int = 0

    @property
    def billed_output_tokens(self) -> int:
        return self.output_tokens + self.thought_tokens


@dataclass(frozen=True)
class LLMResponse:
    text: str
    usage: Usage
    model_version: str | None = None


class NotAccepted(Exception):
    """The provider certainly did not take the request, so nothing can be billed. Backends raise
    it (with the cause attached) only when that is sure; after any other error, such as a read
    timeout, the request may be running and its reservation must stay in the ledger."""


@contextmanager
def refusals() -> Iterator[None]:
    """Turn the google-genai errors that prove a request was refused into `NotAccepted`."""
    from google.genai import errors

    try:
        yield
    except errors.ClientError as exc:
        if exc.code in (408, 499):  # timed out or cancelled: it may have been taken
            raise
        raise NotAccepted(f"{type(exc).__name__}: {exc}") from exc
    except Exception as exc:
        # No connection, so nothing was sent. The SDK uses httpx or its fork httpx2.
        kind = type(exc)
        if kind.__module__.startswith("httpx") and kind.__name__ in (
            "ConnectError",
            "ConnectTimeout",
        ):
            raise NotAccepted(f"{kind.__name__}: {exc}") from exc
        raise


class Backend(Protocol):
    def generate(self, request: LLMRequest) -> LLMResponse: ...


@dataclass
class FakeBackend:
    """Scripted answers for tests: each call takes the next item (text, or an exception)."""

    answers: Iterator[str | Exception] | list[str | Exception]
    usage: Callable[[LLMRequest, str], Usage] = lambda req, text: Usage(
        len(req.system + req.prompt) // 4, len(text) // 4
    )
    requests: list[LLMRequest] = field(default_factory=list)

    def generate(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        if isinstance(self.answers, list):
            self.answers = iter(self.answers)
        answer = next(self.answers)
        if isinstance(answer, Exception):
            raise answer
        return LLMResponse(answer, self.usage(request, answer), "fake")


class GeminiBackend:
    """google-genai (spike M6-0, google-genai 3.7.0). Needs a paid key for no-training terms."""

    def __init__(self, api_key: str) -> None:
        from google import genai

        self._client = genai.Client(api_key=api_key)

    def generate(self, request: LLMRequest) -> LLMResponse:
        config = gemini_config(request)
        with refusals():
            resp = self._client.models.generate_content(
                model=request.model, contents=request.prompt, config=config
            )
        return LLMResponse(resp.text or "", usage_from(resp.usage_metadata), resp.model_version)


def gemini_config(request: LLMRequest) -> Any:
    """GenerateContentConfig for one request: JSON schema output, limits, no tools."""
    from google.genai import types

    return types.GenerateContentConfig(
        system_instruction=request.system,
        temperature=request.temperature,
        max_output_tokens=request.max_output_tokens,
        response_mime_type="application/json",
        response_json_schema=request.json_schema,
        thinking_config=(
            types.ThinkingConfig(thinking_budget=request.thinking_budget)
            if request.thinking_budget is not None
            else None
        ),
    )


def usage_from(meta: Any) -> Usage:
    """Map Gemini usage metadata; thinking tokens are billed as output (pricing page)."""
    if meta is None:
        return Usage(0, 0)
    return Usage(
        input_tokens=int(meta.prompt_token_count or 0),
        output_tokens=int(meta.candidates_token_count or 0),
        thought_tokens=int(meta.thoughts_token_count or 0),
    )


@dataclass(frozen=True)
class Outcome[O: BaseModel]:
    output: O | None  # None when the answer failed validation
    error: str | None
    usage: Usage
    cost_usd: float
    prompt_version: str
    output_id: int  # row in llm_outputs


class LLMClient:
    def __init__(
        self,
        backend: Backend,
        ledger: Ledger,
        con: sqlite3.Connection,
        prices: dict[str, Price],
        price_guard: Callable[[sqlite3.Connection, str, Price], None] = require_current_prices,
    ) -> None:
        self.backend = backend
        self.ledger = ledger
        self.con = con
        self.prices = prices
        self.price_guard = price_guard

    def call[O: BaseModel](
        self,
        *,
        task: str,
        config: TaskConfig,
        subject: str,
        prompt: Prompt,
        values: dict[str, str],
        schema: type[O],
    ) -> Outcome[O]:
        """One interactive call. Raises PriceCheckRequired or BudgetExceeded before sending.
        If it fails without proof that the provider refused it, the worst-case cost stays reserved:
        it may have been billed."""
        price = self.prices[config.model]
        self.price_guard(self.con, config.model, price)
        text = prompt.render(**values)
        estimate = price.cost(
            estimate_input_tokens(prompt.system, text), config.worst_case_output_tokens
        )
        reservation = self.ledger.reserve(
            config.queue, config.model, estimate, prompt_version=prompt.version, ref=subject
        )
        request = LLMRequest(
            model=config.model,
            system=prompt.system,
            prompt=text,
            json_schema=gemini_schema(schema),
            max_output_tokens=config.max_output_tokens,
            thinking_budget=config.thinking_budget,
        )
        try:
            response = self.backend.generate(request)
        except NotAccepted:
            self.ledger.release(reservation)
            raise
        usage = response.usage
        cost = price.cost(usage.input_tokens, usage.billed_output_tokens)
        output, error, output_id = self.record(
            task=task,
            config=config,
            subject=subject,
            prompt_version=prompt.version,
            ledger_id=reservation,
            text=response.text,
            schema=schema,
        )
        self.ledger.settle(
            reservation,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            thought_tokens=usage.thought_tokens,
            cost_usd=cost,
            invalid_outputs=0 if output else 1,
        )
        return Outcome(output, error, usage, cost, prompt.version, output_id)

    def record[O: BaseModel](
        self,
        *,
        task: str,
        config: TaskConfig,
        subject: str,
        prompt_version: str,
        ledger_id: int,
        text: str,
        schema: type[O],
    ) -> tuple[O | None, str | None, int]:
        """Validate one answer and store it in `llm_outputs` (valid or not) with its prompt
        version; returns (output or None, error, row id). Used by single calls and batches."""
        output: O | None
        try:
            output, error = schema.model_validate_json(text), None
        except ValidationError as exc:
            output, error = None, str(exc).splitlines()[0][:500]
        cur = self.con.execute(
            "INSERT INTO llm_outputs (ts, queue, task, subject, model, prompt_version, "
            "ledger_id, valid, output, error) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                utcnow(),
                config.queue,
                task,
                subject,
                config.model,
                prompt_version,
                ledger_id,
                int(output is not None),
                json.dumps(output.model_dump(mode="json")) if output else text,
                error,
            ),
        )
        return output, error, int(cur.lastrowid or 0)
