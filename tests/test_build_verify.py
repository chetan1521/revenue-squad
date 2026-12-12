"""M4: builder + verifier. The correct builder is accepted; every mutation is rejected;
the verifier's context never contains builder artefacts; feedback carries no numbers."""

from __future__ import annotations

import re

import pytest

from evals.builder_mutations import MUTATIONS, mutated_writer
from squad.agents.builder import BuilderAgent, BuilderInput, contract_summary, reference_writer
from squad.agents.verifier import VerifierAgent, VerifierInput, sanitised_feedback
from squad.contract import load_contract
from squad.drift.models import DriftDecision
from squad.harness import policy
from squad.harness.validate import output_schema_errors


def prepare(gateway):
    c = load_contract()
    dec = DriftDecision(proceed=True, decisions=[], column_map={k: k for k in c.columns.required}, casts={})
    gateway.create_trips_view(policy.trips_view_select(c, dec, "VendorID"))
    return c


def build_and_verify(gateway, writer, month="2025-01"):
    c = prepare(gateway)
    inp = BuilderInput(month=month, attempt=1, contract_summary=contract_summary(c),
                       payment_labels=c.domains.payment_type)
    b = BuilderAgent(gateway, gateway.tracer, writer).run(inp)
    errs = output_schema_errors(b.output, c)
    gateway.register_candidate(b.output)
    v = VerifierAgent(gateway, gateway.tracer).run(VerifierInput(month=month, contract=c))
    return b, v, errs


def test_reference_builder_is_accepted(gateway):
    b, v, errs = build_and_verify(gateway, reference_writer)
    assert errs == []
    assert v.accept, [(c.name, c.expected, c.actual) for c in v.failed]
    assert len(v.checks) >= 13


@pytest.mark.parametrize("mid", list(MUTATIONS))
def test_every_builder_mutation_is_rejected(mid, gateway):
    _, v, _ = build_and_verify(gateway, mutated_writer(mid))
    assert not v.accept, f"{mid} ({MUTATIONS[mid].title}) slipped through"
    failed = {c.name for c in v.failed}
    assert failed & set(MUTATIONS[mid].should_fail), f"{mid}: expected one of {MUTATIONS[mid].should_fail}, got {failed}"


def test_feedback_contains_no_numbers(gateway):
    _, v, _ = build_and_verify(gateway, mutated_writer("M1"))
    fb = sanitised_feedback(v)
    assert fb
    for line in fb:
        assert not re.search(r"\d", line), f"feedback leaks a number: {line}"


def test_verifier_input_has_no_builder_fields():
    fields = set(VerifierInput.model_fields)
    assert fields == {"month", "contract"}
    for banned in ("sql", "builder", "prompt", "notes", "history", "attempt"):
        assert not any(banned in f for f in fields)


def test_verifier_manifest_excludes_builder_artefacts(gateway):
    build_and_verify(gateway, reference_writer)
    manifests = [e for e in gateway.tracer.events() if e["type"] == "context.manifest" and e["agent"] == "verifier"]
    assert manifests
    m = manifests[-1]
    assert "builder_sql" in m["excluded_by_policy"]
    assert not any("builder" in i or "sql" in i for i in m["inputs"])


def test_verifier_checks_cite_real_sql_calls(gateway):
    _, v, _ = build_and_verify(gateway, reference_writer)
    calls = {e["call_id"] for e in gateway.tracer.events() if e["type"] == "tool.sql" and e["agent"] == "verifier"}
    for ch in v.checks:
        assert ch.evidence and set(ch.evidence) <= calls, f"{ch.name} cites {ch.evidence}"


def test_schema_validation_catches_missing_columns(gateway):
    import pandas as pd
    errs = output_schema_errors(pd.DataFrame({"pickup_zone_id": [1]}), load_contract())
    assert any("missing columns" in e for e in errs)


def test_hugeint_sums_loaded_as_float_are_accepted_as_integers():
    """Regression (F3): SUM(CASE ...) returns HUGEINT -> float64 in pandas; correct output was rejected."""
    import pandas as pd
    c = load_contract()
    row = {k: [1] for k in c.output.columns}
    row.update({"borough": ["b"], "zone": ["z"], "payment_type_label": ["Cash"], "negative_amount_trips": [3.0],
                "trips": [10.0]})
    assert output_schema_errors(pd.DataFrame(row), c) == []
    row["trips"] = [10.5]
    assert any("non-integer" in e for e in output_schema_errors(pd.DataFrame(row), c))
