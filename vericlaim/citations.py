"""Citation validator: rejects any decision that cites something that does not
exist, or that does not cite what its conclusion requires.

Three levels:

1. existence  - every ``ev-*`` id is in the EvidenceStore; every ``C-xx`` exists
   in the contract AND was retrieved into the store;
2. free text  - every id mentioned in the explanation is also a valid citation
   (catches ids invented inside prose);
3. support    - the citation set matches the conclusion (a covered decision
   cites the date, the amount, the period and the deductible clause; a refusal
   cites a contract source; every decision cites at least one evidence).
"""
from __future__ import annotations

import re

from .contract import ContractIndex
from .models import Decision, EvidenceStore

ID_RE = re.compile(r"\b(ev-[a-z0-9-]+|C-\d{2})\b")


def validate(decision: Decision, store: EvidenceStore, index: ContractIndex) -> list[str]:
    errors: list[str] = []
    valid: set[str] = set()
    for c in decision.citations:
        if c.startswith("ev-"):
            (valid.add(c) if store.get(c) else errors.append(f"unknown evidence id: {c}"))
        elif re.fullmatch(r"C-\d{2}", c):
            if not index.exists(c):
                errors.append(f"clause not in contract: {c}")
            elif not store.get("ev-contract-" + c.lower()):
                errors.append(f"clause not retrieved into the EvidenceStore: {c}")
            else:
                valid.add(c)
        else:
            errors.append(f"malformed citation: {c}")

    for mentioned in set(ID_RE.findall(decision.explanation)):
        if mentioned not in decision.citations:
            if mentioned.startswith("ev-") and not store.get(mentioned):
                errors.append(f"explanation mentions unknown evidence: {mentioned}")
            elif mentioned.startswith("C-") and not index.exists(mentioned):
                errors.append(f"explanation mentions unknown clause: {mentioned}")

    if not any(c.startswith("ev-") for c in valid):
        errors.append("no valid evidence cited")
    attrs = {k for c in valid if c.startswith("ev-") for k in store.get(c).attributes}
    if decision.decision == "covered":
        for key, label in (("incident_date", "incident date"), ("estimate_amount_eur", "estimate amount"),
                           ("effective_from", "policy period"), ("deductible_eur", "deductible")):
            if key not in attrs:
                errors.append(f"covered decision does not cite the {label}")
        if "C-05" not in valid or "C-01" not in valid:
            errors.append("covered decision must cite C-01 and C-05")
    if decision.decision == "not_covered":
        if not any(c.startswith("C-") for c in valid) and "coverage" not in attrs:
            errors.append("refusal cites no contract source")
    if decision.route == "fraud_review" and "C-04" not in valid:
        errors.append("fraud review must cite C-04")
    return errors
