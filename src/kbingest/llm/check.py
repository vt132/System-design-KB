"""`kb ingest llm-check`: verify the LLM setup with two tiny paid calls (D32, docs/10 M6-1).

The ledger reserves `max_output_tokens + thinking_budget` as the worst-case output, which is only
safe if the model stays within its thinking budget. Run by the maintainer (agents can't load .env):
- call A uses the configured triage settings: accepted? within the worst case?
- call B asks for a little reasoning (thinking_budget=128, max_output_tokens=384): does thinking
  stay within the budget, and is the answer complete?
Found 2026-12-07: thinking counts toward max_output_tokens (57 + 3 tokens cut a JSON answer off at a
64-token limit), hence the room-for-the-answer rule in config.py.
Known (2026-12-07): gemini-3.5-flash-lite rejects thinking_budget=0 with 400 INVALID_ARGUMENT.
Both calls go through LLMClient, so the price guard and the ledger apply and the spend is recorded.
"""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel

from kbingest.llm.client import LLMClient
from kbingest.llm.config import TaskConfig
from kbingest.llm.prompts import parse_prompt

CHECK_PROMPT = parse_prompt(
    "---\nid: llm-check\nversion: 1\n---\n"
    "## System\nAnswer with JSON matching the schema.\n"
    "## User\nIs a message broker a system-design component? Answer ok=true or false and one "
    "word describing it. $hint\n"
)


class CheckAnswer(BaseModel):
    ok: bool
    word: str


@dataclass(frozen=True)
class CallReport:
    name: str
    max_output_tokens: int
    thinking_budget: int
    error: str | None = None
    output_tokens: int = 0
    thought_tokens: int = 0
    cost_usd: float = 0.0
    valid: bool = False

    @property
    def within_worst_case(self) -> bool:
        """The ledger's assumption: billed output <= max_output_tokens + thinking_budget."""
        billed = self.output_tokens + self.thought_tokens
        return billed <= self.max_output_tokens + self.thinking_budget

    @property
    def thinking_within_budget(self) -> bool:
        return self.thought_tokens <= self.thinking_budget

    @property
    def problems(self) -> list[str]:
        if self.error:
            return [f"FAILED ({self.error})"]
        found = []
        if not self.within_worst_case:
            found.append("EXCEEDS the ledger's worst case")
        if not self.thinking_within_budget:
            found.append("thinking over budget")
        if not self.valid:
            found.append("invalid or cut-off JSON")
        return found

    def line(self) -> str:
        if self.error:
            return f"{self.name}: FAILED ({self.error})"
        verdict = "; ".join(self.problems) or "ok"
        return (
            f"{self.name}: output {self.output_tokens}, thinking {self.thought_tokens} tokens "
            f"(limit {self.max_output_tokens}, thinking budget {self.thinking_budget}) "
            f"-> {verdict}; "
            f"cost ${self.cost_usd:.6f}"
        )


def run_llm_check(client: LLMClient, triage: TaskConfig) -> list[CallReport]:
    probe = TaskConfig(
        queue=triage.queue, model=triage.model, batch=False, max_output_tokens=384,
        thinking_budget=128,
    )  # fmt: skip
    calls = (
        ("A triage settings", triage.model_copy(update={"batch": False}), ""),
        ("B reasoning probe", probe, "First work out 37 x 43 and check whether it is odd."),
    )
    reports = []
    for name, config, hint in calls:
        max_out, budget = config.max_output_tokens, config.thinking_budget
        try:
            out = client.call(
                task="llm-check",
                config=config,
                subject=name,
                prompt=CHECK_PROMPT,
                values={"hint": hint},
                schema=CheckAnswer,
            )
        except Exception as exc:  # report every failure; the ledger already released or settled
            reports.append(CallReport(name, max_out, budget, f"{type(exc).__name__}: {exc}"[:300]))
            continue
        reports.append(
            CallReport(
                name,
                max_out,
                budget,
                output_tokens=out.usage.output_tokens,
                thought_tokens=out.usage.thought_tokens,
                cost_usd=out.cost_usd,
                valid=out.output is not None,
            )
        )
    return reports
