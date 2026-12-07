"""Pydantic schemas for LLM outputs (docs/04 §4.4, docs/08 L2).

The JSON schema sent to Gemini constrains the shape; Gemini does not enforce string lengths
(`maxLength` is dropped silently), so everything is re-validated here. Values that need the vocab
(category, tags) are checked by the worker, not by the schema.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from kbcore.models import CATEGORY_PATTERN, SLUG_PATTERN


class TriageOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    in_scope: bool
    reason: Annotated[str, Field(min_length=3, max_length=300)]
    category: Annotated[str, Field(pattern=CATEGORY_PATTERN)] | None = None
    abstract: Annotated[str, Field(min_length=10, max_length=300)] | None = None
    what_it_is: Annotated[str, Field(min_length=20, max_length=800)] | None = None  # stub body
    tags: Annotated[list[Annotated[str, Field(pattern=SLUG_PATTERN)]], Field(max_length=6)] = []
    proposed_new_category: Annotated[str, Field(max_length=120)] | None = None
    confidence: Annotated[float, Field(ge=0, le=1)]

    @model_validator(mode="after")
    def _in_scope_needs_placement(self) -> TriageOutput:
        if self.in_scope and None in (self.category, self.abstract, self.what_it_is):
            raise ValueError("an in-scope candidate needs a category, an abstract and what_it_is")
        return self
