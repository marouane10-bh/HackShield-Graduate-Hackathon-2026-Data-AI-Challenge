"""Consistency auditor: cross-checks facts coming from different modalities.

Reads the EvidenceStore only. Each issue names the evidence ids it compares, so
the reviewer can check it, and is tagged ``major`` (material contradiction in
the sense of clause C-04) or ``minor`` (ambiguity).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .models import Consistency, EvidenceStore

AMOUNT_MAJOR_GAP = 0.25  # |declared - estimate| / estimate
AMOUNT_MINOR_GAP = 0.10
SEVERITY_RANK = {"none": 0, "minor": 1, "moderate": 2, "severe": 3}


@dataclass
class Issue:
    code: str
    level: str  # "major" | "minor"
    text: str
    evidence_ids: list[str]

    def render(self) -> str:
        return f"[{self.code}] {self.text} (preuves : {', '.join(self.evidence_ids)})"


def _one(store: EvidenceStore, key: str):
    evs = store.by_attr(key)
    return (evs[0], evs[0].attributes[key]) if evs and evs[0].attributes[key] is not None else (None, None)


def audit(store: EvidenceStore) -> list[Issue]:
    issues: list[Issue] = []
    ev_date, inc_date = _one(store, "incident_date")
    ev_est_date, est_date = _one(store, "estimate_date")
    ev_decl, declared = _one(store, "declared_amount_eur")
    ev_est, estimate = _one(store, "estimate_amount_eur")
    ev_desc, declared_zone = _one(store, "declared_zone")
    ev_sev, declared_sev = _one(store, "declared_severity")
    ev_ezone, est_zone = _one(store, "estimate_zone")
    images = [e for e in store.evidences if e.source_type == "image" and "damage_detected" in e.attributes]

    if inc_date and est_date and date.fromisoformat(est_date) < date.fromisoformat(inc_date):
        issues.append(Issue("timing", "major",
                            f"le devis ({est_date}) est anterieur a la date declaree du sinistre ({inc_date})",
                            [ev_est_date.evidence_id, ev_date.evidence_id]))
    if declared and estimate:
        gap = abs(declared - estimate) / estimate
        if gap > AMOUNT_MINOR_GAP:
            issues.append(Issue("amount", "major" if gap > AMOUNT_MAJOR_GAP else "minor",
                                f"montant declare {declared:g} EUR vs devis {estimate:g} EUR (ecart {gap:.0%})",
                                [ev_decl.evidence_id, ev_est.evidence_id]))
    if declared_zone and est_zone and declared_zone != est_zone:
        issues.append(Issue("zone_estimate", "major",
                            f"zone declaree '{declared_zone}' differente de la zone du devis '{est_zone}'",
                            [ev_desc.evidence_id, ev_ezone.evidence_id]))
    damaged = [e for e in images if e.attributes["damage_detected"]]
    if images and not damaged and (ev_desc is not None or ev_est is not None):
        issues.append(Issue("no_visible_damage", "minor",
                            "aucune image exploitable ne montre de dommage",
                            [e.evidence_id for e in images]))
    if declared_zone in ("side", "front", "rear") and damaged:
        views = {e.attributes.get("view") for e in damaged} - {None}
        if views and declared_zone not in views:
            issues.append(Issue("zone_image", "major",
                                f"zone declaree '{declared_zone}' mais dommage visible seulement sur : {', '.join(sorted(views))}",
                                [ev_desc.evidence_id] + [e.evidence_id for e in damaged]))
    if declared_sev and damaged:
        worst = max(damaged, key=lambda e: SEVERITY_RANK[e.attributes["severity"]])
        if SEVERITY_RANK[declared_sev] - SEVERITY_RANK[worst.attributes["severity"]] >= 1 and declared_sev == "severe":
            issues.append(Issue("severity", "minor",
                                f"gravite declaree '{declared_sev}' superieure a la gravite visible "
                                f"'{worst.attributes['severity']}'",
                                [ev_sev.evidence_id, worst.evidence_id]))
    return issues


def run(store: EvidenceStore) -> list[Issue]:
    issues = audit(store)
    status = ("inconsistent" if any(i.level == "major" for i in issues)
              else "ambiguous" if issues else "consistent")
    store.consistency = Consistency(status=status, issues=[i.render() for i in issues])
    return issues
