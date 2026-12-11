"""Record a failed piece in the EvidenceStore.

The arbiter only reads the EvidenceStore, so a missing or unusable piece must
be written there explicitly; otherwise the arbiter could not tell "no damage"
from "no usable image".
"""
from __future__ import annotations

from ..models import ErrorState, Evidence, EvidenceStore

_LABEL = {
    ErrorState.INVALID_INPUT: "declare(e) mais introuvable",
    ErrorState.LOW_QUALITY: "inutilisable (qualite insuffisante)",
    ErrorState.EXTRACTION_FAILED: "extraction en echec ou partielle",
}


def record(store: EvidenceStore, source_type: str, stem: str, ref: str, state: ErrorState, detail: str) -> str:
    ev_id = f"ev-{'image' if source_type == 'image' else 'pdf'}-{stem}-unusable"
    n = 2
    while store.get(ev_id):
        ev_id = f"ev-{'image' if source_type == 'image' else 'pdf'}-{stem}-unusable-{n}"
        n += 1
    store.add(Evidence(
        evidence_id=ev_id, source_type=source_type, source_ref=ref,
        claim=f"La piece {ref} est {_LABEL[state]} : {detail}.",
        confidence=1.0,
        attributes={"unusable": True, "state": state.value, "reason": detail}))
    return ev_id
