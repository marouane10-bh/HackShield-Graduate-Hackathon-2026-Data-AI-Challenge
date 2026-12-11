import json
from pathlib import Path

import pytest

from vericlaim.contract import ContractIndex
from vericlaim.loader import load_cases
from vericlaim.orchestrator import DEFAULT_CONTRACT, ROOT, run_case

DEV = ROOT / "data" / "synthetic-dataset"
HELDOUT = ROOT / "data" / "heldout"


@pytest.fixture(scope="session")
def index():
    return ContractIndex(DEFAULT_CONTRACT)


@pytest.fixture(scope="session")
def dev_cases():
    return {c.claim_id: c for c in load_cases(DEV)}


@pytest.fixture(scope="session")
def dev_results(index, dev_cases):
    return {cid: run_case(c, index) for cid, c in dev_cases.items()}


def labels(folder: Path) -> dict:
    return {e["claim_id"]: e for e in json.loads((folder / "expected-results.json").read_text())}
