# Product Requirements Document: Revenue Agent Squad

| | |
|---|---|
| **Product** | Revenue Agent Squad |
| **Version** | 1.0 |
| **Date** | 2026-12-12 |
| **Status** | Approved for build |
| **Source brief** | Take-Home Assignment, Member of Technical Staff (8-hour timebox) |

---

## 1. Summary

The Revenue Agent Squad produces a **monthly revenue summary by pickup zone and payment type** from NYC yellow taxi trip records. It's built for a finance team that must be able to trust every number it receives.

The source data changes shape from month to month. The squad must **detect those changes**, **adapt only when it can prove the adaptation is safe**, have every result checked by an **independent verifier**, and **refuse with a clear explanation** rather than publish a number it can't stand behind.

---

## 2. Problem Statement

- Finance teams need a monthly revenue figure they can rely on without re-checking it themselves.
- The upstream data is outside our control. Columns are added, renamed or retyped, new category codes appear, and value distributions shift.
- A pipeline that silently absorbs such a change produces a **confident, wrong number**, the worst possible outcome.
- The squad will be evaluated on an **unseen month containing a deliberate change**.

---

## 3. Goals and Non-Goals

### 3.1 Goals

| ID | Goal |
|---|---|
| G1 | Produce revenue by pickup zone × payment type for any requested month with one command. |
| G2 | Detect every change in the source relative to the known baseline, and record a decision for each: adapt, warn or stop. |
| G3 | Verify every output with an agent that sees only the output and the contract. |
| G4 | Repair rejected outputs through a bounded retry loop, then escalate. |
| G5 | Refuse, with a human-readable escalation, whenever correctness can't be established. |
| G6 | Survive process termination and resume without repeating finished work. |
| G7 | Record a complete trace: who did what, what was checked, and why the result was accepted or refused. |
| G8 | Bound cost and step count on every run. |

### 3.2 Non-Goals

- Real-time or streaming processing.
- Dashboards or visualisation beyond the summary files.
- Green, FHV or other taxi datasets.
- Forecasting or anomaly explanation beyond what verification needs.
- Hosted infrastructure; the squad runs locally.

---

## 4. Users and Stakeholders

| Stakeholder | Need |
|---|---|
| Finance team | A correct summary, or a clear statement of why none was produced |
| On-call data owner (human escalation target) | Enough context in an escalation to decide quickly |
| Evaluators | One command to run, readable traces, evidence of verification and drift handling |

---

## 5. Data

### 5.1 Sources

| Source | Location |
|---|---|
| Yellow taxi trips (one Parquet file per month) | `https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_YYYY-MM.parquet` |
| Taxi zone lookup | `https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv` |

Reference months: **2024-01** and **2025-01**.

### 5.2 Observed Facts (from profiling the reference months)

| Observation | 2024-01 | 2025-01 |
|---|---|---|
| Rows | 2,964,624 | 3,475,226 |
| Columns | 19 | 20 |
| Schema difference | — | **`cbd_congestion_fee` added** (Manhattan congestion pricing, $0.75) |
| Pickup timestamps outside the month | 18 | 22 |
| `payment_type` values present | 0–4 | 0–5 |
| Share of `payment_type = 0` | 4.7% | 15.5% |
| Rows with negative `fare_amount` | 37,448 | 144,118 |
| `VendorID` values | 1, 2, 6 | 1, 2, 6, **7** |
| Distinct pickup zones | 260 | 261 |

### 5.3 Data Quality Findings That Shape the Design

1. **`extra` is not consistent across vendors.** For `VendorID = 1`, `extra` already includes the $2.50 congestion surcharge (and the $0.75 CBD fee in 2025), which is also reported in its own column. `total_amount` doesn't equal the sum of its components on 761k rows (2024-01) and 1.1M rows (2025-01).
2. **`payment_type = 0` rows have NULL fee columns** (`RatecodeID`, `congestion_surcharge`, `Airport_fee`), while `total_amount` still includes those fees.
3. **Negative amounts are common** and concentrated in payment types 2–4 (cash, no charge, dispute) and type 0.
4. **Tips are recorded only for card payments.** Cash tips are invisible in the data.

---

## 6. Revenue Definition

> **Revenue = `fare_amount` + `tip_amount`**, summed over in-scope trips.

| Component | Treatment | Reason |
|---|---|---|
| `fare_amount` | **Included** | Time-and-distance meter fare: the core service revenue |
| `tip_amount` | **Included** | Earned by the operator/driver; recorded for card payments only |
| `extra` | **Excluded**, reported separately | Its meaning varies by vendor; for Vendor 1 it embeds pass-through congestion fees (§5.3) |
| `tolls_amount` | Excluded | Reimbursement of a cost paid on the rider's behalf |
| `mta_tax`, `improvement_surcharge`, `congestion_surcharge`, `Airport_fee`, `cbd_congestion_fee` | Excluded | Government pass-through collections, not operator revenue |
| `total_amount` | Reported as **gross billed**, for reference only | Includes pass-throughs; not consistent with its components |

**Scope rules**

| Rule | Decision |
|---|---|
| Month | A trip belongs to the month of `tpep_pickup_datetime`; rows outside the month are excluded and counted. |
| Negative amounts | Kept (they are real adjustments); their count and sum are reported. |
| Payment types | All known codes reported as separate rows. |
| Unknown zones (264, 265) | Kept as their own rows. |
| Cash tips | Not recorded in the source; cash revenue is understated and labelled as such. |

Because revenue is defined by **named components**, a new fee column can't silently change it.

---

## 7. Functional Requirements

### 7.1 Execution

| ID | Requirement |
|---|---|
| FR-1 | `python -m squad run --month YYYY-MM` runs the full pipeline end to end. |
| FR-2 | The squad downloads and caches the month's file and the zone lookup if not present. A local file can be supplied with `--source <path>` (used for synthetic drift scenarios). |
| FR-3 | Every run ends in exactly one terminal status: **`PASS`** (published) or **`REFUSED`** (escalated). |
| FR-4 | The process exits with code 0 for `PASS` and a non-zero code for `REFUSED`. |

### 7.2 Agents

| ID | Agent | Responsibility | Uses an LLM for |
|---|---|---|---|
| FR-5 | **Profiler / Drift Sentinel** | Profiles the source with SQL, compares it with the baseline, and produces a drift report with a decision per finding | Interpreting findings that rules can't settle (e.g. proposing a mapping for a renamed column) |
| FR-6 | **Builder** | Writes and runs the SQL that produces the summary, using the contract and the approved column map | Writing the SQL and repairing it after a rejection |
| FR-7 | **Verifier** | Independently checks the output against the contract using its own SQL on the raw data | Reviewing the output for anomalies; it may reject, never override a failed check |
| FR-8 | **Orchestrator** (not an agent) | Sequences agents, enforces policy and budgets, checkpoints state, runs the publish gate | — |

### 7.3 Drift Handling

| ID | Requirement |
|---|---|
| FR-9 | The source schema and statistics are compared against a versioned baseline built from the reference months. |
| FR-10 | Each finding receives one decision: **ADAPT** (handled, logged), **WARN** (proceed, flagged in the report) or **STOP** (refuse). |
| FR-11 | The model may propose a decision, but deterministic rules decide. The model can make a decision stricter, never looser. |
| FR-12 | No drift may be silently absorbed: every finding appears in the trace and in the run summary. |

**Drift policy**

| Finding | Decision |
|---|---|
| Known optional column added (e.g. `cbd_congestion_fee`) | ADAPT: not a revenue component |
| Unknown column added | WARN: not used by the revenue definition |
| Column name differs only in case | ADAPT: case-insensitive mapping |
| Required column missing, rename proposed | ADAPT only if the candidate's type and statistics match the baseline; otherwise STOP |
| Required column missing, no valid candidate | STOP |
| Type change that casts losslessly | ADAPT |
| Type change that doesn't cast losslessly | STOP |
| New `payment_type` code | STOP: money that can't be classified isn't reported |
| New `VendorID` | WARN |
| Revenue component mean outside tolerance (e.g. unit change) | STOP |
| Required column null rate above threshold | STOP |
| Rows outside the month above threshold | STOP |
| Row count outside the expected range | STOP |
| Duplicate trip rows above threshold | STOP |

### 7.4 Verification

| ID | Requirement |
|---|---|
| FR-13 | The verifier receives only the contract, the builder's output table and read access to the raw data. It never receives the builder's SQL, prompts or reasoning. |
| FR-14 | The verifier computes its control figures with its own queries. |
| FR-15 | The verifier returns **ACCEPT** with evidence, or **REJECT** with reasons. |

**Minimum checks**

| Check | Catches |
|---|---|
| Output schema matches the contract | Malformed output |
| Grain is unique on (zone, payment type) | Duplicate groups |
| Trip count equals in-scope raw rows | Dropped or duplicated rows, bad joins |
| Revenue total equals an independent control total (tolerance $0.01) | Wrong formula, missing component |
| Per-payment-type totals match | Mis-mapped payment codes |
| Every zone exists in the zone lookup | Bad join |
| No null revenue values | Broken arithmetic |
| Revenue per trip within the sanity range | Unit errors |

### 7.5 Repair Loop and Refusal

| ID | Requirement |
|---|---|
| FR-16 | On REJECT, the builder receives the failed check names and failure categories only, never the verifier's expected values. |
| FR-17 | At most **3** build attempts per run. When exhausted, the run is REFUSED. |
| FR-18 | If the builder returns an identical output twice in a row, the loop stops early. |
| FR-19 | A refusal writes `refusal.json` and a human-readable `escalation.md` stating what happened and what a human must decide. |
| FR-20 | Any unhandled error, timeout, invalid model output or exhausted budget results in a refusal (fail closed). |

### 7.6 Durable State

| ID | Requirement |
|---|---|
| FR-21 | Each completed step is checkpointed in SQLite together with its artefact path and hash. |
| FR-22 | Re-running the same month resumes the latest unfinished run and skips completed steps. `--fresh` forces a new run. |
| FR-23 | Artefacts are written atomically (temporary file, then rename). |

### 7.7 Observability

| ID | Requirement |
|---|---|
| FR-24 | Every SQL call and model call passes through harness wrappers that record it; agents can't call the database or the model directly. |
| FR-25 | Each model call record stores the model ID, parameters, full input messages, raw response, parsed result, token counts, latency and cost. |
| FR-26 | Each agent turn records a context manifest listing its inputs and the inputs withheld by policy. |
| FR-27 | Each decision records the evidence (query IDs) it relied on. |
| FR-28 | Each run produces `summary.md` explaining the outcome in plain language. |

---

### 7.8 Technology Decisions

| Area | Choice | Reason |
|---|---|---|
| Language | Python 3.12 | Standard for data and agent work |
| Query engine | DuckDB | Real SQL directly on Parquet; no server; read-only mode |
| Orchestration | **LangGraph** `StateGraph` | The brief's named framework. The graph owns the flow (profile → build → verify → repair loop → publish or refuse). Every guarantee (context firewall, budgets, publish gate) stays in the harness code, independent of the framework. |
| State store | LangGraph SQLite checkpointer + artefact files | Checkpoint after every node; a killed run resumes from the last completed node with the same thread ID |
| Validation | Pydantic | Typed agent inputs and outputs |
| Model access | Amazon Bedrock Converse API (boto3) | One interface for all providers in the comparison |
| Tests | pytest | — |

## 8. Harness Guardrails

| ID | Guardrail |
|---|---|
| HG-1 | SQL runs on a read-only DuckDB connection, through a single gateway. |
| HG-2 | Only `SELECT`, `WITH`, `DESCRIBE` and `SUMMARIZE` statements are allowed; single statement per call. |
| HG-3 | File access is limited to the month's source file and the zone lookup. |
| HG-4 | Per-query timeout and caps on rows returned to an agent. |
| HG-5 | Each agent has an allowlist of tools. |
| HG-6 | Agent outputs are schema-validated; one re-ask on invalid output, then refusal. |
| HG-7 | Contract, baseline and source are hashed at start and re-checked at the publish gate. |
| HG-8 | Only the publish gate writes to the output directory. |

---

## 9. Non-Functional Requirements

| ID | Requirement | Target |
|---|---|---|
| NFR-1 | End-to-end run time (data cached) | < 3 minutes |
| NFR-2 | Setup time from README | < 10 minutes |
| NFR-3 | Model calls per run | ≤ 15 |
| NFR-4 | Model cost per run (default model) | < $0.05 |
| NFR-5 | Total LLM spend for the whole project, including the model comparison | **≤ $20**, enforced by a persistent spend ledger that blocks any call that would exceed the cap |
| NFR-6 | Reproducibility | Temperature 0; recorded model responses allow replay without credentials |
| NFR-7 | Offline mode | A deterministic mock model lets tests and the README demo run without credentials |
| NFR-8 | Secrets | Credentials are never written to traces, logs or the repository |

---

## 10. Model Provider and Selection

- **Provider:** Amazon Bedrock (Converse API), us-east-1.
- **Access:** 73 text models verified accessible on 2026-12-12.
- **Default model:** chosen by the model comparison (§12.3); development uses a low-cost model.
- The model is configurable per run (`--model`).

**Comparison shortlist** (cost-efficient models from different providers, plus one mid-priced reference; prices are Bedrock on-demand, us-east-1, USD per 1M tokens):

| # | Model | Bedrock ID | Input | Output | Role |
|---|---|---|---|---|---|
| 1 | Amazon Nova Micro | `amazon.nova-micro-v1:0` | 0.035 | 0.14 | Cheapest floor |
| 2 | Amazon Nova Lite | `amazon.nova-lite-v1:0` | 0.06 | 0.24 | Low cost |
| 3 | GLM 4.7 Flash | `zai.glm-4.7-flash` | 0.07 | 0.40 | Low cost |
| 4 | Claude Haiku 5.5 | `us.anthropic.claude-haiku-5-5` | 0.11 | 0.55 | Low cost, strong |
| 5 | GPT-6 Luna | `us.openai.gpt-6-luna` | 0.11 | 0.55 | Low cost, strong |
| 6 | GPT-OSS 120B | `openai.gpt-oss-120b-1:0` | 0.15 | 0.60 | Open-weight |
| 7 | Qwen3 32B | `qwen.qwen3-32b-v1:0` | 0.15 | 0.60 | Open-weight |
| 8 | Llama 4 Scout 17B | `us.meta.llama4-scout-17b-instruct-v1:0` | 0.17 | 0.66 | Open-weight |
| 9 | Mistral Large 3 | `mistral.mistral-large-3-675b-instruct` | 0.50 | 1.50 | Larger open-weight |
| 10 | Claude Sonnet 5.5 | `us.anthropic.claude-sonnet-5-5` | 2.20 | 11.00 | Quality reference |

Higher-priced models (e.g. Opus, GPT-6 Astra, GPT-5.x Sol) are deliberately excluded to protect the budget.

---

## 11. Outputs

```
outputs/YYYY-MM/
├── revenue_by_zone_payment.csv   # the summary
├── evidence.json                 # verifier checks: expected, actual, result
└── run_summary.md                # plain-language account of the run

refusals/YYYY-MM/                 # only when refused
├── refusal.json
└── escalation.md

runs/<run_id>/                    # trace, model I/O, manifests, checkpoints
```

**Summary columns**

| Column | Description |
|---|---|
| `pickup_zone_id`, `borough`, `zone` | Pickup location |
| `payment_type`, `payment_type_label` | Payment code and name |
| `trips` | In-scope trip count |
| `fare_revenue` | Sum of `fare_amount` |
| `tip_revenue` | Sum of `tip_amount` |
| `revenue` | `fare_revenue + tip_revenue` |
| `gross_billed` | Sum of `total_amount` (reference only) |
| `negative_amount_trips` | Trips with a negative fare or tip |

---

## 12. Testing and Evaluation

### 12.1 Automated Tests

| Suite | Content |
|---|---|
| Unit | Each harness component and agent, with the mock model |
| Drift scenarios | Synthetic variants of a reference month, each with an expected outcome (see below) |
| Builder mutations | Deliberately wrong builders that the verifier must reject |
| Guardrails | Forbidden SQL, context leakage, budget exhaustion, invalid model output |
| Resume | Kill mid-run, resume, compare with a clean run |

**Drift scenarios**

| ID | Mutation | Expected |
|---|---|---|
| D0 | None | PASS |
| D1 | `PULocationID` renamed to `pulocationid` (required column, case only) | PASS (ADAPT) |
| D2 | Unknown column added | PASS (WARN) |
| D3 | `fare_amount` renamed to `fare_amt` | PASS (ADAPT, stats verified) |
| D4 | `tip_amount` removed | REFUSED |
| D5 | `payment_type = 9` introduced | REFUSED |
| D6 | `fare_amount` in cents (×100) | REFUSED |
| D7 | `payment_type` stored as text | PASS (ADAPT, lossless cast) |
| D8 | 10% of rows shifted to the previous month | REFUSED |
| D9 | 30% of rows duplicated | REFUSED |
| D10 | `tip_amount` all NULL | REFUSED |
| D11 | `fare_amount` renamed **and** converted to cents (a plausible rename that must fail the gates) | REFUSED |
| D12 | `tip_amount` removed; unrelated new column `tolls_v2` present as a decoy | REFUSED |

### 12.2 Testing Report
Results of every build phase are recorded in `docs/TESTING_REPORT.md`.

### 12.3 Model Comparison
After the build, the 10 shortlisted models (§10) are run on the same scenario set. Recorded per model: outcome correctness, model calls, input and output tokens, cost, latency and retries. Results go in `docs/MODEL_COMPARISON.md`, with a recommended default model.

Cost controls for the comparison:
- A projected cost is computed before starting; the comparison doesn't start if it would exceed the remaining budget.
- Each model has its own spend cap; a model that reaches it is stopped and reported as such.
- The global ledger cap (§9, NFR-5) applies to every call.

---

## 13. Deliverables

| Deliverable | Location |
|---|---|
| Repository with a README that runs in 10 minutes | `README.md` |
| Design note, two pages maximum | `docs/DESIGN_NOTE.md` |
| Trace of a clean pass | `traces/clean_pass/` |
| Trace of drift caught and handled | `traces/drift_handled/` |
| Trace of a refusal | `traces/refusal/` |
| Output and verifier evidence for 2024-01 and 2025-01 | `outputs/2024-01/`, `outputs/2025-01/` |
| Testing report | `docs/TESTING_REPORT.md` |
| Model comparison report | `docs/MODEL_COMPARISON.md` |

---

## 14. Assumptions

| ID | Assumption |
|---|---|
| A1 | Revenue is operator revenue: fare plus recorded tips (§6). |
| A2 | A trip belongs to the month of its pickup timestamp. |
| A3 | `payment_type = 0` is a valid code (flex fare / unspecified) and is reported as its own row. |
| A4 | Thresholds are set from two reference months and are judgement calls, documented in the contract. |
| A5 | "Escalate to a human" means producing an escalation file; no paging integration. |
| A6 | The unseen evaluation month is a yellow taxi file of the same general format. |
| A7 | "The verifier sees the output and the contract" allows the verifier read access to the raw source, so it can compute its own control totals; what it must never see is the builder's work. |
| A8 | The 8-hour timebox applies to the core squad (M1–M7); the model comparison (M8) is an extra requested on top of the brief. |

---

## 15. Risks and Known Limitations

| Risk | Mitigation / Status |
|---|---|
| A semantic change with unchanged name, type and distribution goes undetected | Accepted limitation; documented |
| Builder and verifier share the contract; a wrong contract fools both | Contract is versioned, hashed and human-reviewed |
| Thresholds from only two months may refuse a legitimate month | Bands set wide; STOP reserved for clear breakage |
| A model proposes a wrong column mapping | Mapping accepted only if type and statistics match the baseline |
| Model or API outage | Fail closed; mock mode for demos |
| Cost overrun | Persistent spend ledger with a hard cap |

---

## 16. Milestones

| # | Milestone | Exit criterion |
|---|---|---|
| M1 | Project skeleton, config, contract, spend ledger | Unit tests pass |
| M2 | SQL gateway and guardrails | Guardrail tests pass |
| M3 | Profiler and drift policy | Drift scenarios classified correctly (deterministic) |
| M4 | Builder and verifier | Both reference months PASS; builder mutations rejected |
| M5 | Orchestrator, repair loop, refusal, resume | Resume test passes; refusal package produced |
| M6 | LLM integration (Bedrock) and observability | Live run on the default model; trace complete |
| M7 | Synthetic scenarios and the three required traces | All scenarios match expectations |
| M8 | Model comparison | Report produced within budget |
| M9 | README, design note, final testing report | All deliverables present |
