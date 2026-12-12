# Model Comparison

Shortlisted models run on the same 8 cases end to end (real 2024-01 and 2025-01, plus drift scenarios D1, D3, D5, D7, D11, D12 generated from 2024-01). Each case is a full squad run: profiler, builder, verifier and reviewer, through the same harness and guardrails.

**Comparison spend:** $0.2007. **Total project spend:** $0.3421 of the $20 cap.

> 18 case runs were redone after harness fixes (I-10 drift evidence for case-only renames; I-11 reviewer-only rejection escalates). The tables use the rerun; the 18 superseded runs cost $0.0628, counted in total spend but not in the comparison figure. Old vs new outcomes: `evals/results/patches.json`.

## Ranking

Ranked by accuracy, then false passes (a wrong number published, the worst outcome), then cost per correct case.

| Rank | Model | $/1M in / out | Correct | False refusals | False passes | 1st-try passes | Cost (8 cases) | Cost / correct case | Tokens in / out | Calls | Re-asks | Median run (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | **Amazon Nova Lite** `amazon.nova-lite-v1:0` | 0.06 / 0.24 | 8/8 | 0 | 0 | 2/5 | $0.0021 | $0.00026 | 14,799 / 4,931 | 21 | 0 | 5.5 |
| 2 | **GPT-6 Luna** `us.openai.gpt-6-luna` | 0.11 / 0.55 | 8/8 | 0 | 0 | 4/5 | $0.0071 | $0.00089 | 13,535 / 10,200 | 22 | 0 | 13.7 |
| 3 | **Claude Haiku 5.5** `us.anthropic.claude-haiku-5-5` | 0.11 / 0.55 | 8/8 | 0 | 0 | 5/5 | $0.0087 | $0.00109 | 15,185 / 12,812 | 18 | 0 | 13.4 |
| 4 | **Claude Sonnet 5.5** `us.anthropic.claude-sonnet-5-5` | 2.2 / 11.0 | 8/8 | 0 | 0 | 5/5 | $0.1449 | $0.01811 | 15,185 / 10,137 | 18 | 0 | 16.0 |
| 5 | **Llama 4 Scout 17B** `us.meta.llama4-scout-17b-instruct-v1:0` | 0.17 / 0.66 | 7/8 | 1 | 0 | 4/5 | $0.0031 | $0.00044 | 9,469 / 2,220 | 17 | 1 | 6.8 |
| 6 | **Qwen3 32B** `qwen.qwen3-32b-v1:0` | 0.15 / 0.6 | 7/8 | 1 | 0 | 0/5 | $0.0050 | $0.00072 | 16,686 / 4,238 | 24 | 0 | 8.3 |
| 7 | **GPT-OSS 120B** `openai.gpt-oss-120b-1:0` | 0.15 / 0.6 | 7/8 | 1 | 0 | 2/5 | $0.0132 | $0.00189 | 16,862 / 17,792 | 24 | 0 | 15.0 |
| 8 | **GLM 4.7 Flash** `zai.glm-4.7-flash` | 0.07 / 0.4 | 5/8 | 3 | 0 | 0/5 | $0.0044 | $0.00087 | 19,878 / 7,405 | 28 | 2 | 12.7 |
| 9 | **Amazon Nova Micro** `amazon.nova-micro-v1:0` | 0.035 / 0.14 | 3/8 | 5 | 0 | 0/5 | $0.0014 | $0.00048 | 18,639 / 5,640 | 25 | 0 | 6.9 |
| 10 | **Mistral Large 3** `mistral.mistral-large-3-675b-instruct` | 0.5 / 1.5 | 3/8 | 5 | 0 | 0/5 | $0.0108 | $0.00361 | 11,474 / 3,390 | 18 | 0 | 6.3 |

## Recommendation

**Cheapest model with every case correct: Amazon Nova Lite (`amazon.nova-lite-v1:0`)**, $0.0021 for all 8 cases ($0.00026 per run).

Best overall by the ranking above: Amazon Nova Lite (`amazon.nova-lite-v1:0`).

Most reliable among those with every case correct: Claude Haiku 5.5 (`us.anthropic.claude-haiku-5-5`), 5/5 passing cases correct on the first build attempt, $0.00109 per run.

**Reading this:** every model had zero false passes: no wrong number was ever published, whichever model ran. Model quality shows up only as *cost and refusals*, because the deterministic verifier and publish gates decide what ships. A cheap model that needs the repair loop still gets the right answer; it just takes more attempts and is more likely to escalate.

## Failures by Model

- **Amazon Nova Lite**: none
- **GPT-6 Luna**: none
- **Claude Haiku 5.5**: none
- **Claude Sonnet 5.5**: none
- **Llama 4 Scout 17B**: R2025:invalid_model_output
- **Qwen3 32B**: D3:repair_exhausted
- **GPT-OSS 120B**: R2025:review_rejected
- **GLM 4.7 Flash**: D1:repair_exhausted, D7:repair_exhausted, R2025:repair_exhausted
- **Amazon Nova Micro**: D1:review_rejected, D3:review_rejected, D7:review_rejected, R2024:review_rejected, R2025:repair_exhausted
- **Mistral Large 3**: D1:review_rejected, D3:review_rejected, D7:review_rejected, R2024:review_rejected, R2025:review_rejected

## Per-Case Detail

### Amazon Nova Lite (`amazon.nova-lite-v1:0`)

| Case | Expected | Got | Category | Attempts | Calls | Tokens in/out | Cost | Run (s) | Run ID |
|---|---|---|---|---|---|---|---|---|---|
| R2024 | PASS | PASS ✅ | - | 1 | 2 | 1,635/485 | $0.00021 | 5.51 | `R2024__amazon-nova-lite-v1-0_20261212T123531_c4d59d` |
| R2025 | PASS | PASS ✅ | - | 2 | 5 | 3,439/1,140 | $0.00048 | 8.31 | `R2025__amazon-nova-lite-v1-0_20261212T123537_9af277` |
| D1 | PASS | PASS ✅ | - | 2 | 4 | 3,237/1,265 | $0.00050 | 8.86 | `D1__amazon-nova-lite-v1-0_20261212T125326_9321f9` |
| D3 | PASS | PASS ✅ | - | 1 | 3 | 2,123/630 | $0.00028 | 5.43 | `D3__amazon-nova-lite-v1-0_20261212T123551_565bee` |
| D5 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 324/67 | $0.00004 | 2.36 | `D5__amazon-nova-lite-v1-0_20261212T123556_ddef6f` |
| D7 | PASS | PASS ✅ | - | 2 | 4 | 3,053/1,057 | $0.00044 | 7.26 | `D7__amazon-nova-lite-v1-0_20261212T123559_834a8d` |
| D11 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 494/157 | $0.00007 | 2.21 | `D11__amazon-nova-lite-v1-0_20261212T123606_116ac7` |
| D12 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 494/130 | $0.00006 | 2.24 | `D12__amazon-nova-lite-v1-0_20261212T123609_a0f944` |

### GPT-6 Luna (`us.openai.gpt-6-luna`)

| Case | Expected | Got | Category | Attempts | Calls | Tokens in/out | Cost | Run (s) | Run ID |
|---|---|---|---|---|---|---|---|---|---|
| R2024 | PASS | PASS ✅ | - | 3 | 6 | 4,890/4,645 | $0.00309 | 44.79 | `R2024__us-openai-gpt-6-luna_20261212T123925_c4d59d` |
| R2025 | PASS | PASS ✅ | - | 1 | 4 | 2,072/1,433 | $0.00102 | 17.68 | `R2025__us-openai-gpt-6-luna_20261212T124010_9af277` |
| D1 | PASS | PASS ✅ | - | 1 | 3 | 1,791/1,008 | $0.00075 | 12.61 | `D1__us-openai-gpt-6-luna_20261212T125400_9321f9` |
| D3 | PASS | PASS ✅ | - | 1 | 3 | 1,856/1,227 | $0.00088 | 14.72 | `D3__us-openai-gpt-6-luna_20261212T124046_565bee` |
| D5 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 311/67 | $0.00007 | 3.41 | `D5__us-openai-gpt-6-luna_20261212T124100_ddef6f` |
| D7 | PASS | PASS ✅ | - | 1 | 3 | 1,708/1,502 | $0.00101 | 17.5 | `D7__us-openai-gpt-6-luna_20261212T124104_834a8d` |
| D11 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 451/175 | $0.00015 | 3.73 | `D11__us-openai-gpt-6-luna_20261212T124122_116ac7` |
| D12 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 456/143 | $0.00013 | 3.5 | `D12__us-openai-gpt-6-luna_20261212T124126_a0f944` |

### Claude Haiku 5.5 (`us.anthropic.claude-haiku-5-5`)

| Case | Expected | Got | Category | Attempts | Calls | Tokens in/out | Cost | Run (s) | Run ID |
|---|---|---|---|---|---|---|---|---|---|
| R2024 | PASS | PASS ✅ | - | 1 | 2 | 2,129/2,013 | $0.00134 | 12.11 | `R2024__us-anthropic-claude-haiku-5-5_20261212T123807_c4d59d` |
| R2025 | PASS | PASS ✅ | - | 1 | 4 | 3,138/2,470 | $0.00170 | 16.94 | `R2025__us-anthropic-claude-haiku-5-5_20261212T123819_9af277` |
| D1 | PASS | PASS ✅ | - | 1 | 3 | 2,688/2,343 | $0.00158 | 14.67 | `D1__us-anthropic-claude-haiku-5-5_20261212T125346_9321f9` |
| D3 | PASS | PASS ✅ | - | 1 | 3 | 2,806/2,434 | $0.00165 | 14.97 | `D3__us-anthropic-claude-haiku-5-5_20261212T123842_565bee` |
| D5 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 469/103 | $0.00011 | 3.25 | `D5__us-anthropic-claude-haiku-5-5_20261212T123857_ddef6f` |
| D7 | PASS | PASS ✅ | - | 1 | 3 | 2,596/2,604 | $0.00172 | 15.87 | `D7__us-anthropic-claude-haiku-5-5_20261212T123900_834a8d` |
| D11 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 679/503 | $0.00035 | 4.55 | `D11__us-anthropic-claude-haiku-5-5_20261212T123916_116ac7` |
| D12 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 680/342 | $0.00026 | 3.92 | `D12__us-anthropic-claude-haiku-5-5_20261212T123921_a0f944` |

### Claude Sonnet 5.5 (`us.anthropic.claude-sonnet-5-5`)

| Case | Expected | Got | Category | Attempts | Calls | Tokens in/out | Cost | Run (s) | Run ID |
|---|---|---|---|---|---|---|---|---|---|
| R2024 | PASS | PASS ✅ | - | 1 | 2 | 2,129/1,838 | $0.02490 | 16.65 | `R2024__us-anthropic-claude-sonnet-5-5_20261212T124804_c4d59d` |
| R2025 | PASS | PASS ✅ | - | 1 | 4 | 3,138/1,698 | $0.02558 | 17.69 | `R2025__us-anthropic-claude-sonnet-5-5_20261212T124821_9af277` |
| D1 | PASS | PASS ✅ | - | 1 | 3 | 2,688/1,683 | $0.02443 | 15.41 | `D1__us-anthropic-claude-sonnet-5-5_20261212T125449_9321f9` |
| D3 | PASS | PASS ✅ | - | 1 | 3 | 2,806/2,233 | $0.03074 | 19.64 | `D3__us-anthropic-claude-sonnet-5-5_20261212T124856_565bee` |
| D5 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 469/93 | $0.00205 | 3.54 | `D5__us-anthropic-claude-sonnet-5-5_20261212T124916_ddef6f` |
| D7 | PASS | PASS ✅ | - | 1 | 3 | 2,596/1,973 | $0.02741 | 18.11 | `D7__us-anthropic-claude-sonnet-5-5_20261212T124920_834a8d` |
| D11 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 679/420 | $0.00611 | 5.27 | `D11__us-anthropic-claude-sonnet-5-5_20261212T124938_116ac7` |
| D12 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 680/199 | $0.00368 | 4.15 | `D12__us-anthropic-claude-sonnet-5-5_20261212T124943_a0f944` |

### Llama 4 Scout 17B (`us.meta.llama4-scout-17b-instruct-v1:0`)

| Case | Expected | Got | Category | Attempts | Calls | Tokens in/out | Cost | Run (s) | Run ID |
|---|---|---|---|---|---|---|---|---|---|
| R2024 | PASS | PASS ✅ | - | 1 | 2 | 1,475/401 | $0.00052 | 8.86 | `R2024__us-meta-llama4-scout-17b-instruct-v1-0_20261212T124515_c4d59d` |
| R2025 | PASS | REFUSED ❌ | invalid_model_output | 0 | 3 | 1,038/133 | $0.00026 | 7.82 | `R2025__us-meta-llama4-scout-17b-instruct-v1-0_20261212T124524_9af277` |
| D1 | PASS | PASS ✅ | - | 1 | 3 | 1,887/472 | $0.00063 | 5.86 | `D1__us-meta-llama4-scout-17b-instruct-v1-0_20261212T125436_9321f9` |
| D3 | PASS | PASS ✅ | - | 1 | 3 | 1,955/499 | $0.00066 | 9.48 | `D3__us-meta-llama4-scout-17b-instruct-v1-0_20261212T124540_565bee` |
| D5 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 340/41 | $0.00009 | 4.1 | `D5__us-meta-llama4-scout-17b-instruct-v1-0_20261212T124550_ddef6f` |
| D7 | PASS | PASS ✅ | - | 1 | 3 | 1,805/461 | $0.00061 | 8.89 | `D7__us-meta-llama4-scout-17b-instruct-v1-0_20261212T124554_834a8d` |
| D11 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 482/113 | $0.00016 | 4.32 | `D11__us-meta-llama4-scout-17b-instruct-v1-0_20261212T124603_116ac7` |
| D12 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 487/100 | $0.00015 | 3.38 | `D12__us-meta-llama4-scout-17b-instruct-v1-0_20261212T124607_a0f944` |

### Qwen3 32B (`qwen.qwen3-32b-v1:0`)

| Case | Expected | Got | Category | Attempts | Calls | Tokens in/out | Cost | Run (s) | Run ID |
|---|---|---|---|---|---|---|---|---|---|
| R2024 | PASS | PASS ✅ | - | 2 | 3 | 2,502/621 | $0.00075 | 9.21 | `R2024__qwen-qwen3-32b-v1-0_20261212T124357_c4d59d` |
| R2025 | PASS | PASS ✅ | - | 2 | 6 | 4,267/794 | $0.00112 | 15.47 | `R2025__qwen-qwen3-32b-v1-0_20261212T124406_9af277` |
| D1 | PASS | PASS ✅ | - | 2 | 4 | 2,954/790 | $0.00092 | 7.37 | `D1__qwen-qwen3-32b-v1-0_20261212T125428_9321f9` |
| D3 | PASS | REFUSED ❌ | repair_exhausted | 3 | 4 | 2,841/1,034 | $0.00105 | 11.29 | `D3__qwen-qwen3-32b-v1-0_20261212T124434_565bee` |
| D5 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 330/56 | $0.00008 | 5.29 | `D5__qwen-qwen3-32b-v1-0_20261212T124445_ddef6f` |
| D7 | PASS | PASS ✅ | - | 2 | 4 | 2,820/718 | $0.00085 | 13.12 | `D7__qwen-qwen3-32b-v1-0_20261212T124451_834a8d` |
| D11 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 488/113 | $0.00014 | 3.94 | `D11__qwen-qwen3-32b-v1-0_20261212T124504_116ac7` |
| D12 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 484/112 | $0.00014 | 6.65 | `D12__qwen-qwen3-32b-v1-0_20261212T124508_a0f944` |

### GPT-OSS 120B (`openai.gpt-oss-120b-1:0`)

| Case | Expected | Got | Category | Attempts | Calls | Tokens in/out | Cost | Run (s) | Run ID |
|---|---|---|---|---|---|---|---|---|---|
| R2024 | PASS | PASS ✅ | - | 2 | 4 | 3,411/4,248 | $0.00306 | 22.6 | `R2024__openai-gpt-oss-120b-1-0_20261212T124129_c4d59d` |
| R2025 | PASS | REFUSED ❌ | review_rejected | 1 | 4 | 2,330/2,313 | $0.00174 | 18.5 | `R2025__openai-gpt-oss-120b-1-0_20261212T125622_9af277` |
| D1 | PASS | PASS ✅ | - | 1 | 3 | 1,985/2,181 | $0.00161 | 15.13 | `D1__openai-gpt-oss-120b-1-0_20261212T125413_9321f9` |
| D3 | PASS | PASS ✅ | - | 1 | 3 | 2,050/2,140 | $0.00159 | 14.89 | `D3__openai-gpt-oss-120b-1-0_20261212T124242_565bee` |
| D5 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 375/133 | $0.00014 | 4.08 | `D5__openai-gpt-oss-120b-1-0_20261212T124258_ddef6f` |
| D7 | PASS | PASS ✅ | - | 3 | 7 | 5,676/6,179 | $0.00456 | 45.03 | `D7__openai-gpt-oss-120b-1-0_20261212T124302_834a8d` |
| D11 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 515/341 | $0.00028 | 5.82 | `D11__openai-gpt-oss-120b-1-0_20261212T124347_116ac7` |
| D12 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 520/257 | $0.00023 | 3.8 | `D12__openai-gpt-oss-120b-1-0_20261212T124353_a0f944` |

### GLM 4.7 Flash (`zai.glm-4.7-flash`)

| Case | Expected | Got | Category | Attempts | Calls | Tokens in/out | Cost | Run (s) | Run ID |
|---|---|---|---|---|---|---|---|---|---|
| R2024 | PASS | PASS ✅ | - | 2 | 4 | 3,367/958 | $0.00062 | 15.19 | `R2024__zai-glm-4-7-flash_20261212T123611_c4d59d` |
| R2025 | PASS | REFUSED ❌ | repair_exhausted | 3 | 5 | 3,088/1,526 | $0.00083 | 20.79 | `R2025__zai-glm-4-7-flash_20261212T123626_9af277` |
| D1 | PASS | REFUSED ❌ | repair_exhausted | 3 | 4 | 2,857/1,431 | $0.00077 | 10.16 | `D1__zai-glm-4-7-flash_20261212T125335_9321f9` |
| D3 | PASS | PASS ✅ | - | 3 | 8 | 6,580/1,729 | $0.00115 | 40.08 | `D3__zai-glm-4-7-flash_20261212T123658_565bee` |
| D5 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 314/66 | $0.00005 | 3.1 | `D5__zai-glm-4-7-flash_20261212T123738_ddef6f` |
| D7 | PASS | REFUSED ❌ | repair_exhausted | 3 | 4 | 2,757/1,417 | $0.00076 | 18.97 | `D7__zai-glm-4-7-flash_20261212T123741_834a8d` |
| D11 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 455/141 | $0.00009 | 3.68 | `D11__zai-glm-4-7-flash_20261212T123800_116ac7` |
| D12 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 460/137 | $0.00009 | 3.03 | `D12__zai-glm-4-7-flash_20261212T123804_a0f944` |

### Amazon Nova Micro (`amazon.nova-micro-v1:0`)

| Case | Expected | Got | Category | Attempts | Calls | Tokens in/out | Cost | Run (s) | Run ID |
|---|---|---|---|---|---|---|---|---|---|
| R2024 | PASS | REFUSED ❌ | review_rejected | 2 | 3 | 2,681/772 | $0.00020 | 7.0 | `R2024__amazon-nova-micro-v1-0_20261212T125508_c4d59d` |
| R2025 | PASS | REFUSED ❌ | repair_exhausted | 3 | 5 | 3,225/1,199 | $0.00028 | 6.89 | `R2025__amazon-nova-micro-v1-0_20261212T123453_9af277` |
| D1 | PASS | REFUSED ❌ | review_rejected | 2 | 4 | 3,092/856 | $0.00023 | 7.24 | `D1__amazon-nova-micro-v1-0_20261212T125319_9321f9` |
| D3 | PASS | REFUSED ❌ | review_rejected | 3 | 5 | 4,207/1,274 | $0.00033 | 7.65 | `D3__amazon-nova-micro-v1-0_20261212T125516_565bee` |
| D5 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 324/59 | $0.00002 | 2.61 | `D5__amazon-nova-micro-v1-0_20261212T123516_ddef6f` |
| D7 | PASS | REFUSED ❌ | review_rejected | 3 | 5 | 4,122/1,205 | $0.00031 | 7.39 | `D7__amazon-nova-micro-v1-0_20261212T125523_834a8d` |
| D11 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 494/135 | $0.00004 | 2.04 | `D11__amazon-nova-micro-v1-0_20261212T123527_116ac7` |
| D12 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 494/140 | $0.00004 | 1.93 | `D12__amazon-nova-micro-v1-0_20261212T123529_a0f944` |

### Mistral Large 3 (`mistral.mistral-large-3-675b-instruct`)

| Case | Expected | Got | Category | Attempts | Calls | Tokens in/out | Cost | Run (s) | Run ID |
|---|---|---|---|---|---|---|---|---|---|
| R2024 | PASS | REFUSED ❌ | review_rejected | 1 | 2 | 1,620/535 | $0.00161 | 12.85 | `R2024__mistral-mistral-large-3-675b-instruct_20261212T125540_c4d59d` |
| R2025 | PASS | REFUSED ❌ | review_rejected | 1 | 4 | 2,333/669 | $0.00217 | 10.04 | `R2025__mistral-mistral-large-3-675b-instruct_20261212T125553_9af277` |
| D1 | PASS | REFUSED ❌ | review_rejected | 1 | 3 | 2,044/599 | $0.00192 | 6.65 | `D1__mistral-mistral-large-3-675b-instruct_20261212T125442_9321f9` |
| D3 | PASS | REFUSED ❌ | review_rejected | 1 | 3 | 2,113/669 | $0.00206 | 6.05 | `D3__mistral-mistral-large-3-675b-instruct_20261212T125603_565bee` |
| D5 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 333/66 | $0.00027 | 2.5 | `D5__mistral-mistral-large-3-675b-instruct_20261212T124741_ddef6f` |
| D7 | PASS | REFUSED ❌ | review_rejected | 1 | 3 | 2,037/610 | $0.00193 | 8.88 | `D7__mistral-mistral-large-3-675b-instruct_20261212T125609_834a8d` |
| D11 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 499/117 | $0.00042 | 2.33 | `D11__mistral-mistral-large-3-675b-instruct_20261212T124759_116ac7` |
| D12 | REFUSED | REFUSED ✅ | drift_stop | 0 | 1 | 495/125 | $0.00044 | 2.42 | `D12__mistral-mistral-large-3-675b-instruct_20261212T124801_a0f944` |

## Method Notes

- Prices: AWS public Bedrock price list, us-east-1 on-demand (see `config/models.yaml`).
- Cost is computed from the token counts Bedrock returns, per call; the same figures are in each run's trace.
- A *false refusal* is a correct month refused (safe but costly). A *false pass* is a broken input published (unsafe).
- Deterministic gates decide drift; model quality shows up in SQL correctness (attempts), JSON validity (re-asks), and reviewer behaviour (false rejections).
- One run per case per model: small sample; differences of one case are not statistically meaningful.
