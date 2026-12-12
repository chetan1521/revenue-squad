"""M1: the spend ledger blocks calls that could break a cap and records actual spend."""

import pytest

from squad.errors import SpendCapExceeded
from squad.harness.ledger import Price, SpendLedger, estimate_tokens


def test_price_cost():
    p = Price(input_per_m=1.0, output_per_m=5.0)
    assert p.cost(1_000_000, 0) == pytest.approx(1.0)
    assert p.cost(0, 200_000) == pytest.approx(1.0)


def test_estimate_is_conservative():
    text = "Reply with the single word OK."
    assert estimate_tokens(text) >= 8  # real tokenizers give ~7-9 tokens


def test_ledger_records_and_sums(tmp_path):
    led = SpendLedger(tmp_path / "l.jsonl", hard_cap_usd=1.0, working_cap_usd=0.5)
    led.record("m1", 100, 10, 0.1)
    led.record("m2", 100, 10, 0.2)
    assert led.total_spent() == pytest.approx(0.3)
    s = led.summary()
    assert s["by_model"]["m1"]["calls"] == 1
    assert s["total_usd"] == pytest.approx(0.3)


def test_ledger_blocks_over_working_cap(tmp_path):
    led = SpendLedger(tmp_path / "l.jsonl", hard_cap_usd=1.0, working_cap_usd=0.5)
    led.record("m", 1, 1, 0.45)
    led.authorise(0.04)  # fits
    with pytest.raises(SpendCapExceeded):
        led.authorise(0.06)


def test_ledger_blocks_over_run_cap(tmp_path):
    led = SpendLedger(tmp_path / "l.jsonl", hard_cap_usd=1.0, working_cap_usd=0.9)
    with pytest.raises(SpendCapExceeded):
        led.authorise(0.2, run_spent=0.35, run_cap=0.5)


def test_ledger_persists_across_instances(tmp_path):
    p = tmp_path / "l.jsonl"
    SpendLedger(p, 1.0, 0.5).record("m", 1, 1, 0.3)
    assert SpendLedger(p, 1.0, 0.5).total_spent() == pytest.approx(0.3)


def test_working_cap_cannot_exceed_hard_cap(tmp_path):
    with pytest.raises(ValueError):
        SpendLedger(tmp_path / "l.jsonl", hard_cap_usd=1.0, working_cap_usd=2.0)
