"""Pydantic schemas for LLM outputs (docs/04 §4.4, docs/08 L2).

The JSON schema sent to Gemini constrains the shape; Gemini does not enforce string lengths
(`maxLength` is dropped silently), so everything is re-validated here. Values that need the vocab
(category, tags) are checked by the worker, not by the schema.
"""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from kbcore.models import CATEGORY_PATTERN, SLUG_PATTERN

_OPTIONAL_TEXT = ("reason", "category", "abstract", "what_it_is", "proposed_new_category")
MAX_HINT_CHARS = 120  # the prompt states it too


class TriageOutput(BaseModel):
    """Lessons from the first batch (2026-12-07, 177 of 200 answers rejected):
    - unknown fields are ignored, not fatal: nothing reads them, so the L2 guarantee (only these
      fields are used) still holds; the schema sent to Gemini still says `additionalProperties:
      false`;
    - `reason` is required only when out of scope (the prompt asked for it only then);
    - an empty string means "not given".
    `proposed_new_category` is only a hint for the maintainer, so a long one is cut, not fatal."""

    model_config = ConfigDict(
        extra="ignore", frozen=True, json_schema_extra={"additionalProperties": False}
    )

    in_scope: bool
    reason: Annotated[str, Field(min_length=3, max_length=500)] | None = None
    category: Annotated[str, Field(pattern=CATEGORY_PATTERN)] | None = None
    abstract: Annotated[str, Field(min_length=10, max_length=300)] | None = None
    what_it_is: Annotated[str, Field(min_length=20, max_length=800)] | None = None  # stub body
    tags: Annotated[list[Annotated[str, Field(pattern=SLUG_PATTERN)]], Field(max_length=6)] = []
    proposed_new_category: Annotated[str, Field(max_length=MAX_HINT_CHARS)] | None = None
    confidence: Annotated[float, Field(ge=0, le=1)]

    @model_validator(mode="before")
    @classmethod
    def _tolerate(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        data = {k: (None if k in _OPTIONAL_TEXT and v == "" else v) for k, v in data.items()}
        hint = data.get("proposed_new_category")
        if isinstance(hint, str) and len(hint) > MAX_HINT_CHARS:
            data["proposed_new_category"] = hint[: MAX_HINT_CHARS - 1].rstrip() + "…"
        return data

    @model_validator(mode="after")
    def _required_by_scope(self) -> TriageOutput:
        if self.in_scope and None in (self.category, self.abstract, self.what_it_is):
            raise ValueError("an in-scope candidate needs a category, an abstract and what_it_is")
        if not self.in_scope and self.reason is None:
            raise ValueError("an out-of-scope candidate needs a reason")
        return self
