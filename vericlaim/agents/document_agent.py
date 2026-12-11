"""Document agent: reads repair estimates (``.txt`` or text-based ``.pdf``).

Field extraction is rule-based (regular expressions over the extracted text).
A document with no readable text is ``extraction_failed``; a document whose
amount cannot be found is a partial extraction, also ``extraction_failed``,
because the amount is mandatory for the decision.
"""
from __future__ import annotations

import re
import time
from pathlib import Path

from ..models import AgentRun, Claim, ErrorState, Evidence, EvidenceStore
from ..text_rules import fold, main_zone, slug
from .failures import record

AMOUNT_RE = re.compile(r"(?:montant total|total amount|total)[^:\n]*:\s*([\d][\d\s.,]*)\s*(?:eur|€)", re.I)
DATE_RE = re.compile(r"(?:date du devis|estimate date|date)\s*:\s*(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})", re.I)
REF_RE = re.compile(r"(?:reference|ref\.?)\s*:\s*(\S+)", re.I)
ZONE_RE = re.compile(r"(?:zone|area)\s*:\s*(.+)", re.I)
ESTIMATE_MARKERS = ("devis", "estimate", "quote")


def read_text(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader

        return "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def _amount(s: str) -> float:
    s = s.strip().replace(" ", "").replace(" ", "")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", ".")
    return float(s)


def _date(s: str) -> str:
    if "/" in s:
        d, m, y = s.split("/")
        return f"{y}-{m}-{d}"
    return s


def run(claim: Claim, store: EvidenceStore) -> list[AgentRun]:
    runs: list[AgentRun] = []
    for att in (a for a in claim.attachments if a.kind == "document"):
        t0 = time.perf_counter()
        path = Path(att.path)

        def done(state: ErrorState, detail: str) -> None:
            if state is not ErrorState.OK:
                record(store, "pdf", slug(path.stem), att.declared_ref, state, detail)
            runs.append(AgentRun(agent="document", target=att.declared_ref, state=state, detail=detail,
                                 duration_ms=(time.perf_counter() - t0) * 1e3))

        if not path.exists():
            done(ErrorState.INVALID_INPUT, "file declared but not found")
            continue
        try:
            text = read_text(path)
        except Exception as exc:  # corrupted PDF, permission...
            done(ErrorState.EXTRACTION_FAILED, f"unreadable document: {type(exc).__name__}")
            continue
        printable = sum(c.isprintable() or c.isspace() for c in text)
        if not text.strip() or printable / max(1, len(text)) < 0.9:
            done(ErrorState.EXTRACTION_FAILED, "no readable text")
            continue

        stem = slug(path.stem)
        folded = fold(text)
        is_estimate = any(m in folded for m in ESTIMATE_MARKERS)
        amount_m, date_m = AMOUNT_RE.search(text), DATE_RE.search(text)
        ref_m, zone_m = REF_RE.search(text), ZONE_RE.search(text)
        missing = [n for n, m in (("amount", amount_m), ("date", date_m), ("zone", zone_m)) if not m]
        doc_ref = ref_m.group(1) if ref_m else path.name

        store.add(Evidence(
            evidence_id=f"ev-pdf-{stem}-type", source_type="pdf", source_ref=att.declared_ref,
            claim=f"Le document {path.name} ({doc_ref}) est {'un devis de reparation' if is_estimate else 'un document non identifie'}.",
            confidence=0.95 if is_estimate else 0.5,
            attributes={"doc_type": "repair_estimate" if is_estimate else "unknown", "reference": doc_ref}))
        if amount_m:
            try:
                amount = _amount(amount_m.group(1))
            except ValueError:
                amount_m, amount = None, None
                missing.append("amount")
        if amount_m:
            store.add(Evidence(
                evidence_id=f"ev-pdf-{stem}-amount", source_type="pdf",
                source_ref=f"{att.declared_ref}#Montant total",
                claim=f"Le devis {doc_ref} indique un montant total de {amount:g} EUR.",
                confidence=0.97, attributes={"estimate_amount_eur": amount}))
        if date_m:
            d = _date(date_m.group(1))
            store.add(Evidence(
                evidence_id=f"ev-pdf-{stem}-date", source_type="pdf",
                source_ref=f"{att.declared_ref}#Date", claim=f"Le devis {doc_ref} est date du {d}.",
                confidence=0.97, attributes={"estimate_date": d}))
        if zone_m:
            zone_txt = zone_m.group(1).strip()
            store.add(Evidence(
                evidence_id=f"ev-pdf-{stem}-zone", source_type="pdf",
                source_ref=f"{att.declared_ref}#Zone",
                claim=f"Le devis {doc_ref} porte sur : {zone_txt} (zone : {main_zone(zone_txt) or 'inconnue'}).",
                confidence=0.9, attributes={"estimate_zone_text": zone_txt, "estimate_zone": main_zone(zone_txt)}))
        if "amount" in missing:
            done(ErrorState.EXTRACTION_FAILED, f"partial extraction, missing: {', '.join(sorted(set(missing)))}")
        else:
            done(ErrorState.OK, "fields: " + ", ".join(f for f in ("amount", "date", "zone") if f not in missing))
    return runs
