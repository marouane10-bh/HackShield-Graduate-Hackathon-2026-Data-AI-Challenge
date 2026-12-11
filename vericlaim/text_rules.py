"""Small, explicit vocabularies used to turn free text into comparable facts.

They are deliberately visible and short: every mapping is a reviewable rule,
not a learned behaviour. FR and EN terms are both accepted.
"""
from __future__ import annotations

import re
import unicodedata


def fold(text: str) -> str:
    """Lower-case and strip accents (``portière`` -> ``portiere``)."""
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower()


# vehicle area -> keywords. Order matters only for readability.
ZONE_KEYWORDS: dict[str, tuple[str, ...]] = {
    # "left/right/gauche/droit" only locate a part ("phare avant droit"), they are not side panels
    "side": ("lateral", "side", "portiere", "door", "aile", "fender", "parking"),
    "front": ("front", "avant", "pare-chocs avant", "bumper", "capot", "hood"),
    "rear": ("rear", "arriere", "coffre", "trunk", "back"),
    "engine": ("engine", "moteur", "mechanical", "mecanique", "boite", "gearbox"),
}

# "aile avant gauche" is a side panel even though it contains "avant":
# side terms win over front/rear when both appear.
_ZONE_PRIORITY = ("engine", "side", "front", "rear")

SEVERITY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "severe": ("major", "severe", "heavy", "important", "lourd", "grave", "total"),
    "minor": ("low speed", "minor", "light", "scratch", "leger", "rayure", "faible vitesse"),
}


def zones_in(text: str) -> set[str]:
    t = fold(text)
    found = {z for z, kws in ZONE_KEYWORDS.items() if any(re.search(rf"\b{re.escape(k)}\b", t) for k in kws)}
    return found


def main_zone(text: str) -> str | None:
    found = zones_in(text)
    for z in _ZONE_PRIORITY:
        if z in found:
            return z
    return None


def severity_in(text: str) -> str | None:
    t = fold(text)
    for level, kws in SEVERITY_KEYWORDS.items():
        if any(k in t for k in kws):
            return level
    return None


def slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", fold(text)).strip("-")
    return s or "x"
