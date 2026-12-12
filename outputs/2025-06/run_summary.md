# Run Summary: 2025-06

| | |
|---|---|
| **Month** | 2025-06 |
| **Label** | 2025-06 |
| **Status** | **PASS** |
| **Run ID** | `2025-06_20261212T164509_1bea7f` |
| **Model** | `us.anthropic.claude-haiku-5-5` |
| **Build attempts** | 1 |
| **Model calls / tokens / cost** | 4 / 5892 / $0.0019 |


## Result

**Revenue: $93,940,335.22** over **4,322,940 trips** ($21.73 per trip). Revenue = fare_amount + tip_amount.


| payment_type | label | trips | revenue | gross_billed |
|---|---|---|---|---|
| 0 | Flex fare / unspecified | 1,212,946 | $22,722,547.37 | $29,000,551.10 |
| 1 | Credit card | 2,595,357 | $63,832,461.87 | $79,905,506.85 |
| 2 | Cash | 386,550 | $7,106,160.55 | $9,122,048.12 |
| 3 | No charge | 27,923 | $150,185.51 | $199,833.54 |
| 4 | Dispute | 100,162 | $128,928.12 | $165,330.84 |
| 5 | Unknown | 2 | $51.80 | $71.99 |


_Cash revenue is understated: tips are recorded for card payments only._


## Drift Decisions

| id | kind | column | rule | model | final | detail |
|---|---|---|---|---|---|---|
| F1 | schema_new_known | cbd_congestion_fee | ADAPT | WARN | WARN | tightened by model proposal: [l1] The new column cbd_congestion_fee is documented as excluded from revenue, but it is a schema change, so I am flagging it in th |
| F2 | domain | payment_type | INFO | - | INFO | contract payment codes not seen in the reference months: [5] |
| F3 | domain | VendorID | WARN | WARN | WARN | unknown VendorID values [7]; vendor isn't part of the revenue grain |
| F4 | temporal | tpep_pickup_datetime | INFO | - | INFO | 20 rows (0.00%) outside the target month are excluded by the month rule |


## Verification (final attempt)

| check | passed | expected | actual | evidence |
|---|---|---|---|---|
| output_columns | ✅ | ['pickup_zone_id', 'borough', 'zone', 'payment_type', 'payment_type_label', 'trips', 'fare_revenue', 'tip_revenue', 'revenue', 'gross_billed', 'negative_amount_trips'] | ['pickup_zone_id', 'borough', 'zone', 'payment_type', 'payment_type_label', 'trips', 'fare_revenue', 'tip_revenue', 'revenue', 'gross_billed', 'negative_amount_trips'] | c9 |
| grain_unique | ✅ | 0 | 0 | c10,c11 |
| trip_count_conservation | ✅ | 4322940 | 4322940 | c10,c11 |
| fare_total | ✅ | 82040782.03 | 82040782.03 | c10,c11 |
| tip_total | ✅ | 11899553.19 | 11899553.19 | c10,c11 |
| revenue_total | ✅ | 93940335.22 | 93940335.22 | c10,c11 |
| revenue_row_identity | ✅ | 0.0 | 0.0 | c10,c11 |
| gross_billed_total | ✅ | 118393342.44 | 118393342.44 | c10,c11 |
| negative_trips_total | ✅ | 275565 | 275565 | c10,c11 |
| no_nulls | ✅ | 0 | 0 | c10,c11 |
| per_payment_type | ✅ | 0 | 0 | c12 |
| per_zone_trips | ✅ | 0 | 0 | c13 |
| zone_integrity | ✅ | 0 | 0 | c14 |
| payment_labels | ✅ | 0 | 0 | c15 |
| revenue_per_trip_sanity | ✅ | [5.0, 100.0] | 21.7307 | c10,c11 |
| llm_review | ✅ | ACCEPT | ACCEPT | c16,c17,c18,l4 |


## Repair Loop

| attempt | verdict | failed_checks |
|---|---|---|
| 1 | ACCEPT | - |


Full trace: `trace.jsonl` in the run directory. Explain the outcome with `python -m squad trace why 2025-06_20261212T164509_1bea7f`.
