"""Evaluation bench: runs the dev split, the held-out split and the
perturbations, compares with the labels and writes measured metrics.

Nothing in the report is typed by hand: every number comes from this run.
"""
from __future__ import annotations

import json
import platform
import statistics
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from . import citations, perturb
from .contract import ContractIndex
from .fraud import risk_level
from .loader import load_cases
from .orchestrator import DEFAULT_CONTRACT, ROOT, CaseResult, run_case

SPLITS = {"dev": ROOT / "data" / "synthetic-dataset", "heldout": ROOT / "data" / "heldout"}


def _risk_ok(expected, got: str) -> bool | None:
    if expected is None:
        return None
    if expected == "elevated":
        return got in ("medium", "high")
    return expected == got


def compare(res: CaseResult, exp: dict) -> dict:
    d = res.decision
    exp_state = exp.get("expected_state") or exp.get("state")
    row = {
        "claim_id": d.claim_id,
        "expected_decision": exp.get("coverage_decision", exp.get("decision")),
        "decision": d.decision,
        "expected_route": exp["route"],
        "route": d.route,
        "expected_risk": exp.get("fraud_risk"),
        "fraud_risk": d.fraud_risk,
        "fraud_score": d.fraud_score,
        "required_citations": exp.get("required_citations", []),
        "citations": d.citations,
        "missing_citations": [c for c in exp.get("required_citations", []) if c not in d.citations],
        "expected_amount": exp.get("eligible_amount_eur"),
        "eligible_amount": d.eligible_amount_eur,
        "expected_state": exp_state,
        "state": d.state.value,
        "attempts": len(res.citation_errors),
        "total_ms": round(res.total_ms, 2),
    }
    row["decision_ok"] = row["decision"] == row["expected_decision"]
    row["route_ok"] = row["route"] == row["expected_route"]
    row["risk_ok"] = _risk_ok(row["expected_risk"], d.fraud_risk)
    row["citations_ok"] = not row["missing_citations"]
    row["amount_ok"] = (None if row["expected_amount"] is None
                        else abs((d.eligible_amount_eur or -1) - row["expected_amount"]) < 0.01)
    row["state_ok"] = None if exp_state is None else d.state.value == exp_state
    row["all_ok"] = all(v is not False for v in (row["decision_ok"], row["route_ok"], row["citations_ok"],
                                                    row["amount_ok"], row["state_ok"]))
    return row


def _rate(rows: list[dict], key: str) -> dict:
    vals = [r[key] for r in rows if r[key] is not None]
    return {"ok": sum(vals), "n": len(vals), "rate": round(sum(vals) / len(vals), 4) if vals else None}


def _pct(values: list[float], q: float) -> float:
    s = sorted(values)
    k = max(0, min(len(s) - 1, round(q * (len(s) - 1))))
    return s[k]


def summarize(rows: list[dict], results: list[CaseResult], index: ContractIndex) -> dict:
    decided = [r for r in results if r.store is not None]
    n_cits = sum(len(r.decision.citations) for r in decided)
    existing = sum(1 for r in decided for c in r.decision.citations
                   if (c.startswith("ev-") and r.store.get(c)) or (c.startswith("C-") and index.exists(c)))
    rejected = [r for r in results if r.decision.state.value in ("invalid_input", "citation_invalid")]
    final_invalid = sum(1 for r in decided if r not in rejected
                        and citations.validate(r.decision, r.store, index))
    auto = [r for r in rows if r["route"] == "automatic"]
    exp_auto = [r for r in rows if r["expected_route"] == "automatic"]
    review = [r for r in rows if r["route"] != "automatic"]
    exp_review = [r for r in rows if r["expected_route"] != "automatic"]
    return {
        "n_cases": len(rows),
        "all_checks_ok": _rate(rows, "all_ok"),
        "decision_accuracy": _rate(rows, "decision_ok"),
        "route_accuracy": _rate(rows, "route_ok"),
        "required_citation_recall": _rate(rows, "citations_ok"),
        "fraud_risk_accuracy": _rate(rows, "risk_ok"),
        "eligible_amount_exact": _rate(rows, "amount_ok"),
        "expected_state_match": _rate(rows, "state_ok"),
        "automatic_route_precision": {
            "correct": sum(r["expected_route"] == "automatic" for r in auto), "predicted": len(auto),
            "rate": round(sum(r["expected_route"] == "automatic" for r in auto) / len(auto), 4) if auto else None},
        "automatic_route_recall": {
            "found": sum(r["route"] == "automatic" for r in exp_auto), "expected": len(exp_auto)},
        "review_route_precision": {
            "correct": sum(r["expected_route"] != "automatic" for r in review), "predicted": len(review),
            "rate": round(sum(r["expected_route"] != "automatic" for r in review) / len(review), 4) if review else None},
        "review_route_recall": {
            "found": sum(r["route"] != "automatic" for r in exp_review), "expected": len(exp_review),
            "rate": round(sum(r["route"] != "automatic" for r in exp_review) / len(exp_review), 4) if exp_review else None},
        "human_or_fraud_review_rate": round(len(review) / len(rows), 4) if rows else None,
        "citations_total": n_cits,
        "citations_existing_rate": round(existing / n_cits, 4) if n_cits else None,
        "final_decisions_failing_validator": final_invalid,
        "rejected_outputs": len(rejected),
        "schema_errors": sum(len(r.schema_errors) for r in results),
        "arbiter_regenerations": sum(max(0, len(r.citation_errors) - 1) for r in results),
    }


def fraud_confusion(rows: list[dict]) -> dict:
    tp = sum(r["expected_route"] == "fraud_review" and r["route"] == "fraud_review" for r in rows)
    fp = sum(r["expected_route"] != "fraud_review" and r["route"] == "fraud_review" for r in rows)
    fn = sum(r["expected_route"] == "fraud_review" and r["route"] != "fraud_review" for r in rows)
    tn = len(rows) - tp - fp - fn
    prec = tp / (tp + fp) if tp + fp else None
    rec = tp / (tp + fn) if tp + fn else None
    f1 = 2 * prec * rec / (prec + rec) if prec and rec else None
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": None if prec is None else round(prec, 4),
            "recall": None if rec is None else round(rec, 4), "f1": None if f1 is None else round(f1, 4)}


def agent_failures(results: list[CaseResult]) -> dict:
    out: dict[str, dict[str, int]] = {}
    for r in results:
        for run in r.agent_runs:
            d = out.setdefault(run.agent, {})
            d[run.state.value] = d.get(run.state.value, 0) + 1
    return out


def latency(index: ContractIndex, cases: list, repeats: int) -> dict:
    run_case(cases[0][0], index)  # warm-up: imports, cairo initialisation
    totals: list[float] = []
    stages: dict[str, list[float]] = {}
    for _ in range(repeats):
        for case, arb in cases:
            r = run_case(case, index, arb)
            totals.append(r.total_ms)
            for k, v in r.stage_ms.items():
                stages.setdefault(k, []).append(v)
    return {
        "repeats": repeats, "runs": len(totals),
        "mean_ms": round(statistics.mean(totals), 2), "p50_ms": round(_pct(totals, 0.5), 2),
        "p95_ms": round(_pct(totals, 0.95), 2), "max_ms": round(max(totals), 2),
        "per_stage_mean_ms": {k: round(statistics.mean(v), 3) for k, v in sorted(stages.items())},
    }


def write_case(out_dir: Path, r: CaseResult) -> None:
    d = out_dir / r.claim_id
    d.mkdir(parents=True, exist_ok=True)
    (d / "decision.json").write_text(json.dumps(r.decision.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n")
    if r.store is not None:
        (d / "evidence-store.json").write_text(r.store.model_dump_json(indent=2) + "\n")
    (d / "letter.txt").write_text(r.letter)
    trace = r.to_json()
    trace.pop("decision")
    (d / "trace.json").write_text(json.dumps(trace, indent=2, ensure_ascii=False) + "\n")


def demo_check(index: ContractIndex) -> dict:
    """Compare our EvidenceStore on data/sample-claim with the kit's expected one."""
    case = load_cases(ROOT / "data" / "sample-claim")[0]
    r = run_case(case, index)
    exp = json.loads((ROOT / "data" / "sample-claim" / "expected-evidence-store.json").read_text())
    s = r.store

    def img(stem: str):
        return next((e for e in s.evidences if e.source_type == "image" and stem in e.evidence_id), None)

    exp_by_id = {e["evidence_id"]: e for e in exp["evidences"]}
    checks = {
        "incident_date": (s.by_attr("incident_date")[0].attributes["incident_date"],
                          exp_by_id["ev-form-incident-date"]["attributes"]["incident_date"]),
        "estimate_amount": (s.by_attr("estimate_amount_eur")[0].attributes["estimate_amount_eur"],
                            exp_by_id["ev-pdf-estimate-amount"]["attributes"]["amount_eur"]),
        "left_side_damaged": (img("left-side").attributes["damage_detected"],
                              exp_by_id["ev-image-left-side-damage"]["attributes"]["severity"] != "none"),
        "left_side_severity": (img("left-side").attributes["severity"],
                               exp_by_id["ev-image-left-side-damage"]["attributes"]["severity"]),
        "front_clear": (not img("front-bumper").attributes["damage_detected"],
                        exp_by_id["ev-image-front-bumper-clear"]["attributes"]["severity"] == "none"),
        "rear_clear": (not img("rear-view").attributes["damage_detected"],
                       exp_by_id["ev-image-rear-view-clear"]["attributes"]["severity"] == "none"),
        "collision_coverage": ("collision_damage" in s.by_attr("coverage")[0].attributes["coverage"], True),
        "consistency_status": (s.consistency.status, exp["consistency"]["status"]),
        "fraud_level": (risk_level(s.fraud.score), risk_level(exp["fraud"]["score"])),
    }
    return {"claim_id": case.claim_id, "decision": r.decision.decision, "route": r.decision.route,
            "explanation": r.decision.explanation, "schema_errors": r.schema_errors,
            "checks": {k: {"ours": a, "expected": b, "match": a == b} for k, (a, b) in checks.items()},
            "_result": r}


def extraction_eval(truth_file: str = "extraction-truth.json") -> dict:
    """Field-level exact match of the document and image agents against
    data/heldout/extraction-truth.json (values actually written in each piece)."""
    from datetime import date as _date

    from .agents import document_agent, image_agent
    from .models import Attachment, Claim, EvidenceStore, Incident

    truth = json.loads((ROOT / "data" / "heldout" / truth_file).read_text())
    fields: dict[str, dict[str, int]] = {}
    errors: list[dict] = []

    def score(field: str, expected, got, piece: str) -> None:
        f = fields.setdefault(field, {"ok": 0, "n": 0})
        f["n"] += 1
        if expected == got:
            f["ok"] += 1
        else:
            errors.append({"piece": piece, "field": field, "expected": expected, "got": got})

    for rel, t in truth.items():
        kind = "image" if t["kind"] == "image" else "document"
        claim = Claim(claim_id="EXTRACTION-TEST", policy_id="-", declared_amount_eur=1,
                      incident=Incident(date=_date(2026, 1, 1), type="collision", description="-"),
                      attachments=[Attachment(kind=kind, path=str(ROOT / rel), declared_ref=rel)],
                      source_file="extraction")
        store = EvidenceStore(claim_id="EXTRACTION-TEST")
        runs = (image_agent if kind == "image" else document_agent).run(claim, store)
        failed = runs[0].state.value != "ok"

        def attr(key):
            evs = store.by_attr(key)
            return evs[0].attributes[key] if evs else None

        if kind == "image":
            score("image_usable", t["usable"], not failed, rel)
            if t["usable"]:
                score("damage_detected", t["damage_detected"], attr("damage_detected"), rel)
        elif t.get("readable") is False:
            score("document_unreadable_flagged", True, failed, rel)
        else:
            amount = attr("estimate_amount_eur")
            score("estimate_amount_eur", t["estimate_amount_eur"], amount, rel)
            score("estimate_date", t["estimate_date"], attr("estimate_date"), rel)
            score("estimate_zone", t["estimate_zone"], attr("estimate_zone"), rel)
            score("reference", t["reference"], attr("reference"), rel)
            if t["estimate_amount_eur"] is None:
                score("missing_amount_flagged", True, failed, rel)
    for f in fields.values():
        f["rate"] = round(f["ok"] / f["n"], 4)
    return {"pieces": len(truth), "fields": fields, "errors": errors}


def run_all(out: Path, repeats: int = 5) -> dict:
    index = ContractIndex(DEFAULT_CONTRACT)
    out.mkdir(parents=True, exist_ok=True)
    report: dict = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "machine": {"python": platform.python_version(), "platform": platform.platform(),
                                "processor": platform.processor() or platform.machine()},
                    "splits": {}}
    all_rows, all_results, timing_cases = [], [], []
    for split, folder in SPLITS.items():
        labels = {e["claim_id"]: e for e in json.loads((folder / "expected-results.json").read_text())}
        rows, results = [], []
        for case in load_cases(folder):
            r = run_case(case, index)
            write_case(out / "cases", r)
            rows.append(compare(r, labels[case.claim_id]))
            results.append(r)
            timing_cases.append((case, None))
        report["splits"][split] = {"metrics": summarize(rows, results, index), "rows": rows}
        all_rows += rows
        all_results += results

    dev = {c.claim_id: c for c in load_cases(SPLITS["dev"])}
    tmp_root = Path(tempfile.mkdtemp(prefix="vericlaim-perturb-"))
    rows, results = [], []
    try:
        for p in perturb.PERTURBATIONS:
            tmp = tmp_root / p.name
            tmp.mkdir()
            case, arb = perturb.build(p, dev, tmp)
            r = run_case(case, index, arb)
            write_case(out / "cases", r)
            row = compare(r, p.expected)
            row["perturbation"] = p.name
            row["description"] = p.description
            row["citation_errors"] = r.citation_errors
            row["agent_states"] = [f"{a.agent}:{a.state.value}" for a in r.agent_runs if a.state.value != "ok"]
            rows.append(row)
            results.append(r)
        report["splits"]["perturbations"] = {"metrics": summarize(rows, results, index), "rows": rows}
        all_rows += rows
        all_results += results
        report["latency"] = latency(index, timing_cases, repeats)
    finally:
        perturb.cleanup(tmp_root)

    report["overall"] = {"metrics": summarize(all_rows, all_results, index),
                         "fraud_review_confusion": fraud_confusion(all_rows),
                         "agent_states": agent_failures(all_results)}
    scores = sorted((r["fraud_score"], r["claim_id"], r["expected_route"]) for r in all_rows
                    if r["fraud_score"] is not None)
    report["fraud_score_distribution"] = [{"claim_id": c, "score": s, "expected_route": e} for s, c, e in scores]
    demo = demo_check(index)
    write_case(out / "cases", demo.pop("_result"))
    report["demo_sample_claim"] = demo
    report["extraction"] = extraction_eval()
    report["extraction_variants"] = extraction_eval("extraction-truth-variants.json")
    first = out / "extraction-variants-first-run.json"
    if first.exists():  # frozen record, never rewritten
        report["extraction_variants_first_run"] = json.loads(first.read_text())
    report["cost"] = {"llm_api_calls": 0, "estimated_eur_per_claim": 0.0,
                      "note": "pipeline 100% local (CPU) : aucun appel a un service payant"}

    (out / "metrics.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    ex = json.loads((out / "cases" / "CLM-SYN-001" / "decision.json").read_text())
    (out / "example-decision.json").write_text(json.dumps(ex, indent=2, ensure_ascii=False) + "\n")
    return report
