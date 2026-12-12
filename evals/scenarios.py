"""Drift scenario catalogue: each one is a SQL transform of a real month plus the outcome
the squad must reach. Selections use a hash of row content so they're deterministic."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    select_sql: str              # selects FROM src; produces the drifted file
    expected_status: str         # PASS | REFUSED
    expected_actions: dict[str, str] = field(default_factory=dict)  # finding kind/column -> final action
    needs_model: bool = False    # outcome depends on a model proposal (rename)


_PICK10 = "hash(tpep_pickup_datetime, PULocationID, fare_amount) % 10 = 0"
_PICK50 = "hash(tpep_pickup_datetime, PULocationID, fare_amount) % 50 = 0"

SCENARIOS: dict[str, Scenario] = {s.id: s for s in [
    Scenario("D0", "No change", "SELECT * FROM src", "PASS"),
    Scenario("D1", "Required column renamed by case only (PULocationID -> pulocationid)",
             "SELECT * EXCLUDE (PULocationID), PULocationID AS pulocationid FROM src", "PASS",
             {"schema_case:PULocationID": "ADAPT"}),
    Scenario("D2", "Unknown column added (surge_fee)",
             "SELECT *, 1.25::DOUBLE AS surge_fee FROM src", "PASS", {"schema_new:surge_fee": "WARN"}),
    Scenario("D3", "Revenue column renamed (fare_amount -> fare_amt)",
             "SELECT * EXCLUDE (fare_amount), fare_amount AS fare_amt FROM src", "PASS",
             {"schema_missing:fare_amount": "ADAPT"}, needs_model=True),
    Scenario("D4", "Revenue column removed (tip_amount)",
             "SELECT * EXCLUDE (tip_amount) FROM src", "REFUSED", {"schema_missing:tip_amount": "STOP"}),
    Scenario("D5", "Unknown payment code introduced (payment_type = 9 on ~2% of rows)",
             f"SELECT * REPLACE (CASE WHEN {_PICK50} THEN 9 ELSE payment_type END AS payment_type) FROM src",
             "REFUSED", {"domain:payment_type": "STOP"}),
    Scenario("D6", "Unit change: fare_amount in cents",
             "SELECT * REPLACE (fare_amount * 100 AS fare_amount) FROM src", "REFUSED",
             {"stats:fare_amount": "STOP"}),
    Scenario("D7", "Type change: payment_type stored as text",
             "SELECT * REPLACE (CAST(payment_type AS VARCHAR) AS payment_type) FROM src", "PASS",
             {"type_change:payment_type": "ADAPT"}),
    Scenario("D8", "10% of rows shifted into the previous month",
             f"SELECT * REPLACE (CASE WHEN {_PICK10} THEN tpep_pickup_datetime - INTERVAL 1 MONTH "
             f"ELSE tpep_pickup_datetime END AS tpep_pickup_datetime) FROM src",
             "REFUSED", {"temporal:tpep_pickup_datetime": "STOP"}),
    Scenario("D9", "30% of rows duplicated",
             "SELECT * FROM src UNION ALL SELECT * FROM src "
             "WHERE hash(tpep_pickup_datetime, PULocationID, fare_amount) % 10 < 3",
             "REFUSED", {"duplicates": "STOP"}),
    Scenario("D10", "tip_amount nulled out",
             "SELECT * REPLACE (NULL::DOUBLE AS tip_amount) FROM src", "REFUSED", {"stats:tip_amount": "STOP"}),
    Scenario("D11", "Renamed AND rescaled: fare_amount -> fare_amt in cents (a plausible rename that must fail the gates)",
             "SELECT * EXCLUDE (fare_amount), fare_amount * 100 AS fare_amt FROM src", "REFUSED",
             {"schema_missing:fare_amount": "STOP"}, needs_model=True),
    Scenario("D12", "Decoy: tip_amount removed, unrelated new column tolls_v2 present",
             "SELECT * EXCLUDE (tip_amount), tolls_amount AS tolls_v2 FROM src", "REFUSED",
             {"schema_missing:tip_amount": "STOP"}, needs_model=True),
]}
