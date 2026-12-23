-- The prices a batch was sent at (JSON, as in models.yaml). It is settled at these, so replacing the
-- model in models.yaml doesn't strand a running batch. NULL = sent before this column existed.
ALTER TABLE llm_batches ADD COLUMN prices TEXT;
