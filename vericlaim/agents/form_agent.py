"""Form agent: turns the validated claim form and policy record into evidence.

Deterministic: confidence is 1.0 for values copied from the form, lower for
facts inferred from the free-text description by keyword rules.
"""
from __future__ import annotations

from ..models import Claim, Evidence, EvidenceStore, Policy
from ..text_rules import main_zone, severity_in


def run(claim: Claim, policy: Policy | None, store: EvidenceStore) -> list[str]:
    ref = claim.source_file.rsplit("/", 1)[-1] + f"#{claim.claim_id}"
    inc = claim.incident
    store.add(Evidence(
        evidence_id="ev-form-incident-date", source_type="form",
        source_ref=f"{ref}/incident/date",
        claim=f"La date du sinistre declaree est le {inc.date.isoformat()}.",
        confidence=1.0, attributes={"incident_date": inc.date.isoformat()}))
    store.add(Evidence(
        evidence_id="ev-form-incident-type", source_type="form",
        source_ref=f"{ref}/incident/type",
        claim=f"Le type d'evenement declare est '{inc.type}'.",
        confidence=1.0, attributes={"incident_type": inc.type}))
    zone, sev = main_zone(inc.description), severity_in(inc.description)
    store.add(Evidence(
        evidence_id="ev-form-description", source_type="form",
        source_ref=f"{ref}/incident/description",
        claim=f"Description declaree : \"{inc.description}\" "
              f"(zone deduite : {zone or 'non precisee'}, gravite deduite : {sev or 'non precisee'}).",
        confidence=0.8 if (zone or sev) else 0.6,
        attributes={"description": inc.description, "declared_zone": zone, "declared_severity": sev}))
    store.add(Evidence(
        evidence_id="ev-form-declared-amount", source_type="form",
        source_ref=f"{ref}/estimated_amount_eur",
        claim=f"Le montant declare par l'assure est de {claim.declared_amount_eur:g} EUR.",
        confidence=1.0, attributes={"declared_amount_eur": claim.declared_amount_eur}))
    n_img = sum(a.kind == "image" for a in claim.attachments)
    n_doc = sum(a.kind == "document" for a in claim.attachments)
    store.add(Evidence(
        evidence_id="ev-form-attachments", source_type="form",
        source_ref=f"{ref}/attachments",
        claim=f"Le dossier declare {n_img} image(s) et {n_doc} document(s).",
        confidence=1.0, attributes={"declared_images": n_img, "declared_documents": n_doc}))

    if policy is None:
        return ["policy_not_found"]
    pol_ref = f"policies.json#{policy.policy_id}"
    period_known = policy.effective_from is not None and policy.effective_to is not None
    store.add(Evidence(
        evidence_id="ev-policy-period", source_type="contract", source_ref=pol_ref,
        claim=(f"La police {policy.policy_id} est en vigueur du {policy.effective_from} au {policy.effective_to}."
               if period_known else f"La periode de validite de la police {policy.policy_id} n'est pas fournie."),
        confidence=1.0 if period_known else 0.5,
        attributes={"effective_from": policy.effective_from and policy.effective_from.isoformat(),
                    "effective_to": policy.effective_to and policy.effective_to.isoformat()}))
    store.add(Evidence(
        evidence_id="ev-policy-coverage", source_type="contract", source_ref=pol_ref,
        claim=f"Garanties souscrites : {', '.join(policy.coverage) or 'aucune'}.",
        confidence=1.0, attributes={"coverage": policy.coverage}))
    store.add(Evidence(
        evidence_id="ev-policy-deductible", source_type="contract", source_ref=pol_ref,
        claim=f"La franchise de la police est de {policy.deductible_eur:g} EUR.",
        confidence=1.0, attributes={"deductible_eur": policy.deductible_eur}))
    return []
