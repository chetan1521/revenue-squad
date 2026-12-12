# Run Summary: R2025__us-anthropic-claude-haiku-5-5

| | |
|---|---|
| **Month** | 2025-01 |
| **Label** | R2025__us-anthropic-claude-haiku-5-5 |
| **Status** | **PASS** |
| **Run ID** | `R2025__us-anthropic-claude-haiku-5-5_20261212T125945_9af277` |
| **Model** | `us.anthropic.claude-haiku-5-5` |
| **Build attempts** | 1 |
| **Model calls / tokens / cost** | 4 / 6312 / $0.0021 |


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
| F1 | schema_new_known | cbd_congestion_fee | ADAPT | INFO | ADAPT | column 'cbd_congestion_fee' is new since the baseline; the contract lists it as not part of revenue, so it is excluded by definition / model proposed a looser a |
| F2 | domain | payment_type | INFO | - | INFO | contract payment codes not seen in the reference months: [5] |
| F3 | domain | VendorID | WARN | WARN | WARN | unknown VendorID values [7]; vendor isn't part of the revenue grain |
| F4 | temporal | tpep_pickup_datetime | INFO | - | INFO | 22 rows (0.00%) outside the target month are excluded by the month rule |


## Verification (final attempt)

| check | passed | expected | actual | evidence |
|---|---|---|---|---|
| output_columns | ✅ | ['pickup_zone_id', 'borough', 'zone', 'payment_type', 'payment_type_label', 'trips', 'fare_revenue', 'tip_revenue', 'revenue', 'gross_billed', 'negative_amount_trips'] | ['pickup_zone_id', 'borough', 'zone', 'payment_type', 'payment_type_label', 'trips', 'fare_revenue', 'tip_revenue', 'revenue', 'gross_billed', 'negative_amount_trips'] | c9 |
| grain_unique | ✅ | 0 | 0 | c10,c11 |
| trip_count_conservation | ✅ | 3475204 | 3475204 | c10,c11 |
| fare_total | ✅ | 59362716.98 | 59362716.98 | c10,c11 |
| tip_total | ✅ | 10285923.4 | 10285923.4 | c10,c11 |
| revenue_total | ✅ | 69648640.38 | 69648640.38 | c10,c11 |
| revenue_row_identity | ✅ | 0.0 | 0.0 | c10,c11 |
| gross_billed_total | ✅ | 89004415.5 | 89004415.5 | c10,c11 |
| negative_trips_total | ✅ | 144118 | 144118 | c10,c11 |
| no_nulls | ✅ | 0 | 0 | c10,c11 |
| per_payment_type | ✅ | 0 | 0 | c12 |
| per_zone_trips | ✅ | 0 | 0 | c13 |
| zone_integrity | ✅ | 0 | 0 | c14 |
| payment_labels | ✅ | 0 | 0 | c15 |
| revenue_per_trip_sanity | ✅ | [5.0, 100.0] | 20.0416 | c10,c11 |
| llm_review | ✅ | ACCEPT | ACCEPT | c16,c17,c18,l4 |


## Repair Loop

| attempt | verdict | failed_checks |
|---|---|---|
| 1 | ACCEPT | - |


Full trace: `trace.jsonl` in the run directory. Explain the outcome with `python -m squad trace why R2025__us-anthropic-claude-haiku-5-5_20261212T125945_9af277`.
