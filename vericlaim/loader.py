"""Load and validate incoming claim files.

Two layouts are accepted:

* ``data/synthetic-dataset``: ``claims.json`` (list) + ``policies.json`` (list);
* ``data/sample-claim``: a single ``claim.json`` with the policy embedded.

Anything that cannot be turned into a :class:`Claim` raises :class:`InvalidInput`,
which the orchestrator turns into the ``invalid_input`` state.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from .models import Attachment, Claim, Incident, Policy

REPO_ROOT = Path(__file__).resolve().parent.parent
IMAGE_EXT = {".svg", ".png", ".jpg", ".jpeg", ".webp"}
DOCUMENT_EXT = {".txt", ".pdf"}

# Labels found in claim files -> coverage codes used by policies.json.
COVERAGE_ALIASES = {
    "dommages collision": "collision_damage",
    "collision": "collision_damage",
    "collision_damage": "collision_damage",
}


class InvalidInput(Exception):
    """The claim file is incomplete, malformed or uses an unsupported type."""


@dataclass
class RawCase:
    raw: dict[str, Any]
    base_dir: Path
    policies: dict[str, dict[str, Any]] = field(default_factory=dict)
    source_file: str = ""

    @property
    def claim_id(self) -> str:
        return str(self.raw.get("claim_id", "UNKNOWN"))


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvalidInput(f"cannot read {path.name}: {exc}") from exc


def load_cases(path: str | Path) -> list[RawCase]:
    """Return the raw cases found at ``path`` (directory or claims file)."""
    p = Path(path).resolve()
    if p.is_dir():
        if (p / "claims.json").exists():
            claims_file = p / "claims.json"
        elif (p / "claim.json").exists():
            claims_file = p / "claim.json"
        else:
            raise InvalidInput(f"no claims.json or claim.json in {p}")
    else:
        claims_file = p
    data = _read_json(claims_file)
    base = claims_file.parent
    policies: dict[str, dict[str, Any]] = {}
    if (base / "policies.json").exists():
        for pol in _read_json(base / "policies.json"):
            policies[pol["policy_id"]] = pol
    items = data if isinstance(data, list) else [data]
    return [RawCase(raw=item, base_dir=base, policies=policies, source_file=str(claims_file))
            for item in items]


def _attachment(ref: Any, base: Path) -> Attachment:
    if isinstance(ref, dict):
        ref_path = ref.get("path")
    else:
        ref_path = ref
    if not isinstance(ref_path, str) or not ref_path:
        raise InvalidInput(f"attachment without a path: {ref!r}")
    ext = Path(ref_path).suffix.lower()
    kind = "image" if ext in IMAGE_EXT else "document" if ext in DOCUMENT_EXT else "unknown"
    resolved = (base / ref_path).resolve()
    shown = ref_path
    if Path(ref_path).is_absolute():  # never leak local absolute paths into outputs
        try:
            shown = str(resolved.relative_to(REPO_ROOT))
        except ValueError:
            shown = f"<tmp>/{resolved.name}"
    return Attachment(kind=kind, path=str(resolved), declared_ref=shown)


def normalize(case: RawCase) -> tuple[Claim, Policy | None]:
    """Validate a raw case. Returns the claim and its policy (None if not found)."""
    raw = case.raw
    if not isinstance(raw, dict):
        raise InvalidInput("claim is not a JSON object")
    try:
        inc = raw["incident"]
        amount = raw.get("estimated_amount_eur", inc.get("estimated_amount_eur"))
        embedded = raw.get("policy")
        policy_id = raw.get("policy_id") or (embedded or {}).get("policy_id")
        if amount is None:
            raise InvalidInput("missing estimated_amount_eur")
        if not policy_id:
            raise InvalidInput("missing policy_id")
        attachments = [_attachment(a, case.base_dir) for a in raw.get("attachments", [])]
        unsupported = [a.declared_ref for a in attachments if a.kind == "unknown"]
        if unsupported:
            raise InvalidInput(f"unsupported attachment type: {', '.join(unsupported)}")
        claim = Claim(
            claim_id=raw["claim_id"],
            policy_id=policy_id,
            incident=Incident(
                date=inc["date"],
                type=inc.get("type", "collision" if embedded else ""),
                description=inc.get("description", ""),
                location=inc.get("location"),
            ),
            declared_amount_eur=amount,
            attachments=attachments,
            reported_by=raw.get("reported_by"),
            source_file=case.source_file,
        )
    except KeyError as exc:
        raise InvalidInput(f"missing field {exc}") from exc
    except ValidationError as exc:
        first = exc.errors()[0]
        loc = ".".join(str(x) for x in first["loc"])
        raise InvalidInput(f"invalid field {loc}: {first['msg']}") from exc

    policy: Policy | None = None
    pol_raw = case.policies.get(policy_id)
    if pol_raw is None and embedded:
        cov = embedded.get("coverage", [])
        cov = [cov] if isinstance(cov, str) else cov
        pol_raw = {
            "policy_id": policy_id,
            "coverage": [COVERAGE_ALIASES.get(c.lower(), c) for c in cov],
            "deductible_eur": embedded.get("deductible_eur", 0),
            "effective_from": embedded.get("effective_from"),
            "effective_to": embedded.get("effective_to"),
        }
    if pol_raw is not None:
        try:
            policy = Policy(**pol_raw)
        except ValidationError as exc:
            raise InvalidInput(f"invalid policy {policy_id}: {exc.errors()[0]['msg']}") from exc
    return claim, policy
