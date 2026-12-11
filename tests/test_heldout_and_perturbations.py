import tempfile
from pathlib import Path

import pytest

from conftest import HELDOUT, labels
from vericlaim import perturb
from vericlaim.evaluate import compare
from vericlaim.loader import load_cases
from vericlaim.orchestrator import run_case

HO_LABELS = labels(HELDOUT)


@pytest.fixture(scope="module")
def heldout_results(index):
    return {c.claim_id: run_case(c, index) for c in load_cases(HELDOUT)}


@pytest.mark.parametrize("claim_id", sorted(HO_LABELS))
def test_heldout_case(heldout_results, claim_id):
    row = compare(heldout_results[claim_id], HO_LABELS[claim_id])
    assert row["all_ok"], row
    assert row["risk_ok"] is not False, row


@pytest.mark.parametrize("p", perturb.PERTURBATIONS, ids=lambda p: p.name)
def test_perturbation(index, dev_cases, p):
    tmp = Path(tempfile.mkdtemp(prefix="vc-test-"))
    try:
        case, arb = perturb.build(p, dev_cases, tmp)
        r = run_case(case, index, arb)
    finally:
        perturb.cleanup(tmp)
    row = compare(r, p.expected)
    assert row["all_ok"], row
    # the graph always finishes with an observable state and a letter
    assert r.letter and r.decision.state is not None
