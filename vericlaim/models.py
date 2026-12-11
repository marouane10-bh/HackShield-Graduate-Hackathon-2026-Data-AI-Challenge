"""Typed data structures shared by every stage of the pipeline.

The EvidenceStore mirrors ``contracts/evidence-store.schema.json`` exactly; the
extra pipeline metadata (agent states, retrieved clauses) lives in separate
models so the store itself stays schema-valid.
"""
from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


# --------------------------------------------------------------------------- input
class Incident(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date: date
    type: str = Field(min_length=1)
    description: str = Field(min_length=1)
    location: str | None = None


class Attachment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["image", "document", "unknown"]
    path: str  # resolved absolute path (may not exist: checked by agents)
    declared_ref: str  # path exactly as written in the claim file


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy_id: str
    product: str | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    coverage: list[str]
    deductible_eur: float = Field(ge=0)


class Claim(BaseModel):
    """Normalised claim, whatever the input file layout was."""

    model_config = ConfigDict(extra="forbid")

    claim_id: str = Field(pattern=r"^[A-Z0-9-]+$")
    policy_id: str
    incident: Incident
    declared_amount_eur: float = Field(gt=0)
    attachments: list[Attachment]
    reported_by: str | None = None
    source_file: str


# ----------------------------------------------------------------- evidence store
SourceType = Literal["form", "image", "pdf", "audio", "contract"]


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str = Field(pattern=r"^ev-[a-z0-9-]+$")
    source_type: SourceType
    source_ref: str
    claim: str
    confidence: float = Field(ge=0, le=1)
    attributes: dict[str, Any] = Field(default_factory=dict)


class Fraud(BaseModel):
    model_config = ConfigDict(extra="forbid")

    score: float = Field(ge=0, le=1)
    signals: list[str]


class Consistency(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["consistent", "ambiguous", "inconsistent"]
    issues: list[str]


class EvidenceStore(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_id: str
    domain: Literal["auto"] = "auto"
    evidences: list[Evidence] = Field(default_factory=list)
    fraud: Fraud = Fraud(score=0.0, signals=[])
    consistency: Consistency = Consistency(status="consistent", issues=[])

    def add(self, ev: Evidence) -> Evidence:
        if any(e.evidence_id == ev.evidence_id for e in self.evidences):
            raise ValueError(f"duplicate evidence_id {ev.evidence_id}")
        self.evidences.append(ev)
        return ev

    def get(self, evidence_id: str) -> Evidence | None:
        return next((e for e in self.evidences if e.evidence_id == evidence_id), None)

    def by_attr(self, key: str) -> list[Evidence]:
        return [e for e in self.evidences if key in e.attributes]

    def ids(self) -> set[str]:
        return {e.evidence_id for e in self.evidences}


# ----------------------------------------------------------------- pipeline state
class ErrorState(str, Enum):
    """Error states from ARCHITECTURE.md (plus ``ok``)."""

    OK = "ok"
    INVALID_INPUT = "invalid_input"
    LOW_QUALITY = "low_quality"
    EXTRACTION_FAILED = "extraction_failed"
    CITATION_INVALID = "citation_invalid"
    NEEDS_HUMAN_REVIEW = "needs_human_review"


class AgentRun(BaseModel):
    agent: str
    target: str
    state: ErrorState
    detail: str = ""
    duration_ms: float = 0.0


class ContractFinding(BaseModel):
    """Output of the contract reasoner: which clauses apply and why."""

    coverage_basis: Literal["covered_event", "excluded_event", "not_in_policy", "unknown"]
    period_ok: bool | None
    clause_ids: list[str]


# ---------------------------------------------------------------------- decision
DecisionValue = Literal["covered", "not_covered", "undetermined"]
RouteValue = Literal["automatic", "human_review", "fraud_review"]
RiskLevel = Literal["low", "medium", "high", "unknown"]


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_id: str
    decision: DecisionValue
    route: RouteValue
    fraud_score: float | None = Field(default=None, ge=0, le=1)
    fraud_risk: RiskLevel
    fraud_signals: list[str]
    eligible_amount_eur: float | None = None
    citations: list[str]
    confidence: float = Field(ge=0, le=1)
    needs_human_review: bool
    explanation: str
    state: ErrorState = ErrorState.OK
