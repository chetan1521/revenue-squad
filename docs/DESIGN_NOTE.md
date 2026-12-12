# Design Note: Revenue Agent Squad

**Goal:** a monthly revenue figure (pickup zone × payment type) that finance can trust, on a source that changes shape, where a silent wrong number is the worst outcome. **Revenue = fare + recorded tips**; pass-through fees, tolls and `extra` are excluded, because profiling showed `extra` already contains the congestion surcharge for Vendor 1 (761k rows in 2024-01 where `total_amount` ≠ the sum of its parts).

## 1. Agent Boundaries

Three agents and a harness, orchestrated by a LangGraph state graph: `ingest → profile → build → verify → publish`, with `retry_gate` (bounded) and `refuse`.

| Agent | Owns | Sees | Model role |
|---|---|---|---|
| **Profiler / drift sentinel** | Judging the input before anyone trusts it | Raw source (SQL), baseline, contract | *Drift analyst*: proposes actions and column mappings for findings rules can't settle |
| **Builder** | Producing the number | Normalised `trips` view, zones, contract, sanitised feedback | Writes the SQL; repairs it after a rejection |
| **Verifier** | Deciding whether the number is right | Contract, the output table, source (SQL) | *Reviewer*: a second opinion on aggregates, after the deterministic checks pass |

**Why this split earns its complexity:** each boundary breaks a path for correlated error. If the builder judged its own input, it would be motivated to make it work. If the verifier shared the builder's context, it would share its mistakes. Everything else (publishing, policy, budgets) is deliberately *not* an agent: it's harness code, because it must not use judgement.

**The model proposes, the harness decides.** Guarantees are enforced in code, not prompts:
- **SQL gateway:** the only data path. DuckDB's parser allows one `SELECT`-type statement; keywords and file functions are deny-listed; per-agent **table ACLs** (the builder can't read `raw_trips` or `candidate`); the engine is sandboxed (no external access, locked config) as a backstop; results are capped before they reach a model.
- **LLM client:** the only model path. Per-run budgets, plus a persistent spend ledger that blocks a call whose *worst-case* cost could break the cap. Schema-validated replies, one re-ask, then fail closed.
- **Publish gate:** the only writer of `outputs/`. It requires drift approval, a verifier ACCEPT bound to the *hash* of this exact output, all 15 required checks recorded, and unchanged input hashes. Anything else produces a refusal package.

## 2. Verifier Independence

Independence is a data-flow property, so it's enforced structurally:
1. **Typed inputs.** `VerifierInput` has exactly two fields, `month` and `contract`. No field can carry the builder's SQL, prompt or retry history. The output arrives as a table registered by the harness.
2. **Table ACL.** The builder can never read `candidate`; the verifier reaches the source only through its own queries.
3. **Differently shaped queries.** The builder filters the month by timestamp range and sums `fare + tip` per row. The verifier filters with `date_trunc`, sums components separately, and reconciles per payment type and per zone with full outer joins. A shared bug needs a shared query.
4. **Context manifests.** Every agent turn records what it received and what was withheld. A test asserts the verifier never received builder artefacts.
5. **Number-free feedback.** On rejection, the builder gets check names and fixed hints, never expected values, so it can't fit its output to the verifier's totals. A test asserts the feedback contains no digits.

**15 deterministic checks:** schema, grain uniqueness, trip-count conservation, fare / tip / revenue / gross totals (±$0.01), per-row identity, negative-trip count, nulls, per-payment-type and per-zone reconciliation, zone referential integrity, contract payment labels, and a revenue-per-trip sanity range. Then the model reviewer, which **can add a rejection but never remove one**.

**Would it catch a wrong number?** 10 deliberately wrong builders (forgotten tips, `total_amount` as revenue, join fan-out, swapped payment codes, no month filter, cents, dropped unknown zones, wrong grain, rounding, dropped negative fares) are all rejected, on synthetic and on real data. On the real months, revenue reconciles to the cent.

## 3. Drift Handling

The baseline is the 2024-01 profile, the month the squad was built against. Each run profiles the source with SQL and diffs it deterministically against the baseline and contract. **Every finding gets a recorded action:** INFO, ADAPT (handled and logged), WARN (published and flagged), or STOP (refuse).

| Change | Decision |
|---|---|
| Known column new since baseline (`cbd_congestion_fee`) | ADAPT: excluded by the revenue definition |
| Case-only rename of a required column | ADAPT |
| Required column missing, candidate present | **Model proposes a mapping → gates decide:** type family, null rate and mean must match the baseline (D3 accepted; D11 "renamed *and* in cents" and D12 decoy rejected) |
| Lossless type change | ADAPT via cast; lossy → STOP |
| Unknown payment code | STOP: money that can't be classified isn't reported |
| Unit change, null-out, >1% out-of-month, >1% duplicates, volume outside 0.4–2.5× | STOP |
| Unknown column, unknown vendor | WARN |

The model may make any decision **stricter, never looser**; a looser proposal is recorded as an override. Real 2025-01 against the 2024-01 baseline is caught and handled: the new column is adapted, `VendorID 7` is warned, and payment code 5 is noted. All 13 synthetic scenarios reach their expected outcome on 3M-row real data (deterministic run and live Claude Haiku 5.5). Across 10 Bedrock models on 8 cases, **no model ever caused a false pass**; weaker models only cost refusals ([MODEL_COMPARISON.md](MODEL_COMPARISON.md)).

## 4. Judgement: Escalation and Where It Breaks

**Escalated to a human** (with `escalation.md` naming the decision needed): any STOP finding, repair loop exhausted (3 attempts) or no progress, a reviewer-only rejection (all checks pass but the model reviewer objects; rebuilding can't change correct numbers, so it escalates at once), invalid model output after a re-ask, budget or spend cap reached, inputs changed mid-run, or a guardrail violation pattern.

**Where it breaks:**
- A semantic change that keeps the name, type and distribution (for example, a vendor quietly redefining `fare_amount`) passes every check. Nothing but a domain owner catches that.
- Builder and verifier share the **contract**. A wrong contract fools both; it's versioned, hashed and human-owned.
- Thresholds come from one baseline month plus judgement. A legitimate but unusual month (a strike, a pandemic) would be **refused**, which is the intended failure direction.
- Both agents read through the same DuckDB engine; an engine-level bug would be shared.
- The reviewer's model judgement is advisory-strict: a weak model can cause a *false refusal*, never a false pass. Measured: Mistral Large 3 rejected 5 of 8 correct outputs with confident, wrong reasons ("disputes have implausibly low revenue per trip", which is how the real data behaves). The default model, Claude Haiku 5.5, had 8/8 correct, all on the first attempt, at about $0.001 per run; Amazon Nova Lite also had 8/8 at a quarter of the cost but needed the repair loop more often.

**Durability:** LangGraph checkpoints state after every node in SQLite; artefacts are written atomically and referenced by hash. Killed mid-verify, a re-run resumes at verify without re-profiling or rebuilding (tested, and shown in `traces/resume`). Every SQL call, model call (full prompt and raw response), check and decision is in `runs/<id>/trace.jsonl`; `trace why` walks from the outcome back to the queries that justify it.
