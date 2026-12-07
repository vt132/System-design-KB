"""Model prices and per-task settings from `models.yaml` (D32, docs/05 §5.6)."""

from __future__ import annotations

import datetime as dt
from importlib import resources
from typing import Annotated

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from kbingest.llm.ledger import Price

NonNegative = Annotated[float, Field(ge=0)]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ModelPrice(_Model):
    input: NonNegative
    output: NonNegative
    batch_input: NonNegative
    batch_output: NonNegative

    def price(self) -> Price:
        return Price(self.input, self.output, self.batch_input, self.batch_output)


class TaskConfig(_Model):
    queue: str
    model: str
    batch: bool
    max_output_tokens: Annotated[int, Field(gt=0, le=65536)]
    thinking_budget: Annotated[int, Field(ge=0)] = 0

    @property
    def worst_case_output_tokens(self) -> int:
        return self.max_output_tokens + self.thinking_budget


class ModelsFile(_Model):
    checked: dt.date
    source: str
    models: dict[str, ModelPrice]
    tasks: dict[str, TaskConfig]

    @model_validator(mode="after")
    def _tasks_use_priced_models(self) -> ModelsFile:
        for name, task in self.tasks.items():
            if task.model not in self.models:
                raise ValueError(f"task {name!r} uses {task.model!r}, which has no price")
        return self

    def price(self, model: str) -> Price:
        return self.models[model].price()


def load_models(text: str | None = None) -> ModelsFile:
    """Parse models.yaml (the packaged file unless `text` is given)."""
    if text is None:
        text = resources.files("kbingest.llm").joinpath("models.yaml").read_text(encoding="utf-8")
    return ModelsFile.model_validate(yaml.safe_load(text))
