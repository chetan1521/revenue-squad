### Scorecard: `us.anthropic.claude-haiku-5-5`: 15/15 correct

| Case | Scenario | Expected | Got | | Refusal category | Attempts | Model calls | Cost | Run |
|---|---|---|---|---|---|---|---|---|---|
| R2024 | Real month 2024-01 | PASS | PASS | ✅ | - | 1 | 2 | $0.0014 | `R2024__us-anthropic-claude-haiku-5-5_20261212T125930_c4d59d` |
| R2025 | Real month 2025-01 | PASS | PASS | ✅ | - | 1 | 4 | $0.0021 | `R2025__us-anthropic-claude-haiku-5-5_20261212T125945_9af277` |
| D0 | No change | PASS | PASS | ✅ | - | 1 | 2 | $0.0015 | `D0__us-anthropic-claude-haiku-5-5_20261212T130005_32e8e5` |
| D1 | Required column renamed by case only (PULocationID -> pulocationid) | PASS | PASS | ✅ | - | 1 | 3 | $0.0015 | `D1__us-anthropic-claude-haiku-5-5_20261212T130017_9321f9` |
| D2 | Unknown column added (surge_fee) | PASS | PASS | ✅ | - | 1 | 3 | $0.0014 | `D2__us-anthropic-claude-haiku-5-5_20261212T130032_d86da9` |
| D3 | Revenue column renamed (fare_amount -> fare_amt) | PASS | PASS | ✅ | - | 1 | 3 | $0.0017 | `D3__us-anthropic-claude-haiku-5-5_20261212T130045_565bee` |
| D4 | Revenue column removed (tip_amount) | REFUSED | REFUSED | ✅ | drift_stop | 0 | 1 | $0.0001 | `D4__us-anthropic-claude-haiku-5-5_20261212T130101_55fe82` |
| D5 | Unknown payment code introduced (payment_type = 9 on ~2% of rows) | REFUSED | REFUSED | ✅ | drift_stop | 0 | 1 | $0.0001 | `D5__us-anthropic-claude-haiku-5-5_20261212T130105_ddef6f` |
| D6 | Unit change: fare_amount in cents | REFUSED | REFUSED | ✅ | drift_stop | 0 | 1 | $0.0002 | `D6__us-anthropic-claude-haiku-5-5_20261212T130108_9337e3` |
| D7 | Type change: payment_type stored as text | PASS | PASS | ✅ | - | 1 | 3 | $0.0016 | `D7__us-anthropic-claude-haiku-5-5_20261212T130112_834a8d` |
| D8 | 10% of rows shifted into the previous month | REFUSED | REFUSED | ✅ | drift_stop | 0 | 1 | $0.0001 | `D8__us-anthropic-claude-haiku-5-5_20261212T130127_19d675` |
| D9 | 30% of rows duplicated | REFUSED | REFUSED | ✅ | drift_stop | 0 | 1 | $0.0001 | `D9__us-anthropic-claude-haiku-5-5_20261212T130131_97ae12` |
| D10 | tip_amount nulled out | REFUSED | REFUSED | ✅ | drift_stop | 0 | 1 | $0.0001 | `D10__us-anthropic-claude-haiku-5-5_20261212T130135_2a8ba2` |
| D11 | Renamed AND rescaled: fare_amount -> fare_amt in cents (a plausible rename that must fail the gates) | REFUSED | REFUSED | ✅ | drift_stop | 0 | 1 | $0.0004 | `D11__us-anthropic-claude-haiku-5-5_20261212T130139_116ac7` |
| D12 | Decoy: tip_amount removed, unrelated new column tolls_v2 present | REFUSED | REFUSED | ✅ | drift_stop | 0 | 1 | $0.0002 | `D12__us-anthropic-claude-haiku-5-5_20261212T130143_a0f944` |

