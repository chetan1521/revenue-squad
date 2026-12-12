# Testing Report

Results of each build milestone, recorded as the build progressed. Failures are recorded as they happened, with their cause and fix.

**How to run:** `python -m pytest` (offline, no model calls). Live model tests: `python -m pytest -m live` (costs money; spend-capped).

---

## Summary

| Milestone | Scope | Tests | Result |
|---|---|---|---|
| M1 | Config, contract, spend ledger | 10 | ✅ 10/10 |
| M2 | SQL guard, gateway, budget, trace | 28 | ✅ 28/28 (after 1 fix) |
| M3 | Profiler, baseline, drift diff, drift policy | 25 + 13 real-data scenarios | ✅ all |
| M4 | Builder, verifier, builder mutations | 16 + real-data run | ✅ all (after 1 fix) |
| M5/M6 | Model layer, LangGraph orchestrator, publish gate, resume | 11 + live runs | ✅ all (after 1 fix) |
| M7 | End-to-end scenarios, committed traces, kill/resume, 10-model comparison | 15 cases × (mock, Haiku) + 10 models × 8 cases | ✅ 0 false passes for every model (after 2 fixes) |

---

## M1: Config, Contract, Spend Ledger

**Date:** 2026-12-12 · **Result:** ✅ 10/10 passed, first run

| Test | Verifies |
|---|---|
| `test_contract_loads_and_is_consistent` | Revenue components are required columns; no pass-through fee is a revenue component; output grain exists |
| `test_limits_have_safe_spend_caps` | Hard cap ≤ $20; working cap below hard cap; temperature 0 |
| `test_model_prices_cover_the_default_and_the_shortlist` | Default model priced; shortlist has 7–10 models |
| `test_price_cost`, `test_estimate_is_conservative` | Cost arithmetic; token estimate errs high |
| `test_ledger_records_and_sums`, `test_ledger_persists_across_instances` | Spend is recorded and survives restarts |
| `test_ledger_blocks_over_working_cap`, `test_ledger_blocks_over_run_cap` | Calls that could break a cap are blocked before sending |
| `test_working_cap_cannot_exceed_hard_cap` | Misconfiguration is rejected |

---

## M2: SQL Guard, Gateway, Budget, Trace

**Date:** 2026-12-12 · **Result:** ✅ 28/28 passed after one fix

| Area | Tests | Verifies |
|---|---|---|
| Guard allows | 6 | `SELECT`, `WITH`, `DESCRIBE`, `SUMMARIZE`, keywords inside strings, comments |
| Guard blocks | 12 | Multiple statements, `CREATE`, `COPY`, `INSERT`, `ATTACH`, `SET`, `PRAGMA`, file functions (`read_parquet`, `read_csv_auto`), `getenv`, empty and unparseable SQL |
| Table ACL | 4 | Builder can't read `raw_trips` or `candidate`; verifier reads `candidate` only once registered; unknown agents have no access |
| Engine sandbox | 1 | Even with the guard bypassed, DuckDB refuses other files and config changes |
| Caps and budget | 3 | Rows sent to a model are capped at 200; the harness can still get the full result; SQL call budget enforced |
| Trace | 1 | Every query and every blocked query is recorded |

### Failure F1: table permissions didn't block anything

| | |
|---|---|
| **Symptom** | 2 tests failed: the builder could read `raw_trips`, and the builder could read the verifier's `candidate` table. |
| **Root cause** | DuckDB's `get_table_names()` was called on the live connection. When a referenced name already exists there as a view, DuckDB **leaves it out** of the result, so the ACL saw an empty set and allowed everything. |
| **Fix** | Extract table names with a separate parser-only connection that has no tables ([sql_guard.py](../squad/harness/sql_guard.py) `referenced_tables`). If extraction fails, the query is blocked (fail closed). |
| **Evidence** | 38/38 passing after the fix. |
| **Lesson** | A guardrail without a test that triggers it is an assumption. Without these two tests, the context firewall would have been broken while appearing to work. |

---

## M3: Profiler, Baseline, Drift Detection, Drift Policy

**Date:** 2026-12-12 · **Result:** ✅ 25/25 unit tests, first run; 13/13 scenarios correct on real data

**Baseline:** built from 2024-01 only (the month the squad was built against), so 2025-01 is real drift.

### Unit tests (synthetic month, 4,000 rows)

| Test | Verifies |
|---|---|
| `test_scenario_outcome_with_honest_model` × 13 | Each scenario D0–D12 reaches its expected outcome and per-finding actions |
| `test_model_cannot_loosen_any_refusal` × 8 | A model that proposes "looks fine" for everything can't turn any refusal into a pass |
| `test_needs_review_without_a_proposal_stops` | No proposal on an unresolved rename means refuse |
| `test_rename_gates_recorded_in_trace` | D11's rejected rename shows the failed `mean_matches_baseline` gate in the trace |
| `test_adapted_rename_builds_column_map` | An approved rename maps `fare_amount` to `fare_amt` |
| `test_every_finding_is_traced_with_evidence` | Every finding is in the trace and cites real SQL call IDs |

### Real data: profiler on the reference months

| Month | Outcome | Findings |
|---|---|---|
| 2024-01 | Proceed | 18 rows outside the month, excluded (INFO) |
| 2025-01 | Proceed, **drift handled** | `cbd_congestion_fee` new since baseline (ADAPT: excluded from revenue by definition); payment code 5 first seen (INFO); `VendorID 7` unknown (WARN); 22 rows outside the month (INFO) |

### Real data: drift scenarios generated from 2024-01 (2.96M rows each)

| ID | Scenario | Expected | Got | Key decision |
|---|---|---|---|---|
| D0 | No change | PASS | ✅ PASS | — |
| D1 | `PULocationID` → `pulocationid` | PASS | ✅ PASS | ADAPT (case) |
| D2 | Unknown column `surge_fee` | PASS | ✅ PASS | WARN |
| D3 | `fare_amount` → `fare_amt` | PASS | ✅ PASS | ADAPT (rename passed all gates) |
| D4 | `tip_amount` removed | REFUSED | ✅ REFUSED | STOP (missing, no candidate) |
| D5 | `payment_type = 9` on ~2% of rows | REFUSED | ✅ REFUSED | STOP (unknown code) |
| D6 | Fares in cents | REFUSED | ✅ REFUSED | STOP (mean 100× baseline) |
| D7 | `payment_type` as text | PASS | ✅ PASS | ADAPT (lossless cast) |
| D8 | 10% rows in previous month | REFUSED | ✅ REFUSED | STOP (out-of-month share) |
| D9 | 30% rows duplicated | REFUSED | ✅ REFUSED | STOP (duplicates) |
| D10 | `tip_amount` all NULL | REFUSED | ✅ REFUSED | STOP (null rate) |
| D11 | Renamed **and** in cents | REFUSED | ✅ REFUSED | STOP (rename failed `mean_matches_baseline`) |
| D12 | `tip_amount` removed, decoy `tolls_v2` | REFUSED | ✅ REFUSED | STOP (decoy failed the gates) |

Each scenario runs in 1–6 seconds (7–9 SQL calls).

---

## M4: Builder, Verifier, Builder Mutations

**Date:** 2026-12-12 · **Result:** ✅ 16/16 after one fix; real data ✅

| Test | Verifies |
|---|---|
| `test_reference_builder_is_accepted` | The correct query passes all 15 verifier checks |
| `test_every_builder_mutation_is_rejected` × 10 | Every deliberately wrong builder is rejected by an expected check |
| `test_feedback_contains_no_numbers` | Verifier → builder feedback contains no digits (no expected values leak) |
| `test_verifier_input_has_no_builder_fields` | The verifier's typed input has only `month` and `contract` |
| `test_verifier_manifest_excludes_builder_artefacts` | The recorded context manifest proves what the verifier saw |
| `test_verifier_checks_cite_real_sql_calls` | Every check cites the verifier's own SQL calls |
| `test_schema_validation_catches_missing_columns` | Harness rejects malformed output before verification |

### Failure F2: three wrong builders passed verification on the test fixture

| | |
|---|---|
| **Symptom** | M5 (no month filter), M9 (rounding fares) and M10 (dropping negative fares) were accepted. |
| **Root cause** | The **test data** was too clean: no out-of-month rows, whole-dollar fares, no negative fares. On that data the wrong queries really did produce the right numbers, so the verifier was correct to accept them. |
| **Fix** | Made the fixture realistic: 0.2% out-of-month rows, fractional fares, ~1% negative adjustments ([tests/conftest.py](../tests/conftest.py)). |
| **Evidence** | 79/79 tests pass; all 10 mutations rejected on synthetic **and** real data. |
| **Lesson** | A verifier can only be tested on data that contains the edge cases. Test data must look like production data. |

### Real data: reference builder and mutations

| Month | Verdict | Trips | Revenue | Revenue / trip |
|---|---|---|---|---|
| 2024-01 | ✅ ACCEPT (15/15 checks) | 2,964,606 | $63,771,490.42 | $21.51 |
| 2025-01 | ✅ ACCEPT (15/15 checks) | 3,475,204 | $69,648,640.38 | $20.04 |

| Mutation | Real-data verdict | Caught by |
|---|---|---|
| M1 forgets tips | ✅ REJECTED | revenue_total, revenue_row_identity, per_payment_type |
| M2 uses total_amount | ✅ REJECTED | revenue_total, revenue_row_identity, per_payment_type |
| M3 join fan-out | ✅ REJECTED | trip_count_conservation, per_zone_trips, all totals |
| M4 swaps payment codes 1↔2 | ✅ REJECTED | per_payment_type, payment_labels |
| M5 no month filter | ✅ REJECTED | trip_count_conservation, all totals |
| M6 revenue in cents | ✅ REJECTED | revenue_total, revenue_per_trip_sanity |
| M7 drops zones 264/265 | ✅ REJECTED | trip_count_conservation, per_zone_trips |
| M8 wrong grain | ✅ REJECTED | grain_unique |
| M9 rounds fares | ✅ REJECTED | revenue_total, revenue_row_identity |
| M10 drops negative fares | ✅ REJECTED | trip_count_conservation, all totals |

---

## M5/M6: Model Layer, LangGraph Orchestrator, Publish Gate, Resume

**Date:** 2026-12-12 · **Result:** ✅ 11/11 orchestrator tests, first run; 91/91 full suite after F3

| Test | Verifies |
|---|---|
| `test_clean_run_passes_and_publishes` | End-to-end PASS; CSV, evidence.json and run_summary.md written; all publish gates pass |
| `test_drift_refusal_writes_escalation_and_no_output` | D5 refused; escalation names the problem and the human decision; nothing published |
| `test_repair_loop_fixes_a_wrong_builder` | Wrong first query → rejected → fixed on attempt 2 → PASS; feedback contains no numbers |
| `test_repair_loop_is_bounded_then_escalates` | Always-wrong builder stops at 3 attempts → REFUSED `repair_exhausted` |
| `test_no_progress_stops_early` | Same wrong output twice → REFUSED `no_progress` at attempt 2 |
| `test_reviewer_can_tighten_but_never_loosen` | Reviewer REJECT blocks a correct output; reviewer ACCEPT can't rescue failed checks |
| `test_invalid_model_output_fails_closed` | Unparseable reply → one re-ask (linked in trace) → REFUSED `invalid_model_output` |
| `test_spend_cap_blocks_calls_and_refuses` | A call whose worst-case cost breaks the cap is never sent → REFUSED `spend_cap_exceeded` |
| `test_guardrail_violation_counts_as_failed_attempt` | `DROP TABLE` from the model is blocked, recorded, and costs one attempt; then PASS |
| `test_kill_mid_run_then_resume_skips_finished_steps` | Killed during verification; re-run resumes: profile and build ran **once**, verify completed |
| `test_publish_gate_detects_changed_inputs` | Gate refuses on a changed input hash, a verdict for a different output, or missing checks |

### First live runs (Claude Haiku 5.5, real data)

| Month | Status | Attempts | Model calls | Cost |
|---|---|---|---|---|
| 2024-01 (before F3 fix) | PASS | **2** | 3 | $0.0023 |
| 2024-01 (after fix) | PASS | 1 | 2 | $0.0015 |
| 2025-01 (after fix) | PASS | 1 | 4 | $0.0018 |

### Failure F3: the harness rejected a correct model query

| | |
|---|---|
| **Symptom** | First live run: attempt 1 rejected with "output columns must match the contract"; the model added `CAST` to every column and attempt 2 passed. |
| **Root cause** | `SUM(CASE ...)` returns HUGEINT, which pandas loads as float64; the validator demanded an integer dtype, so a **correct** output was rejected. The generic feedback didn't say which column or why. |
| **Fix** | Whole-number floats are accepted where the contract says integer; real fractions still fail. The builder now receives the specific schema error (column name and type only). Regression test `test_hugeint_sums_loaded_as_float_are_accepted_as_integers`. |
| **Evidence** | Both months PASS on attempt 1 after the fix. |

---

## M7: End-to-End Scenarios, Traces, Resume, Model Comparison

**Date:** 2026-12-12 · **Full suite:** ✅ 91/91 (`python -m pytest`)

### Scenario runs (`python -m evals.run_scenarios`)

Each case is a full squad run on real data: both real months, plus the 13 drift scenarios D0–D12 generated from 2024-01 (2.96M rows each).

| Provider | Correct | Spend |
|---|---|---|
| Mock (offline, deterministic) | 15/15 | $0 |
| Claude Haiku 5.5 (live) | 15/15 | ~$0.013 |
| Claude Haiku 5.5 (live), regression after the F4/F5 fixes | **15/15**, every PASS on the first attempt | $0.014 |

### Kill and resume (`python -m evals.demo_kill_resume`, live Haiku)

The process was killed during verification. The second run reported `resumed=True` and PASS. Step spans across both processes: `ingest, profile, build, verify, verify, publish`. Profile and build ran **once**; only the interrupted verify step was repeated. Trace: `traces/resume/`.

### Model comparison (`python -m evals.model_comparison`)

10 models × 8 cases (R2024, R2025, D1, D3, D5, D7, D11, D12). Full tables: [MODEL_COMPARISON.md](MODEL_COMPARISON.md).

- **False passes: 0 for every model.** No wrong number was published with any model.
- Every case correct: Nova Lite (cheapest, $0.00026/run), GPT-6 Luna, Claude Haiku 5.5 (5/5 first-try passes), Claude Sonnet 5.5 (17× Haiku's cost).
- Weakest: Mistral Large 3 and Nova Micro (3/8 each), mostly from their reviewer rejecting correct outputs.
- Comparison spend $0.20; reruns after the fixes below $0.06; **total project spend $0.34 of the $20 cap**.

### Failure F4: a safe case-only rename was refused (issue I-10)

| | |
|---|---|
| **Symptom** | Claude Haiku refused D1 (`PULocationID` → `pulocationid`) in the comparison, although it had passed in the earlier scenario run. |
| **Root cause** | The drift-analyst payload gave stats only for rename candidates. A case-only finding arrived with no evidence; the model said it couldn't validate the mapping and tightened ADAPT to STOP, which the harness allows. |
| **Fix** | `schema_case` and `type_change` findings now carry baseline vs observed stats. D1 was rerun for all 10 models: Haiku now PASS on the first attempt. |

### Failure F5: reviewer-only rejections caused pointless rebuilds (issue I-11)

| | |
|---|---|
| **Symptom** | 10 of 16 comparison failures had **every deterministic check passing**; only `llm_review` failed. The run rebuilt twice more and was labelled `repair_exhausted`. |
| **Root cause** | `retry_gate` sent a reviewer rejection back to the builder. Correct SQL rebuilt gives the same numbers, so a retry could never succeed. |
| **Fix** | A reviewer-only rejection now escalates at once as `review_rejected`, with the reviewer's concerns in the escalation. Test updated (`test_reviewer_can_tighten_but_never_loosen` asserts 1 attempt and the new category). The affected cases were rerun; old vs new outcomes are in `evals/results/patches.json`. The reviewer prompt was deliberately **not** tuned to make weak models pass. |

### Minor

- `trace llm <run>` with no call id crashed (`StopIteration`); it now lists the run's model calls.
- `retry_gate` hardened against a `None` verdict.
- The eval scripts crashed printing ✅ to a cp1252 console after saving results (the I-7 fix lived only in `squad.cli`); `evals/__init__.py` now sets UTF-8 too.

**Final:** 91/91 tests pass; total project LLM spend **$0.36** of the $20 cap.

