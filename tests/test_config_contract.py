"""M1: configuration and contract load and are internally consistent."""

from squad.config import load_limits, load_model_prices
from squad.contract import load_contract


def test_contract_loads_and_is_consistent():
    c = load_contract()
    # every revenue component must be a required column, otherwise drift could remove it silently
    for comp in c.revenue.components:
        assert comp in c.columns.required
    # pass-through fees must never be revenue components
    assert not set(c.revenue.components) & set(c.revenue.excluded_pass_through)
    # output grain columns exist in the output schema
    for g in c.output.grain:
        assert g in c.output.columns
    assert set(c.domains.payment_type) == {0, 1, 2, 3, 4, 5, 6}


def test_limits_have_safe_spend_caps():
    lim = load_limits()
    assert lim.spend["hard_cap_usd"] <= 20.0
    assert lim.spend["working_cap_usd"] < lim.spend["hard_cap_usd"]
    assert lim.run["max_build_attempts"] >= 1
    assert lim.llm["temperature"] == 0.0


def test_model_prices_cover_the_default_and_the_shortlist():
    prices = load_model_prices()
    lim = load_limits()
    assert lim.llm["default_model"] in prices
    shortlist = [m for m, p in prices.items() if p.get("comparison")]
    assert 7 <= len(shortlist) <= 10
    for m in shortlist:
        assert prices[m]["input"] >= 0 and prices[m]["output"] >= 0
