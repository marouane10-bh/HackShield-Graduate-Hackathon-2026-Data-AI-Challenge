"""Deterministic coordinator. Code, not a language model, decides the steps,
the retries and the error states (ARCHITECTURE.md).

    validate -> [form] -> [image || document] -> contract -> consistency
             -> fraud -> blind arbiter -> citation validator (retry) -> letter

The graph always runs to the end: every failure becomes a state and is kept in
the result instead of raising.
"""
from __future__ import annotations

import contextvars
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import logging

import jsonschema

from . import arbiter as arbiter_mod
from . import citations, consistency, contract, fraud, letter
from .agents import document_agent, form_agent, image_agent
from .loader import InvalidInput, RawCase, normalize
from .models import AgentRun, Decision, ErrorState, EvidenceStore

logging.getLogger("pypdf").setLevel(logging.ERROR)  # agent states already record unreadable PDFs

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "contracts" / "evidence-store.schema.json"
DEFAULT_CONTRACT = ROOT / "data" / "synthetic-dataset" / "contracts" / "auto-policy-synthetic.md"
MAX_ARBITER_ATTEMPTS = 2

Arbiter = Callable[[EvidenceStore], Decision]

# ------------------------------------------------------------------ blindness
_BLIND = contextvars.ContextVar("vericlaim_blind", default=False)


class BlindnessViolation(RuntimeError):
    pass


def _audit(event: str, args: tuple) -> None:
    if _BLIND.get() and event in ("open", "os.listdir", "os.scandir"):
        target = Path(str(args[0])).name if args and isinstance(args[0], (str, Path)) else "?"
        raise BlindnessViolation(f"arbiter tried to access the file system: {event} {target}")


sys.addaudithook(_audit)


def call_blind(arb: Arbiter, store: EvidenceStore) -> Decision:
    """Run the arbiter on a detached copy of the store with file access blocked."""
    copy = EvidenceStore.model_validate_json(store.model_dump_json())
    token = _BLIND.set(True)
    try:
        return arb(copy)
    finally:
        _BLIND.reset(token)


# ------------------------------------------------------------------- results
@dataclass
class CaseResult:
    claim_id: str
    decision: Decision
    store: EvidenceStore | None
    agent_runs: list[AgentRun] = field(default_factory=list)
    stage_ms: dict[str, float] = field(default_factory=dict)
    total_ms: float = 0.0
    letter: str = ""
    citation_errors: list[list[str]] = field(default_factory=list)  # one list per attempt
    schema_errors: list[str] = field(default_factory=list)

    def to_json(self) -> dict:
        return {
            "decision": self.decision.model_dump(mode="json"),
            "agent_runs": [r.model_dump(mode="json") for r in self.agent_runs],
            "stage_ms": {k: round(v, 2) for k, v in self.stage_ms.items()},
            "total_ms": round(self.total_ms, 2),
            "citation_errors": self.citation_errors,
            "schema_errors": self.schema_errors,
        }


_SCHEMA = None


def schema_errors(store: EvidenceStore) -> list[str]:
    global _SCHEMA
    if _SCHEMA is None:
        _SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(_SCHEMA)
    return [f"{'/'.join(map(str, e.path))}: {e.message}" for e in validator.iter_errors(store.model_dump(mode="json"))]


def _merge(target: EvidenceStore, part: EvidenceStore) -> None:
    for ev in part.evidences:
        target.add(ev)


def run_case(case: RawCase, index: contract.ContractIndex | None = None, arb: Arbiter | None = None,
             detector: image_agent.DamageDetector | None = None) -> CaseResult:
    index = index or contract.ContractIndex(DEFAULT_CONTRACT)
    arb = arb or arbiter_mod.decide
    t_start = time.perf_counter()
    stage: dict[str, float] = {}

    def timed(name: str, fn, *a, **kw):
        t0 = time.perf_counter()
        out = fn(*a, **kw)
        stage[name] = stage.get(name, 0.0) + (time.perf_counter() - t0) * 1e3
        return out

    # 1. validation
    try:
        claim, policy = timed("validation", normalize, case)
    except InvalidInput as exc:
        dec = Decision(claim_id=case.claim_id, decision="undetermined", route="human_review", fraud_score=None,
                       fraud_risk="unknown", fraud_signals=[], citations=[], confidence=0.0,
                       needs_human_review=True, explanation=f"Dossier rejete a la validation : {exc}",
                       state=ErrorState.INVALID_INPUT)
        return CaseResult(case.claim_id, dec, None,
                          [AgentRun(agent="validation", target=case.claim_id, state=ErrorState.INVALID_INPUT,
                                    detail=str(exc))],
                          stage, (time.perf_counter() - t_start) * 1e3, letter.draft(dec))

    store = EvidenceStore(claim_id=claim.claim_id)
    runs: list[AgentRun] = [AgentRun(agent="validation", target=claim.claim_id, state=ErrorState.OK)]

    # 2. specialists: form first (cheap), image and document in parallel
    timed("form_agent", form_agent.run, claim, policy, store)
    runs.append(AgentRun(agent="form", target=claim.claim_id,
                         state=ErrorState.OK if policy else ErrorState.INVALID_INPUT,
                         detail="" if policy else f"policy {claim.policy_id} not found"))
    img_store, doc_store = EvidenceStore(claim_id=claim.claim_id), EvidenceStore(claim_id=claim.claim_id)
    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=2) as pool:
        f_img = pool.submit(image_agent.run, claim, img_store, detector)
        f_doc = pool.submit(document_agent.run, claim, doc_store)
        img_runs, doc_runs = f_img.result(), f_doc.result()
    stage["specialists_parallel"] = (time.perf_counter() - t0) * 1e3
    stage["image_agent"] = sum(r.duration_ms for r in img_runs)
    stage["document_agent"] = sum(r.duration_ms for r in doc_runs)
    _merge(store, img_store)
    _merge(store, doc_store)
    runs += img_runs + doc_runs

    # 3. contract reasoning, consistency, fraud (EvidenceStore only)
    timed("contract_reasoner", contract.run, store, index)
    issues = timed("consistency_auditor", consistency.run, store)
    timed("fraud_aggregator", fraud.run, store, issues)

    # 4. blind arbiter + citation validator with retry
    errors_log: list[list[str]] = []
    decision: Decision | None = None
    for _ in range(MAX_ARBITER_ATTEMPTS):
        try:
            candidate = timed("arbiter", call_blind, arb, store)
        except BlindnessViolation as exc:
            errors_log.append([str(exc)])
            continue
        errs = timed("citation_validator", citations.validate, candidate, store, index)
        errors_log.append(errs)
        if not errs:
            decision = candidate
            break
    if decision is None:
        valid = [c for c in (candidate.citations if 'candidate' in locals() else [])
                 if (c.startswith("ev-") and store.get(c)) or (c.startswith("C-") and index.exists(c)
                                                              and store.get("ev-contract-" + c.lower()))]
        decision = Decision(claim_id=claim.claim_id, decision="undetermined", route="human_review",
                            fraud_score=store.fraud.score, fraud_risk="unknown",
                            fraud_signals=store.fraud.signals, citations=valid, confidence=0.0,
                            needs_human_review=True,
                            explanation=f"Sortie de l'arbitre rejetee apres {MAX_ARBITER_ATTEMPTS} tentatives "
                                        f"({'; '.join(errors_log[-1]) if errors_log else 'aucune sortie'}) : "
                                        f"revue humaine obligatoire.",
                            state=ErrorState.CITATION_INVALID)
    runs.append(AgentRun(agent="arbiter", target=claim.claim_id, state=decision.state,
                         detail=f"{len(errors_log)} attempt(s)"))

    draft = timed("letter_writer", letter.draft, decision)
    schema_errs = timed("schema_check", schema_errors, store)
    return CaseResult(claim.claim_id, decision, store, runs, stage, (time.perf_counter() - t_start) * 1e3,
                      draft, errors_log, schema_errs)
