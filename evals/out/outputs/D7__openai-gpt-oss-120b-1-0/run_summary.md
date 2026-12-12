# Run Summary: D7__openai-gpt-oss-120b-1-0

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D7__openai-gpt-oss-120b-1-0 |
| **Status** | **PASS** |
| **Run ID** | `D7__openai-gpt-oss-120b-1-0_20261212T124302_834a8d` |
| **Model** | `openai.gpt-oss-120b-1:0` |
| **Build attempts** | 3 |
| **Model calls / tokens / cost** | 7 / 11855 / $0.0046 |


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
| F1 | type_change | payment_type | ADAPT | ADAPT | ADAPT | 'payment_type' is VARCHAR, expected integer; casts losslessly to INTEGER |
| F2 | temporal | tpep_pickup_datetime | INFO | - | INFO | 18 rows (0.00%) outside the target month are excluded by the month rule |


## Verification (final attempt)

| check | passed | expected | actual | evidence |
|---|---|---|---|---|
| output_columns | ✅ | ['pickup_zone_id', 'borough', 'zone', 'payment_type', 'payment_type_label', 'trips', 'fare_revenue', 'tip_revenue', 'revenue', 'gross_billed', 'negative_amount_trips'] | ['pickup_zone_id', 'borough', 'zone', 'payment_type', 'payment_type_label', 'trips', 'fare_revenue', 'tip_revenue', 'revenue', 'gross_billed', 'negative_amount_trips'] | c32 |
| grain_unique | ✅ | 0 | 0 | c33,c34 |
| trip_count_conservation | ✅ | 2964606 | 2964606 | c33,c34 |
| fare_total | ✅ | 53881922.66 | 53881922.66 | c33,c34 |
| tip_total | ✅ | 9889567.76 | 9889567.76 | c33,c34 |
| revenue_total | ✅ | 63771490.42 | 63771490.42 | c33,c34 |
| revenue_row_identity | ✅ | 0.0 | 0.0 | c33,c34 |
| gross_billed_total | ✅ | 79455941.5 | 79455941.5 | c33,c34 |
| negative_trips_total | ✅ | 37447 | 37447 | c33,c34 |
| no_nulls | ✅ | 0 | 0 | c33,c34 |
| per_payment_type | ✅ | 0 | 0 | c35 |
| per_zone_trips | ✅ | 0 | 0 | c36 |
| zone_integrity | ✅ | 0 | 0 | c37 |
| payment_labels | ✅ | 0 | 0 | c38 |
| revenue_per_trip_sanity | ✅ | [5.0, 100.0] | 21.5109 | c33,c34 |
| llm_review | ✅ | ACCEPT | ACCEPT | c39,c40,c41,l7 |


## Repair Loop

| attempt | verdict | failed_checks |
|---|---|---|
| 1 | REJECT | llm_review |
| 2 | REJECT | llm_review |
| 3 | ACCEPT | - |


Full trace: `trace.jsonl` in the run directory. Explain the outcome with `python -m squad trace why D7__openai-gpt-oss-120b-1-0_20261212T124302_834a8d`.
