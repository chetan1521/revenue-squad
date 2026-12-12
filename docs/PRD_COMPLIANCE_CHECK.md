# PRD Compliance Check Against the Assignment Brief

Each line of the assignment brief, mapped to where the PRD covers it.

**Result:** every requirement is covered. The check found three gaps, all fixed in the PRD (see the end of this document).

| Legend | |
|---|---|
| ✅ | Covered |
| ⚠️ | Covered, with an interpretation stated as an assumption |

---

## The Problem

| Brief | PRD | Status |
|---|---|---|
| Monthly revenue summary the finance team will trust | §1, §2, G1 | ✅ |
| Survives the source changing shape | G2, §7.3 | ✅ |
| Refuses rather than shipping a wrong number | G5, FR-19, FR-20 | ✅ |
| Will be run against an unseen month with a deliberate change | §2, §7.3 drift policy, §12.1 drift scenarios | ✅ |

## Build

| Brief | PRD | Status |
|---|---|---|
| Three or more agents with distinct responsibilities, plus an orchestrator | §7.2: Profiler/Drift Sentinel, Builder, Verifier + Orchestrator | ✅ |
| Independent verifier sees output and contract, never the builder's reasoning | FR-13, FR-14, FR-16, FR-26 (context manifests) | ⚠️ A7: verifier also reads the raw source to compute its own control totals |
| Drift detection: notices change, decides to adapt or stop | FR-9 to FR-12, drift policy table | ✅ (adds WARN: proceed, flagged) |
| Repair loop: verifier rejects, builder fixes, bounded retries, then escalates | FR-16 to FR-19 | ✅ |
| Real tools: agents run SQL and profile data, none answer from memory | FR-5 to FR-7, FR-24, FR-27, HG-1 | ✅ |
| Durable state: kill mid-run, resume without redoing finished work | FR-21 to FR-23 | ✅ |
| Refusal path | FR-3, FR-19, FR-20 | ✅ |
| Trace: who did what, what was checked, why accepted | FR-24 to FR-28 | ✅ |

## Data

| Brief | PRD | Status |
|---|---|---|
| NYC yellow taxi trip records, one Parquet file per month | §5.1 | ✅ |
| Build against one 2024 month and one 2025 month | §5.1: 2024-01 and 2025-01 | ✅ |
| The schema isn't the same in both | §5.2: `cbd_congestion_fee` added in 2025 (verified) | ✅ |
| Revenue by pickup zone and payment type | §11 output columns | ✅ |
| Define revenue yourself and defend it | §6, backed by the data findings in §5.3 | ✅ |

## Constraints

| Brief | PRD | Status |
|---|---|---|
| Eight hours maximum; a finished small squad beats an unfinished ambitious one | §16 milestones; A8 | ⚠️ A8: core squad (M1–M7) is the timeboxed scope; the model comparison is an extra |
| Bound cost and step count; must not loop forever | FR-17, FR-18, NFR-3 to NFR-5 | ✅ |
| One command runs it end to end against a named month | FR-1, FR-2 (downloads the month if absent) | ✅ |
| Any framework or none; hand-rolled is fine if defended | §7.8: LangGraph, with the harness kept framework-independent | ✅ |

## Submit

| Brief | PRD | Status |
|---|---|---|
| GitHub repo with a README that runs in ten minutes | §13, NFR-2, NFR-7 (mock mode runs without credentials) | ✅ |
| Note of two pages max: agent boundaries, verifier independence, drift handling | §13: `docs/DESIGN_NOTE.md` | ✅ |
| Committed traces: clean pass, drift caught and handled, refusal | §13: `traces/` | ✅ |
| Output for both months and the verifier's evidence | §11, §13 | ✅ |

## Scoring

| Criterion | Where the PRD addresses it |
|---|---|
| 30% Agent design | §7.2 agent boundaries; §7.8 orchestration choice |
| 25% Drift | §7.3 policy; §12.1 drift scenarios D0–D10 |
| 25% Verification | §7.4 checks; FR-13 independence; §12.1 builder mutations |
| 20% Judgement | §6 revenue definition; drift policy STOP rules; §14 assumptions; §15 limitations |

## Ground Rules

| Brief | PRD | Status |
|---|---|---|
| Where the brief is silent, state the assumption in one line | §14, A1 to A8 | ✅ |
| Don't use data from a current or former employer | Only public NYC TLC data | ✅ |

---

## Gaps Found and Fixed

| Gap | Fix |
|---|---|
| No framework decision recorded | Added §7.8 Technology Decisions (LangGraph orchestrator, chosen by the user) |
| The verifier's access to raw data wasn't stated against the brief's wording | Added assumption A7 |
| PRD scope is larger than the 8-hour timebox | Added assumption A8; milestones M1–M7 are the core |

## Items Outside the PRD

- **Publishing to GitHub** needs your account and your go-ahead; the repo will be prepared locally.
