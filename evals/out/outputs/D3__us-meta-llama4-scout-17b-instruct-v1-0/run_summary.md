# Run Summary: D3__us-meta-llama4-scout-17b-instruct-v1-0

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D3__us-meta-llama4-scout-17b-instruct-v1-0 |
| **Status** | **PASS** |
| **Run ID** | `D3__us-meta-llama4-scout-17b-instruct-v1-0_20261212T124540_565bee` |
| **Model** | `us.meta.llama4-scout-17b-instruct-v1:0` |
| **Build attempts** | 1 |
| **Model calls / tokens / cost** | 3 / 2454 / $0.0007 |


## Result

**Revenue: $63,771,490.42** over **2,964,606 trips** ($21.51 per trip). Revenue = fare_amount + tip_amount.


| payment_type | label | trips | revenue | gross_billed |
|---|---|---|---|---|
| 0 | Flex fare / unspecified | 140,162 | $3,022,194.16 | $3,617,824.63 |
| 1 | Credit card | 2,319,036 | $52,705,039.16 | $65,533,391.56 |
| 2 | Cash | 439,185 | $7,847,434.28 | $10,050,434.19 |
| 3 | No charge | 19,595 | $132,615.42 | $171,581.04 |
| 4 | Dispute | 46,628 | $64,207.40 | $82,710.08 |


_Cash revenue is understated: tips are recorded for card payments only._


## Drift Decisions

| id | kind | column | rule | model | final | detail |
|---|---|---|---|---|---|---|
| F1 | schema_missing | fare_amount | NEEDS_REVIEW | ADAPT | ADAPT | 'fare_amt' accepted as 'fare_amount': all gates passed |
| F2 | schema_new | fare_amt | WARN | INFO | ADAPT | used as 'fare_amount' (approved rename) |
| F3 | temporal | tpep_pickup_datetime | INFO | - | INFO | 18 rows (0.00%) outside the target month are excluded by the month rule |


## Verification (final attempt)

| check | passed | expected | actual | evidence |
|---|---|---|---|---|
| output_columns | ✅ | ['pickup_zone_id', 'borough', 'zone', 'payment_type', 'payment_type_label', 'trips', 'fare_revenue', 'tip_revenue', 'revenue', 'gross_billed', 'negative_amount_trips'] | ['pickup_zone_id', 'borough', 'zone', 'payment_type', 'payment_type_label', 'trips', 'fare_revenue', 'tip_revenue', 'revenue', 'gross_billed', 'negative_amount_trips'] | c9 |
| grain_unique | ✅ | 0 | 0 | c10,c11 |
| trip_count_conservation | ✅ | 2964606 | 2964606 | c10,c11 |
| fare_total | ✅ | 53881922.66 | 53881922.66 | c10,c11 |
| tip_total | ✅ | 9889567.76 | 9889567.76 | c10,c11 |
| revenue_total | ✅ | 63771490.42 | 63771490.42 | c10,c11 |
| revenue_row_identity | ✅ | 0.0 | 0.0 | c10,c11 |
| gross_billed_total | ✅ | 79455941.5 | 79455941.5 | c10,c11 |
| negative_trips_total | ✅ | 37447 | 37447 | c10,c11 |
| no_nulls | ✅ | 0 | 0 | c10,c11 |
| per_payment_type | ✅ | 0 | 0 | c12 |
| per_zone_trips | ✅ | 0 | 0 | c13 |
| zone_integrity | ✅ | 0 | 0 | c14 |
| payment_labels | ✅ | 0 | 0 | c15 |
| revenue_per_trip_sanity | ✅ | [5.0, 100.0] | 21.5109 | c10,c11 |
| llm_review | ✅ | ACCEPT | ACCEPT | c16,c17,c18,l3 |


## Repair Loop

| attempt | verdict | failed_checks |
|---|---|---|
| 1 | ACCEPT | - |


Full trace: `trace.jsonl` in the run directory. Explain the outcome with `python -m squad trace why D3__us-meta-llama4-scout-17b-instruct-v1-0_20261212T124540_565bee`.
