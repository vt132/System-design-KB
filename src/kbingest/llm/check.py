"""`kb ingest llm-check`: verify the LLM setup with two tiny paid calls (D32, docs/10 M6-1).

The ledger reserves `max_output_tokens + thinking_budget` as the worst-case output. That is only
safe if the model honours `thinking_budget`. The docs don't say whether gemini-3.5-flash-lite
accepts `thinking_budget=0`, or whether `max_output_tokens` also caps thinking, so measure it:
- call A: thinking_budget=0      -> accepted? thinking tokens billed?
- call B: thinking_budget=128, max_output_tokens=32 -> thinking within budget? output capped?
Both go through LLMClient, so the price guard and the ledger apply and the spend is recorded.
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

    def line(self) -> str:
        if self.error:
            return f"{self.name}: FAILED ({self.error})"
        verdict = "ok" if self.within_worst_case else "EXCEEDS the ledger's worst case"
        return (
            f"{self.name}: output {self.output_tokens}, thinking {self.thought_tokens} tokens "
            f"(limit {self.max_output_tokens} + budget {self.thinking_budget}) -> {verdict}; "
            f"valid JSON: {self.valid}; cost ${self.cost_usd:.6f}"
        )


def run_llm_check(client: LLMClient, model: str, queue: str = "triage") -> list[CallReport]:
    reports = []
    for name, max_out, budget in (
        ("A thinking_budget=0", 64, 0),
        ("B budget=128, max=32", 32, 128),
    ):
        config = TaskConfig(
            queue=queue, model=model, batch=False, max_output_tokens=max_out, thinking_budget=budget
        )
        try:
            out = client.call(
                task="llm-check",
                config=config,
                subject=name,
                prompt=CHECK_PROMPT,
                values={"hint": ""},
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
