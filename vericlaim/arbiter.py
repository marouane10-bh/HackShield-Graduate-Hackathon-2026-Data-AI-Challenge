"""Blind arbiter: decides from the EvidenceStore only.

Its only input is an :class:`EvidenceStore`; it has no access to the claim,
the attachments or the file system (tested in ``tests/test_blind_arbiter.py``).
It can only cite evidence ids present in the store, and contract clauses that
the reasoner retrieved into the store (``ev-contract-c-xx``).

The decision table is ordered and deterministic:

1. no policy record            -> human review
2. incident outside the period -> not covered (C-01)
3. event excluded / not insured-> not covered (event clause)
4. period or basis unknown     -> human review
5. missing / unusable evidence -> human review (C-03), fraud risk "unknown"
6. material contradiction or high fraud score -> fraud review (C-01, C-04)
7. ambiguity or medium score   -> human review
8. otherwise                   -> covered, deductible applied (C-01, C-05)
"""
from __future__ import annotations

from .fraud import HIGH, LOW, risk_level
from .models import Decision, ErrorState, EvidenceStore

AUTO_MIN_CONFIDENCE = 0.75


class _Facts:
    def __init__(self, store: EvidenceStore):
        self.store = store

    def ev(self, key: str):
        evs = self.store.by_attr(key)
        return evs[0] if evs else None

    def val(self, key: str):
        e = self.ev(key)
        return None if e is None else e.attributes[key]

    def clause(self, clause_id: str) -> list[str]:
        """Return [clause_id] only if the reasoner stored that clause."""
        return [clause_id] if self.store.get("ev-contract-" + clause_id.lower()) else []

    def ids(self, *keys: str) -> list[str]:
        out = []
        for k in keys:
            e = self.ev(k)
            if e is not None and e.evidence_id not in out:
                out.append(e.evidence_id)
        return out


def _conf(store: EvidenceStore, citations: list[str], floor: float = 0.0) -> float:
    vals = [store.get(c).confidence for c in citations if c.startswith("ev-") and store.get(c)]
    return round(max(floor, min(vals)) if vals else floor, 2)


def decide(store: EvidenceStore) -> Decision:
    f = _Facts(store)
    cid = store.claim_id
    score = store.fraud.score
    signals = list(store.fraud.signals)
    base = dict(claim_id=cid, fraud_score=score, fraud_signals=signals)

    def review(route: str, citations: list[str], why: str, risk: str | None = None, conf: float = 0.6,
               state: ErrorState = ErrorState.NEEDS_HUMAN_REVIEW) -> Decision:
        return Decision(**base, decision="undetermined", route=route, fraud_risk=risk or risk_level(score),
                        eligible_amount_eur=None, citations=citations, confidence=conf,
                        needs_human_review=True, explanation=why, state=state)

    if f.ev("coverage") is None:
        cits = f.ids("incident_date")
        return review("human_review", cits, "Police introuvable : la couverture ne peut pas etre verifiee.",
                      risk="unknown")

    finding = store.get("ev-contract-coverage-finding")
    basis = finding.attributes["coverage_basis"] if finding else "unknown"
    period_ok = finding.attributes["period_ok"] if finding else None
    event_clause = finding.attributes.get("event_clause") if finding else None

    if period_ok is False:
        cits = f.ids("incident_date", "effective_from") + f.clause("C-01")
        return Decision(**base, decision="not_covered", route="automatic", fraud_risk=risk_level(score),
                        citations=cits, confidence=_conf(store, cits), needs_human_review=False,
                        explanation=f"Le sinistre du {f.val('incident_date')} est hors de la periode de validite "
                                    f"de la police ({f.val('effective_from')} - {f.val('effective_to')}), "
                                    f"condition de la clause C-01.")
    if basis in ("excluded_event", "not_in_policy"):
        cits = f.ids("incident_type", "coverage") + ["ev-contract-coverage-finding"]
        cits += f.clause(event_clause) if event_clause and basis == "excluded_event" else []
        why = (f"L'evenement '{f.val('incident_type')}' est exclu par la clause {event_clause}."
               if basis == "excluded_event" else
               f"La garantie requise ({finding.attributes.get('required_coverage')}) n'est pas souscrite "
               f"(garanties : {', '.join(f.val('coverage'))}).")
        if score >= LOW:
            why += " Des signaux de fraude sont releves pour audit, sans effet sur ce refus fonde sur le contrat."
        return Decision(**base, decision="not_covered", route="automatic", fraud_risk=risk_level(score),
                        citations=cits, confidence=_conf(store, cits), needs_human_review=False, explanation=why)
    if period_ok is None or basis == "unknown":
        cits = f.ids("incident_type", "effective_from") + ["ev-contract-coverage-finding"] + f.clause("C-01")
        what = "la periode de validite de la police" if period_ok is None else "la base contractuelle de l'evenement"
        return review("human_review", cits, f"Impossible de verifier {what} : transmission a un gestionnaire.")

    # basis == covered_event and the date is inside the period
    usable_imgs = [e for e in store.evidences if e.source_type == "image" and "damage_detected" in e.attributes]
    unusable = [e for e in store.evidences if e.attributes.get("unusable")]
    missing = []
    if f.ev("estimate_amount_eur") is None:
        missing.append("devis exploitable (montant)")
    if not usable_imgs:
        missing.append("photo exploitable du dommage")
    if missing or unusable:
        cits = f.ids("declared_images") + [e.evidence_id for e in unusable + usable_imgs] + f.clause("C-03")
        why = "Pieces insuffisantes"
        if missing:
            why += f" : manque {', '.join(missing)}"
        if unusable:
            why += f" ; pieces inutilisables : {', '.join(e.source_ref for e in unusable)}"
        why += ". Une piece manquante ne prouve pas une fraude (C-03) : revue humaine, risque non evalue."
        return review("human_review", cits, why, risk="unknown")

    issue_ids = sorted({i for s in store.consistency.issues for i in _ids_in(s)})
    if store.consistency.status == "inconsistent" or score >= HIGH:
        cits = issue_ids + f.clause("C-01") + f.clause("C-04")
        return review("fraud_review", cits,
                      f"Contradictions materielles ({len(store.consistency.issues)}) et score {score:.2f} : "
                      "transmission en revue fraude (C-04). Un signal de fraude n'est pas une preuve de fraude.")
    if store.consistency.status == "ambiguous" or score >= LOW:
        cits = issue_ids + f.clause("C-01")
        return review("human_review", cits,
                      f"Dossier ambigu (score {score:.2f}) : verification humaine avant decision.")

    estimate = f.val("estimate_amount_eur")
    deductible = f.val("deductible_eur") or 0
    eligible = max(0.0, estimate - deductible)
    dmg = [e.evidence_id for e in usable_imgs if e.attributes["damage_detected"]]
    cits = f.ids("incident_date", "effective_from") + dmg + f.ids("estimate_amount_eur", "deductible_eur")
    cits += ["ev-contract-coverage-finding"] + f.clause("C-01") + f.clause("C-05")
    conf = _conf(store, cits)
    if conf < AUTO_MIN_CONFIDENCE:
        return review("human_review", cits, f"Confiance insuffisante ({conf:.2f}) pour une decision automatique.",
                      conf=conf)
    return Decision(**base, decision="covered", route="automatic", fraud_risk=risk_level(score),
                    eligible_amount_eur=eligible, citations=cits, confidence=conf, needs_human_review=False,
                    explanation=f"Collision couverte (C-01). Montant eligible = devis {estimate:g} EUR - franchise "
                                f"{deductible:g} EUR = {eligible:g} EUR (C-05).")


def _ids_in(text: str) -> list[str]:
    import re

    return re.findall(r"ev-[a-z0-9-]+", text)
