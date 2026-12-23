-- The README excerpt each request actually carried ('' = the model had no README). Grounding (L3)
-- must check against what the model saw, not against what the fetch cache holds later.
-- NULL = batch sent before this column existed.
ALTER TABLE llm_batch_items ADD COLUMN source_text TEXT;
