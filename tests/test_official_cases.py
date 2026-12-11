"""The four mandatory cases of EVALUATOR_GUIDE.md / RESULTS_EXPECTATIONS.md."""
import pytest

from conftest import DEV, labels

EXPECTED = labels(DEV)


@pytest.mark.parametrize("claim_id", sorted(EXPECTED))
def test_decision_route_and_citations(dev_results, claim_id):
    exp, d = EXPECTED[claim_id], dev_results[claim_id].decision
    assert d.decision == exp["coverage_decision"]
    assert d.route == exp["route"]
    for clause in exp["required_citations"]:
        assert clause in d.citations
    assert d.needs_human_review == (exp["route"] != "automatic")


def test_001_covered_with_deductible(dev_results):
    d = dev_results["CLM-SYN-001"].decision
    assert d.fraud_risk == "low"
    assert d.eligible_amount_eur == 1550  # 1850 estimate - 300 deductible (C-05)
    assert d.confidence >= 0.75


def test_002_missing_estimate_is_not_fraud(dev_results):
    d = dev_results["CLM-SYN-002"].decision
    assert d.fraud_risk == "unknown"
    assert "C-04" not in d.citations


def test_003_contradictions_reported_without_accusation(dev_results):
    r = dev_results["CLM-SYN-003"]
    assert r.decision.fraud_risk == "high"
    assert r.store.consistency.status == "inconsistent"
    codes = " ".join(r.store.consistency.issues)
    assert "[timing]" in codes and "[amount]" in codes
    assert "pas une preuve" in r.decision.explanation


def test_004_exclusion_and_documented_fraud_divergence(dev_results):
    """Known divergence, kept on purpose and documented in the README.

    The official label says fraud_risk 'low' for CLM-SYN-004, but the attached
    estimate is dated before the incident, concerns body panels (not the engine)
    and differs from the declared amount: three contradictions in the sense of
    C-04. The refusal (C-02) is not affected.
    """
    d = dev_results["CLM-SYN-004"].decision
    assert d.decision == "not_covered" and d.route == "automatic" and "C-02" in d.citations
    assert d.fraud_risk != "low"
    assert any(s.startswith("timing") for s in d.fraud_signals)
    assert any(s.startswith("zone_estimate") for s in d.fraud_signals)
