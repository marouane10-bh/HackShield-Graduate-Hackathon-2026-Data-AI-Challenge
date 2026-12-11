"""Synthetic perturbation bench (EVALUATOR_GUIDE.md: "supprimer une piece,
modifier une date ou fournir un fichier illisible").

Each perturbation copies a development case, alters it in a temporary folder
and states the behaviour expected from the contract before running it.
"""
from __future__ import annotations

import copy
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import arbiter as arbiter_mod
from .loader import RawCase
from .models import Decision, EvidenceStore


@dataclass
class Perturbation:
    name: str
    base: str  # claim_id of the development case
    description: str
    expected: dict
    mutate: Callable[[dict, Path], None] = lambda raw, tmp: None
    arbiter: Callable[[EvidenceStore], Decision] | None = None
    tags: list[str] = field(default_factory=list)


def _replace_attachment(raw: dict, tmp: Path, suffix: str, content: bytes, name: str) -> None:
    target = tmp / name
    target.write_bytes(content)
    raw["attachments"] = [str(target) if a.endswith(suffix) else a for a in raw["attachments"]]


def _drop(suffix: str):
    def f(raw: dict, tmp: Path) -> None:
        raw["attachments"] = [a for a in raw["attachments"] if not a.endswith(suffix)]
    return f


def _set(path: tuple[str, ...], value):
    def f(raw: dict, tmp: Path) -> None:
        node = raw
        for k in path[:-1]:
            node = node[k]
        node[path[-1]] = value
    return f


def _delete_field(raw: dict, tmp: Path) -> None:
    del raw["incident"]["date"]


def _add_unsupported(raw: dict, tmp: Path) -> None:
    (tmp / "dashcam.exe").write_bytes(b"MZ")
    raw["attachments"].append(str(tmp / "dashcam.exe"))


def _invented_citations(store: EvidenceStore) -> Decision:
    d = arbiter_mod.decide(store)
    return d.model_copy(update={"citations": d.citations + ["ev-invented-proof", "C-09"],
                                "explanation": d.explanation + " Voir aussi ev-invented-proof."})


class _Flaky:
    """Invents a citation on the first call only (tests the regeneration loop)."""

    def __init__(self):
        self.calls = 0

    def __call__(self, store: EvidenceStore) -> Decision:
        self.calls += 1
        return _invented_citations(store) if self.calls == 1 else arbiter_mod.decide(store)


def _peeking(store: EvidenceStore) -> Decision:
    # A non-blind arbiter that tries to re-read the raw estimate.
    Path(__file__).resolve().parent.parent.joinpath("data/sample-claim/repair-estimate.txt").read_text()
    return arbiter_mod.decide(store)


GARBAGE = bytes(range(256)) * 4
BLANK_SVG = b'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="500"><rect width="800" height="500" fill="#777"/></svg>'

R = dict  # readability
PERTURBATIONS: list[Perturbation] = [
    Perturbation("drop_estimate", "CLM-SYN-001", "devis retire du dossier",
                 R(decision="undetermined", route="human_review", required_citations=["C-03"]), _drop(".txt")),
    Perturbation("drop_image", "CLM-SYN-001", "photo retiree du dossier",
                 R(decision="undetermined", route="human_review", required_citations=["C-03"]), _drop(".svg")),
    Perturbation("missing_file", "CLM-SYN-001", "piece declaree mais absente du disque",
                 R(decision="undetermined", route="human_review", required_citations=["C-03"]),
                 _set(("attachments",), ["../sample-claim/damage-left-side.svg", "../sample-claim/lost-estimate.txt"])),
    Perturbation("corrupt_image", "CLM-SYN-001", "photo corrompue (octets aleatoires)",
                 R(decision="undetermined", route="human_review", required_citations=["C-03"]),
                 lambda raw, tmp: _replace_attachment(raw, tmp, ".svg", GARBAGE, "corrupt.svg")),
    Perturbation("blank_image", "CLM-SYN-001", "photo uniforme (surexposee)",
                 R(decision="undetermined", route="human_review", required_citations=["C-03"]),
                 lambda raw, tmp: _replace_attachment(raw, tmp, ".svg", BLANK_SVG, "blank.svg")),
    Perturbation("unreadable_estimate", "CLM-SYN-001", "devis illisible (binaire)",
                 R(decision="undetermined", route="human_review", required_citations=["C-03"]),
                 lambda raw, tmp: _replace_attachment(raw, tmp, ".txt", GARBAGE, "estimate.pdf")),
    Perturbation("date_out_of_period", "CLM-SYN-001", "date du sinistre deplacee apres la fin de police",
                 R(decision="not_covered", route="automatic", required_citations=["C-01"]),
                 _set(("incident", "date"), "2027-01-15")),
    Perturbation("date_after_estimate", "CLM-SYN-001", "date du sinistre posterieure au devis",
                 R(decision="undetermined", route="fraud_review", required_citations=["C-01", "C-04"]),
                 _set(("incident", "date"), "2026-11-20")),
    Perturbation("inflated_amount", "CLM-SYN-001", "montant declare gonfle a 5000 EUR",
                 R(decision="undetermined", route="fraud_review", required_citations=["C-01", "C-04"]),
                 _set(("estimated_amount_eur",), 5000)),
    Perturbation("missing_field", "CLM-SYN-001", "date du sinistre supprimee du formulaire",
                 R(decision="undetermined", route="human_review", required_citations=[], state="invalid_input"),
                 _delete_field),
    Perturbation("unsupported_type", "CLM-SYN-001", "piece jointe .exe",
                 R(decision="undetermined", route="human_review", required_citations=[], state="invalid_input"),
                 _add_unsupported),
    Perturbation("unknown_policy", "CLM-SYN-001", "numero de police inconnu",
                 R(decision="undetermined", route="human_review", required_citations=[]),
                 _set(("policy_id",), "POL-DOES-NOT-EXIST")),
    Perturbation("exclusion_without_estimate", "CLM-SYN-004", "devis retire d'un dossier exclu",
                 R(decision="not_covered", route="automatic", required_citations=["C-02"]), _drop(".txt")),
    Perturbation("invented_citation", "CLM-SYN-001", "arbitre qui invente ev-invented-proof et C-09",
                 R(decision="undetermined", route="human_review", required_citations=[], state="citation_invalid"),
                 arbiter=_invented_citations, tags=["arbiter"]),
    Perturbation("flaky_arbiter", "CLM-SYN-001", "arbitre qui invente une citation au 1er essai seulement",
                 R(decision="covered", route="automatic", required_citations=["C-01", "C-05"]),
                 arbiter=None, tags=["arbiter", "flaky"]),
    Perturbation("peeking_arbiter", "CLM-SYN-001", "arbitre qui tente de lire une piece brute",
                 R(decision="undetermined", route="human_review", required_citations=[], state="citation_invalid"),
                 arbiter=_peeking, tags=["arbiter"]),
]


def build(p: Perturbation, dev_cases: dict[str, RawCase], tmp: Path) -> tuple[RawCase, Callable | None]:
    base = dev_cases[p.base]
    raw = copy.deepcopy(base.raw)
    # make relative attachments absolute so the case can live in tmp
    raw["attachments"] = [str((base.base_dir / a).resolve()) if not Path(a).is_absolute() else a
                          for a in raw.get("attachments", [])]
    p.mutate(raw, tmp)
    raw["attachments"] = [str((base.base_dir / a).resolve()) if not Path(a).is_absolute() else a
                          for a in raw["attachments"]]
    raw["claim_id"] = f"{p.base}-P-{p.name.upper().replace('_', '-')}"
    arb = _Flaky() if "flaky" in p.tags else p.arbiter
    return RawCase(raw=raw, base_dir=tmp, policies=base.policies, source_file=f"perturbation:{p.name}"), arb


def cleanup(tmp: Path) -> None:
    shutil.rmtree(tmp, ignore_errors=True)
