# Revenue Agent Squad

An agent squad that produces a **monthly NYC yellow-taxi revenue summary by pickup zone and payment type** that a finance team can trust. It detects when the source data has changed shape, adapts only when it can prove the adaptation is safe, has every result checked by an independent verifier, and **refuses with an escalation rather than ship a wrong number**.

Built with **LangGraph** (orchestration + SQLite checkpoints), **DuckDB** (all data access through real SQL) and **Amazon Bedrock** (models). Design in [docs/DESIGN_NOTE.md](docs/DESIGN_NOTE.md).

---

## Run It in 10 Minutes

**Requirements:** Python 3.11+, ~200 MB disk, internet access (downloads the month's file from NYC TLC).

```bash
pip install -r requirements.txt

# 1) Offline, no credentials: deterministic mock model, real data
python -m squad run --month 2024-01 --model mock

# 2) Live models (Amazon Bedrock): put AWS keys in .env, then run any month
cp .env.example .env        # fill in AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY
python -m squad run --month 2025-01
```

This is the one command: `python -m squad run --month YYYY-MM`. It downloads the month if needed, then profiles, checks for drift, builds, verifies, repairs if needed, and publishes or refuses.

| Exit code | Meaning | Where to look |
|---|---|---|
| `0` | **PASS**: published | `outputs/YYYY-MM/` (CSV, `evidence.json`, `run_summary.md`) |
| `1` | **REFUSED**: not published | `refusals/YYYY-MM/` (`refusal.json`, `escalation.md`) |
| `2` | Couldn't obtain the source | stderr |

Every run prints a step-by-step log as it goes. It shows each agent's step, what the agent was given and what was withheld from it (the context firewall), every SQL query with its result rows, every model call with tokens, cost and the model's answer, each drift finding and decision with its reason, every verifier check with expected vs actual, and the publish gates.

```bash
python -m squad run --month 2025-06        # step-by-step log
python -m squad run --month 2025-06 -v     # + full SQL, full model prompts and replies
python -m squad run --month 2025-06 -q     # final result only
python -m squad trace log <run_id> [-v]    # replay any past run's log
```

The verbose log is always saved to `runs/<run_id>/run.log`, whatever the console level, so a run can be debugged later without re-running it. Offline `--model mock` runs publish under `<month>-mock` so they never overwrite real outputs.

Every run writes its full trace to `runs/<run_id>/`. Explain any outcome:

```bash
python -m squad trace why  <run_id>    # causal chain: outcome -> checks / drift findings -> the SQL behind them
python -m squad trace show <run_id>    # timeline of steps, queries, model calls, checks, decisions
python -m squad trace llm  <run_id> l1 # exactly what a model saw and answered
python -m squad spend                  # LLM spend so far (hard-capped)
```

Re-running the same month resumes an unfinished run (kill it mid-way and run again); `--fresh` starts over.

---

## Results

| Month | Status | Trips | Revenue (fare + tips) | Drift handled | Evidence |
|---|---|---|---|---|---|
| 2024-01 | ✅ PASS | 2,964,606 | **$63,771,490.42** | none (baseline month) | [outputs/2024-01](outputs/2024-01) |
| 2025-01 | ✅ PASS | 3,475,204 | **$69,648,640.38** | new `cbd_congestion_fee` column (adapted), new `VendorID 7` (warned), first `payment_type 5` (noted) | [outputs/2025-01](outputs/2025-01) |

**Revenue = `fare_amount + tip_amount`.** Excluded: government pass-through fees, tolls, and `extra` (for Vendor 1 it already contains the congestion surcharge; see the design note). `total_amount` is reported as `gross_billed` for reference. Tips are recorded for card payments only, so cash revenue is understated.

### Committed traces ([traces/](traces))

| Trace | What it shows |
|---|---|
| [clean_pass](traces/clean_pass) | Real 2024-01: profile → build → 16/16 checks → published |
| [drift_handled](traces/drift_handled) | Real 2025-01 against the 2024-01 baseline: schema drift caught, adapted, published |
| [drift_handled_rename](traces/drift_handled_rename) | `fare_amount` renamed: model proposes the mapping, deterministic gates accept it |
| [refusal](traces/refusal) | Unknown `payment_type 9`: refused with an escalation; nothing published |
| [repair_loop](traces/repair_loop) | Verifier rejects attempt 1, builder fixes it on attempt 2 |
| [resume](traces/resume) | Process killed mid-run; re-run resumes without redoing finished steps |

### Evidence you can check

Every run made while building and evaluating this is committed, not just the examples.

| Where | What |
|---|---|
| [outputs/](outputs) | Published months: `revenue_by_zone_payment.csv`, `evidence.json` (every check, gate and input hash), `run_summary.md`. 2024-01 and 2025-01 are the deliverables; 2025-06 is an extra unseen month |
| [refusals/](refusals) | 2022-03, an unseen month correctly refused (disputes recorded as negative reversals of cash trips): `escalation.md`, `refusal.json` |
| [runs/](runs) | All 150+ runs: `run.log` (readable, step by step: every SQL query and result, every prompt and model reply, every decision), `trace.jsonl`, `blobs/`, `artifacts/` (drift decision, each attempt's SQL, output and verdict). Run ids match those in the docs |
| [evals/results/](evals/results) | Per-model, per-case results; `patches.json` records cases rerun after harness fixes (old vs new) |
| [evals/out/](evals/out) | Outputs and escalations for every scenario run |
| `evals/*_log.txt` | Console logs of the model comparison, reruns and regression |
| [docs/TESTING_REPORT.md](docs/TESTING_REPORT.md) | Every milestone, every failure and its fix |

Replay any run without re-running it: `python -m squad trace log <run_id>` (add `-v` for full prompts and SQL), or `python -m squad trace why <run_id>`.

### Model choice ([docs/MODEL_COMPARISON.md](docs/MODEL_COMPARISON.md))

10 Bedrock models, each run end to end on 8 cases (both real months and 6 drift scenarios). **No model ever produced a false pass.** The deterministic verifier and publish gates decide what ships, so model quality shows up only as cost and refusals.

| Model | Correct | First-try passes | Cost per run |
|---|---|---|---|
| Amazon Nova Lite (cheapest with every case correct) | 8/8 | 2/5 | $0.00026 |
| **Claude Haiku 5.5** (default: every case correct, all on the first attempt) | 8/8 | 5/5 | $0.00109 |
| Claude Sonnet 5.5 | 8/8 | 5/5 | $0.01811 |
| Mistral Large 3 (its reviewer rejected correct outputs) | 3/8 | 0/5 | $0.00135 |

Use another model with `--model <bedrock-model-id>`. Total LLM spend for the whole project, comparison included: **$0.34** (hard cap $20, enforced in code).

---

## Try a Drift Scenario

```bash
python -m evals.drift_generator --base data/raw/yellow_tripdata_2024-01.parquet --only D6
python -m squad run --month 2024-01 --source data/scenarios/yellow_tripdata_2024-01__D6.parquet --label D6-test
python -m evals.run_scenarios --model mock          # all 15 cases, scorecard
```

13 scenarios (D0–D12): renames, case changes, new columns, type changes, unknown codes, unit changes, out-of-month rows, duplicates, nulled columns, and plausible-but-wrong renames the model might accept. See [evals/scenarios.py](evals/scenarios.py).

---

## Tests

```bash
python -m pytest            # 91 tests, offline, ~30 s
```

Guardrails, drift policy, every scenario, 10 deliberately wrong builders the verifier must reject, the repair loop, refusals, spend cap, and kill-and-resume. Results by milestone, including what failed and how it was fixed: [docs/TESTING_REPORT.md](docs/TESTING_REPORT.md).

---

## Repository Layout

```
squad/
  orchestrator.py     LangGraph graph: ingest -> profile -> build -> verify -> publish | retry | refuse
  agents/             profiler (drift sentinel), builder, verifier
  drift/              profiling SQL, baseline, deterministic diff
  harness/            SQL gateway + guard, drift policy, budget, spend ledger, trace, publish gate, validation
  llm/                Bedrock + mock providers, LLM client (budget, ledger, trace, validation), agent roles
  prompts/            versioned prompts
  observability/      trace viewer, optional Langfuse export
config/               contract.yaml (revenue definition, thresholds), limits.yaml (budgets), models.yaml (prices)
baselines/            baseline profile of the month the squad was built against (2024-01)
evals/                drift scenarios, builder mutations, scenario runner, model comparison
traces/               committed run traces
outputs/              published results for 2024-01 and 2025-01
docs/                 PRD, design note, testing report, model comparison
```

---

## Bounds and Cost

- Repair loop: max 3 build attempts; stops early if the builder repeats itself.
- Per run: ≤ 20 steps, ≤ 15 model calls, ≤ 120k tokens, ≤ 10 min, ≤ $0.50.
- Project-wide: a persistent spend ledger blocks any model call whose worst-case cost could exceed the cap.
- Typical live run with the default model: 2–4 model calls, ~$0.002, 15–20 s.

## Optional: Langfuse

The local trace is the source of truth. To also send traces to Langfuse (self-hosted or cloud): `pip install langfuse` and set `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` (and `LANGFUSE_HOST` if self-hosted). Without them, nothing leaves the machine.
