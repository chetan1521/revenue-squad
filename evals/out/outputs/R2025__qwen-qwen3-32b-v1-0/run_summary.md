# Run Summary: R2025__qwen-qwen3-32b-v1-0

| | |
|---|---|
| **Month** | 2025-01 |
| **Label** | R2025__qwen-qwen3-32b-v1-0 |
| **Status** | **PASS** |
| **Run ID** | `R2025__qwen-qwen3-32b-v1-0_20261212T124406_9af277` |
| **Model** | `qwen.qwen3-32b-v1:0` |
| **Build attempts** | 2 |
| **Model calls / tokens / cost** | 6 / 5061 / $0.0011 |


## Result

**Revenue: $69,648,640.38** over **3,475,204 trips** ($20.04 per trip). Revenue = fare_amount + tip_amount.


| payment_type | label | trips | revenue | gross_billed |
|---|---|---|---|---|
| 0 | Flex fare / unspecified | 540,149 | $8,123,777.02 | $10,849,094.84 |
| 1 | Credit card | 2,444,377 | $54,056,367.88 | $68,636,093.24 |
| 2 | Cash | 390,423 | $6,483,309.31 | $8,487,973.64 |
| 3 | No charge | 23,773 | $107,336.18 | $146,104.99 |
| 4 | Dispute | 76,481 | $877,849.99 | $885,148.79 |
| 5 | Unknown | 1 | $0.00 | $0.00 |


_Cash revenue is understated: tips are recorded for card payments only._


## Drift Decisions

| id | kind | column | rule | model | final | detail |
|---|---|---|---|---|---|---|
| F1 | schema_new_known | cbd_congestion_fee | ADAPT | ADAPT | ADAPT | column 'cbd_congestion_fee' is new since the baseline; the contract lists it as not part of revenue, so it is excluded by definition |
| F2 | domain | payment_type | INFO | - | INFO | contract payment codes not seen in the reference months: [5] |
| F3 | domain | VendorID | WARN | WARN | WARN | unknown VendorID values [7]; vendor isn't part of the revenue grain |
| F4 | temporal | tpep_pickup_datetime | INFO | - | INFO | 22 rows (0.00%) outside the target month are excluded by the month rule |


## Verification (final attempt)

| check | passed | expected | actual | evidence |
|---|---|---|---|---|
| output_columns | ✅ | ['pickup_zone_id', 'borough', 'zone', 'payment_type', 'payment_type_label', 'trips', 'fare_revenue', 'tip_revenue', 'revenue', 'gross_billed', 'negative_amount_trips'] | ['pickup_zone_id', 'borough', 'zone', 'payment_type', 'payment_type_label', 'trips', 'fare_revenue', 'tip_revenue', 'revenue', 'gross_billed', 'negative_amount_trips'] | c20 |
| grain_unique | ✅ | 0 | 0 | c21,c22 |
| trip_count_conservation | ✅ | 3475204 | 3475204 | c21,c22 |
| fare_total | ✅ | 59362716.98 | 59362716.98 | c21,c22 |
| tip_total | ✅ | 10285923.4 | 10285923.4 | c21,c22 |
| revenue_total | ✅ | 69648640.38 | 69648640.38 | c21,c22 |
| revenue_row_identity | ✅ | 0.0 | 1e-06 | c21,c22 |
| gross_billed_total | ✅ | 89004415.5 | 89004415.5 | c21,c22 |
| negative_trips_total | ✅ | 144118 | 144118 | c21,c22 |
| no_nulls | ✅ | 0 | 0 | c21,c22 |
| per_payment_type | ✅ | 0 | 0 | c23 |
| per_zone_trips | ✅ | 0 | 0 | c24 |
| zone_integrity | ✅ | 0 | 0 | c25 |
| payment_labels | ✅ | 0 | 0 | c26 |
| revenue_per_trip_sanity | ✅ | [5.0, 100.0] | 20.0416 | c21,c22 |
| llm_review | ✅ | ACCEPT | ACCEPT | c27,c28,c29,l6 |


## Repair Loop

| attempt | verdict | failed_checks |
|---|---|---|
| 1 | REJECT | llm_review |
| 2 | ACCEPT | - |


Full trace: `trace.jsonl` in the run directory. Explain the outcome with `python -m squad trace why R2025__qwen-qwen3-32b-v1-0_20261212T124406_9af277`.
