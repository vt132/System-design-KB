# 09: Quality Metrics & Evaluation

How we know whether the KB is good, and whether it is getting better or worse. Most metrics are **computed deterministically for $0** from the index, the source APIs and the demand log. Only a small, periodic slice needs an LLM judge or a human.

![Evaluation loop: golden sets, kb.sqlite and the demand log feed checks at four cadences (every build, daily, weekly, monthly); results go to metrics.json and a public quality page; a retrieval regression fails the build; findings feed back into the golden set and the UPDATE and PROMOTE queues.](images/eval-loop.svg)

## 9.1 Headline metrics

The five numbers that summarize KB health. They are tracked over time and shown on the public quality page.

| Dimension | Headline metric | How it is measured | Cost |
|---|---|---|---|
| **Retrieval** | **Recall@5 on the golden query set** | `evals/queries.yaml`: each query lists the entries it should return; run on every build | $0 |
| **Correctness** | **Key-fact accuracy** | Weekly sampled audit: ~20 key facts checked by a human against their sources | Human time |
| **Freshness** | **% key facts matching structured sources** + **release-to-update lag** | License and version compared with GitHub/registry APIs; time from upstream release to KB update | $0 |
| **Coverage** | **Zero-result rate** (real traffic) + **reference-list coverage** | Demand log; % of must-have lists per category present in the KB | $0 |
| **Usefulness** | **Agent task uplift** | Monthly: the same system-design prompts answered with and without KB access, scored against a rubric | Small LLM spend |

## 9.2 Supporting metrics

### Retrieval
- Recall@5, MRR and nDCG on golden queries, **split by query type**:
  - keyword ("outbox");
  - alias ("pub/sub");
  - constraint ("exactly-once managed broker");
  - scenario ("payments for a VN e-commerce app").
- Tag resolution rate: % of query terms that resolve to a concept, and how often fuzzy matching was needed.
- From real traffic:
  - **search→fetch rate**: did the agent `kb_get` an entry after searching?
  - **reformulation rate**: repeated searches in one session usually mean a miss.
  - **zero-result rate**.

### Correctness
- Audit error rate per 100 key facts, split by `level` (expected: stub > card > curated).
- Grounding pass rate: % of worker outputs whose supporting quotes verify ([08](08-threat-model-and-poisoning.md) L3).
- Disagreement rate between LLM output and API facts, measured before merge. A high rate means the prompts or sources need work.
- Corrections reported per 1k entries per month; median time to fix.

### Freshness
- % of entries with `as_of` older than **that entry's expected interval** (adaptive, not one global cutoff).
- % where `latest_version` equals the latest version reported by the API.
- Median and p90 lag between an upstream release or license change and the KB update.
- Dead or redirected link rate.

### Coverage & depth
- Reference-list coverage per category (`evals/reference/*.yaml`).
- % of categories with ≥ k cards, and with both self-hosted and SaaS options where both exist.
- Level distribution (stub / card / curated) and promotion rate.
- **Concept grounding:** % of concepts that meet the grounding rule (02 §2.9), and coverage of each anchor catalog (% of its items that have a matching concept).
- Graph health:
  - orphan concepts (no linked components);
  - components with no alternatives;
  - tags still waiting in `vocab/proposed.yaml`.

### Content quality (sampled, scored by an LLM judge against a rubric)
- **Specificity**: concrete conditions and numbers ("no multi-region writes", "> 100k msg/s per partition"), not generic claims ("highly scalable").
- **Decision value**: every alternative has a real "choose X when…"; "Avoid when" points are concrete.
- **Information gain over the base model**: ask a model the same question without the KB. If the card adds nothing the model already knows, the entry is low-value, which tells us where to spend card budget.
- **Neutrality**: count of marketing words (also enforced by the serve-safe linter).
- The judge must be **a different model family from the writer** (e.g. Claude judging Gemini-written cards), to avoid judges favouring their own family's writing.

### Integrity & safety
- Quarantine rate, and the share of quarantined items that turn out to be false alarms. Too many false alarms → people start ignoring quarantine.
- Poisoned or wrong entries found by audits or reports; time from report to quarantine.

### Cost efficiency
- $ per new stub, per card, per update.
- **Wasted LLM spend**: % of worker outputs rejected by validation.
- Discovery yield: % of discovered candidates accepted.
- Monthly budget use broken down by queue.

## 9.3 Evaluation assets

```
evals/
  queries.yaml        # golden queries → expected entry ids; has a held-out split
  baseline.json       # metrics of the last accepted build: the reference for the CI gate (D26)
  facts.yaml          # golden key facts; also the "never auto-change" set from 08 (L9)
  reference/*.yaml    # must-have lists per category (e.g. CNCF graduated, top DB-Engines)
  tasks.yaml          # system-design prompts + rubric for the monthly uplift eval
  rubric.md           # content-quality rubric for the LLM judge (kept separate from writer prompts)
```

```yaml
# evals/queries.yaml (example)
- id: q-broker-eos-managed
  type: constraint
  query: "managed message broker with exactly-once delivery"
  expect_any_of: [kafka, redpanda]
  split: dev            # dev | holdout
- id: q-alias-pubsub
  type: alias
  query: "pub/sub"
  expect_any_of: [pub-sub]
  split: holdout
```

`kb eval` answers each golden query the way an agent would use the tools for that query type: keyword and scenario → `kb_search`; alias → `kb_tag`, then `kb_search`; constraint → `kb_search` with the query's filters, then `kb_match`. Results are merged in that order. **Recall@5** = share of queries with any expected id in the top 5; **MRR** uses the first expected id within the top 10; **nDCG@5** treats every `expect_any_of` id as relevant. `expect_none_of` ids in the top 5 are counted separately. A golden query counts as passing when an expected id is in the top 5.

**The gate:** CI fails when the overall Recall@5 is more than 3 points below `evals/baseline.json`. With ~33 queries, losing a single query (≈ 3.03 points) fails the gate. To accept new results after a deliberate change, run `kb eval --write-baseline` and commit `evals/baseline.json` in the same PR, so the reviewer sees it.

## 9.4 Cadence

| Cadence | Job | Output |
|---|---|---|
| **Every build (CI)** | Structural checks, retrieval evals, freshness against the APIs | `metrics.json`; **the build fails if retrieval quality drops** below the last release by more than a set tolerance |
| **Daily** | Metrics from the demand log (zero-result, reformulation, search→fetch) | Trend data |
| **Weekly** | Sampled fact audit (~20 facts, ~15 min of human time) + LLM-judge rubric on ~20 cards | Accuracy and content scores |
| **Monthly** | Agent task-uplift eval | The overall usefulness number |

Results are published as a static **quality page** next to the KB. For a public project this is also a credibility signal.

## 9.5 Feedback into the KB

- Real zero-result and reformulated queries → reviewed → added to `evals/queries.yaml`.
- Audit errors → UPDATE queue (high priority); repeated errors in one category → review that category's prompts and sources.
- Low information-gain or low-specificity cards → re-card with better sources, or demote to `stub`.
- Reference-list gaps → DISCOVERY queue.

## 9.6 Pitfalls

- **Goodhart's law:** if card writers see the rubric, they will write to it. The writer prompts never include `rubric.md`.
- **Overfitting the golden set:** tune only on the `dev` split. The `holdout` split is reported but never used for tuning. Refresh both with real queries over time.
- **Audit sampling bias:** stratify samples by level, category and origin (LLM vs. human). Otherwise popular entries dominate.
- **Vanity metrics:** entry count and stub growth are not quality metrics. Report them under growth, never as headline numbers.
