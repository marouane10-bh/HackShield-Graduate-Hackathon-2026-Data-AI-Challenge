"""Blind arbiter, citation validator and EvidenceStore schema."""
import json
import shutil
import tempfile
from pathlib import Path

import jsonschema
import pytest

from vericlaim import arbiter, citations
from vericlaim.loader import RawCase
from vericlaim.models import EvidenceStore
from vericlaim.orchestrator import ROOT, SCHEMA_PATH, BlindnessViolation, call_blind, run_case


# ------------------------------------------------------------------ blindness
def test_arbiter_cannot_open_files(dev_results):
    store = dev_results["CLM-SYN-001"].store

    def peeking(s):
        open(ROOT / "README.md").read()

    with pytest.raises(BlindnessViolation):
        call_blind(peeking, store)


def test_arbiter_decides_with_raw_pieces_gone(index, dev_cases, dev_results):
    """Run the specialists on copies, delete the copies, then run the arbiter:
    the decision must be identical to the normal run."""
    base = dev_cases["CLM-SYN-001"]
    tmp = Path(tempfile.mkdtemp())
    raw = json.loads(json.dumps(base.raw))
    for i, a in enumerate(raw["attachments"]):
        src = (base.base_dir / a).resolve()
        dst = tmp / src.name
        shutil.copy(src, dst)
        raw["attachments"][i] = str(dst)
    r = run_case(RawCase(raw=raw, base_dir=tmp, policies=base.policies, source_file="copy"), index)
    shutil.rmtree(tmp)
    assert not tmp.exists()
    again = call_blind(arbiter.decide, r.store)
    ref = dev_results["CLM-SYN-001"].decision
    assert (again.decision, again.route, again.eligible_amount_eur, again.citations) == \
           (ref.decision, ref.route, ref.eligible_amount_eur, ref.citations)


def test_arbiter_input_is_a_detached_copy(dev_results):
    store = dev_results["CLM-SYN-001"].store
    before = store.model_dump_json()

    def vandal(s: EvidenceStore):
        s.evidences.clear()
        return arbiter.decide(store)

    call_blind(vandal, store)
    assert store.model_dump_json() == before


# ------------------------------------------------------------------ citations
def _valid(dev_results, cid="CLM-SYN-001"):
    r = dev_results[cid]
    return r.decision, r.store


def test_valid_decision_passes(dev_results, index):
    d, s = _valid(dev_results)
    assert citations.validate(d, s, index) == []


@pytest.mark.parametrize("bad, expected", [
    ("ev-invented-proof", "unknown evidence id"),
    ("C-09", "clause not in contract"),
    ("C-03", "clause not retrieved"),  # exists in the contract, removed from the store below
    ("Clause-1", "malformed citation"),
])
def test_invalid_citation_rejected(dev_results, index, bad, expected):
    d, s = _valid(dev_results)
    if bad == "C-03":
        s = EvidenceStore.model_validate_json(s.model_dump_json())
        s.evidences = [e for e in s.evidences if e.evidence_id != "ev-contract-c-03"]
    errs = citations.validate(d.model_copy(update={"citations": d.citations + [bad]}), s, index)
    assert any(expected in e for e in errs), errs


def test_id_invented_in_explanation_rejected(dev_results, index):
    d, s = _valid(dev_results)
    d2 = d.model_copy(update={"explanation": d.explanation + " Confirme par ev-photo-expert."})
    assert any("explanation mentions unknown evidence" in e for e in citations.validate(d2, s, index))


def test_covered_without_deductible_rejected(dev_results, index):
    d, s = _valid(dev_results)
    d2 = d.model_copy(update={"citations": [c for c in d.citations if c not in ("C-05", "ev-policy-deductible")]})
    errs = citations.validate(d2, s, index)
    assert any("deductible" in e for e in errs) and any("C-05" in e for e in errs)


def test_fraud_review_must_cite_c04(dev_results, index):
    d, s = _valid(dev_results, "CLM-SYN-003")
    d2 = d.model_copy(update={"citations": [c for c in d.citations if c != "C-04"]})
    assert any("C-04" in e for e in citations.validate(d2, s, index))


# --------------------------------------------------------------------- schema
def test_stores_match_official_schema(dev_results):
    schema = json.loads(SCHEMA_PATH.read_text())
    for r in dev_results.values():
        jsonschema.validate(r.store.model_dump(mode="json"), schema)
        assert r.schema_errors == []


def test_kit_example_store_loads_in_our_model():
    data = json.loads((ROOT / "data" / "sample-claim" / "expected-evidence-store.json").read_text())
    assert EvidenceStore.model_validate(data).claim_id == "CLM-DEMO-001"


def test_example_decision_has_required_fields():
    path = ROOT / "results" / "example-decision.json"
    if not path.exists():
        pytest.skip("run `python -m vericlaim evaluate` first")
    d = json.loads(path.read_text())
    for key in ("claim_id", "decision", "route", "fraud_score", "citations", "confidence"):
        assert key in d
