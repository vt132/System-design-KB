"""Local token ledger with a hard stop (docs/05 §5.6, docs/10 M6-1).

Every LLM call or batch first *reserves* its worst-case cost; the reservation fails if it would
take this month's spending (reserved + spent) over the monthly budget or over the queue's share.
After the call the row is *settled* with the real usage. Reserved rows count until settled or
released, so an in-flight batch or a crash can never hide spending. Provider billing can lag;
this ledger cannot.

The default budget is $0: nothing is spent until KB_LLM_MONTHLY_BUDGET_USD is set. A budget above
HARD_CEILING_USD is refused, so a typo in the environment can't raise spending; raising the ceiling
is a reviewed code change (D32).
"""

from __future__ import annotations

import datetime as dt
import os
import sqlite3
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from kbingest.state import utcnow

HARD_CEILING_USD = 9.0  # D32: maintainer's monthly limit; the AI Studio billing cap is a second net

# docs/05 §5.6 starting split (to be tuned): update / promote / discover / triage.
DEFAULT_SPLIT: dict[str, float] = {
    "update": 0.55,
    "promote": 0.25,
    "discover": 0.15,
    "triage": 0.05,
}


class BudgetExceeded(Exception):
    """The call would exceed the monthly budget or the queue's share. Nothing was sent."""


class LedgerError(ValueError):
    """Invalid budget configuration or an unknown queue / reservation."""


@dataclass(frozen=True)
class Price:
    """USD per million tokens, interactive and Batch API. Thinking tokens are billed as output."""

    input: float
    output: float
    batch_input: float
    batch_output: float

    def cost(self, input_tokens: int, output_tokens: int, *, batch: bool = False) -> float:
        rate_in, rate_out = (
            (self.batch_input, self.batch_output) if batch else (self.input, self.output)
        )
        return (input_tokens * rate_in + output_tokens * rate_out) / 1e6


def parse_split(raw: str) -> dict[str, float]:
    """`triage=0.2,update=0.5` -> {"triage": 0.2, "update": 0.5}."""
    split: dict[str, float] = {}
    for part in filter(None, (p.strip() for p in raw.split(","))):
        queue, sep, share = part.partition("=")
        try:
            split[queue.strip()] = float(share) if sep else float("nan")
        except ValueError:
            raise LedgerError(f"KB_LLM_SPLIT: bad share in {part!r}") from None
    return split


class Ledger:
    def __init__(
        self,
        con: sqlite3.Connection,
        monthly_budget_usd: float,
        split: Mapping[str, float] = DEFAULT_SPLIT,
        now: Callable[[], dt.datetime] = lambda: dt.datetime.now(dt.UTC),
    ) -> None:
        if not 0 <= monthly_budget_usd <= HARD_CEILING_USD:
            raise LedgerError(
                f"monthly budget ${monthly_budget_usd} is outside $0..${HARD_CEILING_USD:g} "
                "(the ceiling is set in code, D32)"
            )
        if any(not 0 <= s <= 1 for s in split.values()) or sum(split.values()) > 1.0 + 1e-9:
            raise LedgerError(f"queue shares must be 0..1 and add up to at most 1: {dict(split)}")
        self.con = con
        self.budget = monthly_budget_usd
        self.split = dict(split)
        self._now = now

    @classmethod
    def from_env(cls, con: sqlite3.Connection, env: Mapping[str, str] | None = None) -> Ledger:
        env = os.environ if env is None else env
        try:
            budget = float(env.get("KB_LLM_MONTHLY_BUDGET_USD", "0"))
        except ValueError:
            raise LedgerError("KB_LLM_MONTHLY_BUDGET_USD must be a number") from None
        raw_split = env.get("KB_LLM_SPLIT", "")
        return cls(con, budget, parse_split(raw_split) if raw_split else DEFAULT_SPLIT)

    def _month_start(self) -> str:
        now = self._now()
        return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat(
            timespec="seconds"
        )

    def limit(self, queue: str) -> float:
        if queue not in self.split:
            raise LedgerError(f"unknown queue {queue!r}; queues: {', '.join(self.split)}")
        return self.budget * self.split[queue]

    def spent(self, queue: str | None = None) -> float:
        """This month's reserved + spent USD (released reservations don't count)."""
        sql = "SELECT COALESCE(SUM(cost_usd), 0) FROM ledger WHERE ts >= ? AND status != 'released'"
        params: list[object] = [self._month_start()]
        if queue is not None:
            sql += " AND queue = ?"
            params.append(queue)
        return float(self.con.execute(sql, params).fetchone()[0])

    def reserve(
        self,
        queue: str,
        model: str,
        estimate_usd: float,
        *,
        prompt_version: str | None = None,
        ref: str | None = None,
        calls: int = 1,
    ) -> int:
        """Reserve the worst-case cost or raise BudgetExceeded. Atomic across processes."""
        limit = self.limit(queue)
        self.con.execute("BEGIN IMMEDIATE")  # write lock: check and insert as one step
        try:
            total, in_queue = self.spent(), self.spent(queue)
            if total + estimate_usd > self.budget + 1e-12:
                raise BudgetExceeded(
                    f"monthly budget ${self.budget:.2f}: ${total:.4f} used, "
                    f"this needs up to ${estimate_usd:.4f}"
                )
            if in_queue + estimate_usd > limit + 1e-12:
                raise BudgetExceeded(
                    f"queue {queue!r} limit ${limit:.2f}: ${in_queue:.4f} used, "
                    f"this needs up to ${estimate_usd:.4f}"
                )
            cur = self.con.execute(
                "INSERT INTO ledger (ts, queue, model, prompt_version, input_tokens, "
                "output_tokens, cost_usd, status, ref, calls) "
                "VALUES (?, ?, ?, ?, 0, 0, ?, 'reserved', ?, ?)",
                (utcnow(), queue, model, prompt_version, estimate_usd, ref, calls),
            )
            self.con.execute("COMMIT")
        except Exception:
            self.con.execute("ROLLBACK")
            raise
        return int(cur.lastrowid or 0)

    def settle(
        self,
        reservation: int,
        *,
        input_tokens: int,
        output_tokens: int,
        thought_tokens: int,
        cost_usd: float,
        invalid_outputs: int = 0,
    ) -> None:
        """Replace a reservation with the real usage (recorded even if above the estimate)."""
        cur = self.con.execute(
            "UPDATE ledger SET status='spent', input_tokens=?, output_tokens=?, "
            "thought_tokens=?, cost_usd=?, invalid_outputs=? WHERE id=? AND status='reserved'",
            (input_tokens, output_tokens, thought_tokens, cost_usd, invalid_outputs, reservation),
        )
        if cur.rowcount != 1:
            raise LedgerError(f"no open reservation {reservation}")

    def release(self, reservation: int) -> None:
        """Cancel a reservation when the request never reached the provider."""
        cur = self.con.execute(
            "UPDATE ledger SET status='released', cost_usd=0 WHERE id=? AND status='reserved'",
            (reservation,),
        )
        if cur.rowcount != 1:
            raise LedgerError(f"no open reservation {reservation}")
