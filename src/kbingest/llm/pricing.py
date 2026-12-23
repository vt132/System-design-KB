"""Live price check before spending (D32, maintainer request 2026-12-07).

Google publishes Gemini API prices on a web page, not through an API. The prices in models.yaml stay
the source of truth for the ledger, because a parser of someone else's page can break and must never
be able to lower a cost estimate. Before LLM spending:
- `check_prices` fetches the page, parses each configured model's standard and Batch prices,
  compares
  them with models.yaml and records the result in `price_checks`;
- `require_current_prices` (called by LLMClient) blocks unless the model's latest check is ok and
  younger than MAX_AGE, and it checked the prices now in use. A price change, by Google or in
  models.yaml, therefore stops spending until the two agree again.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import re
import sqlite3
from collections.abc import Callable
from dataclasses import asdict, dataclass

from kbingest.fetch.client import Fetcher
from kbingest.llm.config import ModelPrice, ModelsFile
from kbingest.llm.ledger import Price
from kbingest.state import utcnow

PRICING_URL = "https://ai.google.dev/gemini-api/docs/pricing"
MAX_AGE = dt.timedelta(hours=1)  # prices can change abruptly (maintainer, 2026-12-07)
_DOLLARS = re.compile(r"\$(\d+(?:\.\d+)?)")


class PriceParseError(ValueError):
    """The page no longer has the expected layout for a model."""


class PriceCheckRequired(RuntimeError):
    """No recent successful price check for the model: spending is blocked."""


def _page_text(raw: str) -> str:
    # The page embeds its Markdoc source as an escaped string inside the HTML.
    return html.unescape(raw.replace("\\n", "\n").replace('\\"', '"'))


def _row_price(tab: str, label: str, model: str, tab_name: str) -> float:
    """Paid-tier price: the first dollar amount in the table row that starts with `label`
    (the free-tier cell says "Free of charge" or "Not available")."""
    for row in tab.split("---"):
        if row.strip().startswith(f"* {label}"):
            m = _DOLLARS.search(row)
            if m:
                return float(m.group(1))
            break
    raise PriceParseError(f"{model}: no paid '{label}' in the {tab_name} tab")


def parse_model_prices(raw: str, model: str) -> ModelPrice:
    text = _page_text(raw)
    start = text.find(f"*[`{model}`]")
    if start < 0:
        raise PriceParseError(f"{model}: not on the pricing page")
    end = text.find("{% /tabs %}", start)
    section = text[start : end if end > 0 else len(text)]

    def tab(name: str) -> str:
        i = section.find(f'{{% tab title="{name}" %}}')
        if i < 0:
            raise PriceParseError(f"{model}: no {name} tab")
        j = section.find("{% /tab %}", i)
        return section[i : j if j > 0 else len(section)]

    standard, batch = tab("Standard"), tab("Batch")
    return ModelPrice(
        input=_row_price(standard, "Input price", model, "Standard"),
        output=_row_price(standard, "Output price", model, "Standard"),
        batch_input=_row_price(batch, "Input price", model, "Batch"),
        batch_output=_row_price(batch, "Output price", model, "Batch"),
    )


@dataclass(frozen=True)
class PriceCheck:
    model: str
    ok: bool
    configured: ModelPrice
    live: ModelPrice | None
    error: str | None


def check_prices(
    con: sqlite3.Connection, fetcher: Fetcher, models: ModelsFile, url: str = PRICING_URL
) -> list[PriceCheck]:
    """Compare every configured model with the live page and record the results."""
    try:
        raw: str | None = fetcher.get(url).text
        fetch_error = None
    except Exception as exc:  # recorded as a failed check: spending stays blocked
        raw, fetch_error = None, f"fetch failed: {type(exc).__name__}: {exc}"
    results = []
    for model, configured in sorted(models.models.items()):
        live, error = None, fetch_error
        if raw is not None:
            try:
                live = parse_model_prices(raw, model)
                if live != configured:
                    error = "live prices differ from models.yaml: update and review models.yaml"
            except PriceParseError as exc:
                error = f"page layout changed: {exc}"
        results.append(PriceCheck(model, error is None, configured, live, error))
        con.execute(
            "INSERT INTO price_checks (ts, model, ok, configured, live, error) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                utcnow(),
                model,
                int(error is None),
                json.dumps(configured.model_dump()),
                json.dumps(live.model_dump()) if live else None,
                error,
            ),
        )
    return results


def require_current_prices(
    con: sqlite3.Connection,
    model: str,
    price: Price,
    now: Callable[[], dt.datetime] = lambda: dt.datetime.now(dt.UTC),
    max_age: dt.timedelta = MAX_AGE,
) -> None:
    """Raise PriceCheckRequired unless the model's latest check passed within `max_age`, for the
    same `price` that the ledger is about to use."""
    row = con.execute(
        "SELECT ts, ok, error, configured FROM price_checks WHERE model = ? "
        "ORDER BY id DESC LIMIT 1",
        (model,),
    ).fetchone()
    hint = "run `kb ingest prices`"
    if row is None:
        raise PriceCheckRequired(f"{model}: prices never checked; {hint}")
    ts, ok, error, configured = row
    if not ok:
        raise PriceCheckRequired(f"{model}: last price check failed ({error}); {hint}")
    if now() - dt.datetime.fromisoformat(ts) > max_age:
        raise PriceCheckRequired(f"{model}: last price check is older than {max_age}; {hint}")
    if json.loads(configured) != asdict(price):
        raise PriceCheckRequired(f"{model}: models.yaml changed since the last price check; {hint}")
