"""Contract reasoner: section-aware retrieval over the policy wording + clause
applicability, written back into the EvidenceStore.

* Chunking: one chunk per ``## Clause C-xx - Title`` section (never split a
  clause, so negations and conditions stay attached to their subject).
* Retrieval: BM25 (``rank_bm25``) with the clause title counted twice (field
  boost). Each topic query must clear a minimum score, otherwise nothing is
  cited for that topic.
* Applicability: decided by code from the EvidenceStore facts. The reasoner
  never reads the raw claim pieces.

Every retrieved clause becomes an evidence ``ev-contract-c-xx`` so the arbiter
can only cite clauses that were actually retrieved and stored.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from rank_bm25 import BM25Okapi

from .models import Evidence, EvidenceStore
from .text_rules import fold

CLAUSE_RE = re.compile(r"^##\s*Clause\s+(C-\d+)\s*[-–]\s*(.+)$", re.M)
TOKEN_RE = re.compile(r"[a-z0-9]+")
STOPWORDS = {"the", "a", "an", "is", "are", "of", "to", "and", "or", "in", "when", "by", "be", "it",
             "its", "on", "for", "from", "with", "this", "that", "not", "itself"}
MIN_SCORE = 0.5

# incident type (claim form) -> coverage code (policies.json)
TYPE_TO_COVERAGE = {"collision": "collision_damage", "theft": "theft", "glass": "glass",
                    "glass_breakage": "glass"}

TOPIC_QUERIES = {
    "period": "incident occurs between the policy effective dates",
    "evidence": "missing evidence description of the incident reasonable evidence of the damage human review",
    "fraud": "material contradictions declared date damage description repair estimate fraud review",
    "deductible": "covered claim accepted deductible subtracted eligible repair amount",
}


def tokens(text: str) -> list[str]:
    return [t for t in TOKEN_RE.findall(fold(text).replace("-", " ")) if t not in STOPWORDS]


@dataclass(frozen=True)
class Clause:
    clause_id: str
    title: str
    text: str


class ContractIndex:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        content = self.path.read_text(encoding="utf-8")
        matches = list(CLAUSE_RE.finditer(content))
        if not matches:
            raise ValueError(f"no '## Clause C-xx' section found in {self.path}")
        self.clauses: list[Clause] = []
        for i, m in enumerate(matches):
            end = matches[i + 1].start() if i + 1 < len(matches) else len(content)
            body = content[m.end():end].strip()
            self.clauses.append(Clause(m.group(1), m.group(2).strip(), body))
        self.by_id = {c.clause_id: c for c in self.clauses}
        corpus = [tokens(c.title) * 2 + tokens(c.text) for c in self.clauses]
        self._bm25 = BM25Okapi(corpus)

    def retrieve(self, query: str, k: int = 3) -> list[tuple[Clause, float]]:
        scores = self._bm25.get_scores(tokens(query))
        ranked = sorted(zip(self.clauses, scores), key=lambda x: -x[1])
        return [(c, float(s)) for c, s in ranked[:k] if s >= MIN_SCORE]

    def exists(self, clause_id: str) -> bool:
        return clause_id in self.by_id


def clause_evidence_id(clause_id: str) -> str:
    return "ev-contract-" + clause_id.lower()


def _store_clause(store: EvidenceStore, clause: Clause, topic: str, score: float, contract_name: str) -> None:
    ev_id = clause_evidence_id(clause.clause_id)
    existing = store.get(ev_id)
    if existing:
        existing.attributes.setdefault("topics", []).append(topic)
        return
    store.add(Evidence(
        evidence_id=ev_id, source_type="contract", source_ref=f"{contract_name}#{clause.clause_id}",
        claim=f"Clause {clause.clause_id} ({clause.title}) : {clause.text}",
        confidence=1.0,
        attributes={"clause_id": clause.clause_id, "topics": [topic], "retrieval_score": round(score, 3)}))


def _attr(store: EvidenceStore, key: str):
    evs = store.by_attr(key)
    return evs[0].attributes[key] if evs else None


def run(store: EvidenceStore, index: ContractIndex) -> None:
    """Retrieve clauses for each topic and write the coverage finding."""
    name = index.path.name
    for topic, query in TOPIC_QUERIES.items():
        hits = index.retrieve(query, k=1)
        if hits:
            _store_clause(store, hits[0][0], topic, hits[0][1], name)

    incident_type = _attr(store, "incident_type") or ""
    coverage = _attr(store, "coverage")
    type_words = tokens(incident_type)
    event_clause: Clause | None = None
    if type_words:
        # The event clause must mention every word of the incident type.
        for clause, score in index.retrieve(" ".join(type_words) + " damage", k=len(index.clauses)):
            body = set(tokens(clause.title + " " + clause.text))
            if all(w in body for w in type_words):
                event_clause = clause
                _store_clause(store, clause, "event", score, name)
                break

    stance = None
    if event_clause is not None:
        t = fold(event_clause.text)
        stance = "excluded" if re.search(r"\b(excluded|exclu|exclue|not covered)\b", t) else (
            "covered" if re.search(r"\b(covered|couvert)\b", t) else None)

    expected_cov = TYPE_TO_COVERAGE.get(fold(incident_type))
    if coverage is None:
        basis = "unknown"
    elif stance == "excluded":
        basis = "excluded_event"
    elif expected_cov is None:
        basis = "unknown"  # incident type outside the known guarantees
    elif expected_cov not in coverage:
        basis = "not_in_policy"
    elif stance == "covered":
        basis = "covered_event"
    else:  # guarantee subscribed but no contract wording found: no basis to cite
        basis = "unknown"

    inc_date, start, end = _attr(store, "incident_date"), _attr(store, "effective_from"), _attr(store, "effective_to")
    period_ok = None
    if inc_date and start and end:
        period_ok = date.fromisoformat(start) <= date.fromisoformat(inc_date) <= date.fromisoformat(end)

    store.add(Evidence(
        evidence_id="ev-contract-coverage-finding", source_type="contract",
        source_ref=f"{name}#reasoner",
        claim=(f"Evenement '{incident_type}' : "
               + {"covered_event": f"garanti par la clause {event_clause.clause_id if event_clause else '?'} "
                                   f"et la garantie {expected_cov} de la police",
                  "excluded_event": f"exclu par la clause {event_clause.clause_id if event_clause else '?'}",
                  "not_in_policy": f"la garantie {expected_cov} n'est pas souscrite",
                  "unknown": "aucune clause ni garantie identifiee"}[basis]
               + {True: " ; date dans la periode de validite.", False: " ; date HORS periode de validite.",
                  None: " ; periode de validite non verifiable."}[period_ok]),
        confidence=0.95 if basis != "unknown" else 0.4,
        attributes={"coverage_basis": basis, "period_ok": period_ok,
                    "event_clause": event_clause.clause_id if event_clause else None,
                    "required_coverage": expected_cov}))
