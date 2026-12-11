"""Fraud aggregator: an explainable score built from named signals.

score = 1 - prod(1 - w_i) over the signals that fire (noisy-OR). Each weight is
a hand-set prior, documented here, NOT a fitted model: with 4 labelled cases
there is nothing to fit honestly. A high score means "send to a human fraud
reviewer", never "this claim is fraudulent" (clause C-04).
"""
from __future__ import annotations

from datetime import date

from .consistency import Issue
from .models import EvidenceStore, Fraud

# signal code -> (weight, human readable label)
WEIGHTS: dict[str, tuple[float, str]] = {
    "timing": (0.45, "devis anterieur a la date du sinistre"),
    "amount_major": (0.35, "ecart important entre montant declare et devis"),
    "amount_minor": (0.10, "ecart modere entre montant declare et devis"),
    "amount_extreme": (0.15, "montant declare superieur au double du devis"),
    "zone_estimate": (0.20, "devis portant sur une autre zone que celle declaree"),
    "zone_image": (0.20, "dommage visible sur une autre zone que celle declaree"),
    "severity": (0.15, "gravite declaree superieure a la gravite visible"),
    "no_visible_damage": (0.15, "aucun dommage visible sur les images"),
    "early_claim": (0.10, "sinistre dans les 30 jours suivant la prise d'effet"),
}
LOW, HIGH = 0.30, 0.60


def run(store: EvidenceStore, issues: list[Issue]) -> Fraud:
    fired: list[tuple[str, list[str]]] = []
    for issue in issues:
        code = issue.code
        if code == "amount":
            code = "amount_major" if issue.level == "major" else "amount_minor"
            decl = store.by_attr("declared_amount_eur")
            est = store.by_attr("estimate_amount_eur")
            if decl and est and decl[0].attributes["declared_amount_eur"] > 2 * est[0].attributes["estimate_amount_eur"]:
                fired.append(("amount_extreme", issue.evidence_ids))
        fired.append((code, issue.evidence_ids))

    inc = store.by_attr("incident_date")
    start = [e for e in store.by_attr("effective_from") if e.attributes["effective_from"]]
    if inc and start:
        delta = (date.fromisoformat(inc[0].attributes["incident_date"])
                 - date.fromisoformat(start[0].attributes["effective_from"])).days
        if 0 <= delta < 30:
            fired.append(("early_claim", [inc[0].evidence_id, start[0].evidence_id]))

    remaining = 1.0
    signals: list[str] = []
    for code, ev_ids in fired:
        w, label = WEIGHTS[code]
        remaining *= 1 - w
        signals.append(f"{code} (+{w:.2f}) : {label} [{', '.join(ev_ids)}]")
    fraud = Fraud(score=round(1 - remaining, 3), signals=signals)
    store.fraud = fraud
    return fraud


def risk_level(score: float) -> str:
    return "low" if score < LOW else "medium" if score < HIGH else "high"
