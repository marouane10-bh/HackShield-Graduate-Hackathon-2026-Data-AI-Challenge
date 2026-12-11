"""Image agent: damage assessment on the claim photos.

Every image is rasterised (SVG via CairoSVG, PNG/JPEG via Pillow) and analysed
on its pixels, never on its file metadata or SVG text.

Default detector: ``red-marker-v1``. The synthetic kit marks damage with a red
overlay, so the detector segments strongly red pixels and measures their area
and position. This is an honest stand-in for the synthetic data only: it is NOT
a damage model for real photos. A trained detector (e.g. on VehiDE) can be
plugged in through :class:`DamageDetector` without touching the pipeline.

The camera view (side/front/rear) cannot be read from these pixels with this
detector; it is taken from the file name and flagged ``view_source=filename``
with a reduced confidence.
"""
from __future__ import annotations

import io
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np
from PIL import Image, UnidentifiedImageError

from ..models import AgentRun, Claim, ErrorState, Evidence, EvidenceStore
from ..text_rules import fold, slug
from .failures import record

RASTER_WIDTH = 600
MIN_SIDE_PX = 64
MIN_STD = 4.0  # an almost uniform image carries no information
# Damage area thresholds (fraction of the image). Calibrated by hand on the
# three synthetic SVGs of data/sample-claim; documented as a limit.
SEVERITY_THRESHOLDS = ((0.001, "none"), (0.015, "minor"), (0.06, "moderate"))


class LowQuality(Exception):
    pass


@dataclass
class DamageResult:
    damage_detected: bool
    damage_ratio: float
    severity: str
    centroid_x: float | None
    bbox: tuple[int, int, int, int] | None
    detector: str


class DamageDetector(Protocol):
    name: str

    def detect(self, rgb: np.ndarray) -> DamageResult: ...


class RedMarkerDetector:
    name = "red-marker-v1"

    def detect(self, rgb: np.ndarray) -> DamageResult:
        r, g, b = (rgb[..., i].astype(int) for i in range(3))
        mask = (r > 140) & (r - g > 60) & (r - b > 60)
        ratio = float(mask.mean())
        severity = "severe"
        for limit, label in SEVERITY_THRESHOLDS:
            if ratio < limit:
                severity = label
                break
        if severity == "none":
            return DamageResult(False, ratio, "none", None, None, self.name)
        ys, xs = np.nonzero(mask)
        bbox = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))
        return DamageResult(True, ratio, severity, float(xs.mean() / rgb.shape[1]), bbox, self.name)


def load_rgb(path: Path) -> np.ndarray:
    """Rasterise an image to an RGB array or raise :class:`LowQuality`."""
    if not path.exists():
        raise FileNotFoundError(path)
    try:
        if path.suffix.lower() == ".svg":
            import cairosvg  # imported lazily: needs the system cairo library

            png = cairosvg.svg2png(url=str(path), output_width=RASTER_WIDTH)
            img = Image.open(io.BytesIO(png))
        else:
            img = Image.open(path)
            img.load()
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
        raise LowQuality(f"undecodable image: {type(exc).__name__}") from exc
    except Exception as exc:  # cairosvg raises its own parse errors
        raise LowQuality(f"undecodable image: {type(exc).__name__}") from exc
    if min(img.size) < MIN_SIDE_PX:
        raise LowQuality(f"image too small: {img.size}")
    img = img.convert("RGB")
    if img.width != RASTER_WIDTH:
        img = img.resize((RASTER_WIDTH, max(1, round(img.height * RASTER_WIDTH / img.width))))
    arr = np.asarray(img)
    if float(arr.std()) < MIN_STD:
        raise LowQuality("almost uniform image (blank or overexposed)")
    return arr


def view_from_name(path: Path) -> str | None:
    name = fold(path.stem)
    for view, kws in (("front", ("front", "avant", "bumper")), ("rear", ("rear", "arriere", "back")),
                      ("side", ("side", "lateral", "left", "right", "gauche", "droit"))):
        if any(k in name for k in kws):
            return view
    return None


def run(claim: Claim, store: EvidenceStore, detector: DamageDetector | None = None) -> list[AgentRun]:
    detector = detector or RedMarkerDetector()
    runs: list[AgentRun] = []
    for att in (a for a in claim.attachments if a.kind == "image"):
        t0 = time.perf_counter()
        path = Path(att.path)
        stem = slug(path.stem)
        try:
            rgb = load_rgb(path)
            res = detector.detect(rgb)
        except FileNotFoundError:
            record(store, "image", stem, att.declared_ref, ErrorState.INVALID_INPUT, "fichier absent")
            runs.append(AgentRun(agent="image", target=att.declared_ref, state=ErrorState.INVALID_INPUT,
                                 detail="file declared but not found",
                                 duration_ms=(time.perf_counter() - t0) * 1e3))
            continue
        except LowQuality as exc:
            record(store, "image", stem, att.declared_ref, ErrorState.LOW_QUALITY, str(exc))
            runs.append(AgentRun(agent="image", target=att.declared_ref, state=ErrorState.LOW_QUALITY,
                                 detail=str(exc), duration_ms=(time.perf_counter() - t0) * 1e3))
            continue
        view = view_from_name(path)
        base_id = f"ev-image-{stem}-{'damage' if res.damage_detected else 'clear'}"
        ev_id, n = base_id, 2
        while store.get(ev_id):
            ev_id, n = f"{base_id}-{n}", n + 1
        if res.damage_detected:
            text = (f"L'image {path.name} montre une zone endommagee ({res.severity}, "
                    f"{res.damage_ratio:.1%} de l'image) sur la vue {view or 'inconnue'}.")
            conf = 0.9 if res.damage_ratio >= 2 * SEVERITY_THRESHOLDS[0][0] else 0.7
        else:
            text = f"L'image {path.name} ne montre pas de dommage notable (vue {view or 'inconnue'})."
            conf = 0.85
        if view is None:
            conf -= 0.1
        store.add(Evidence(
            evidence_id=ev_id, source_type="image", source_ref=att.declared_ref, claim=text,
            confidence=round(conf, 2),
            attributes={"damage_detected": res.damage_detected, "severity": res.severity,
                        "damage_ratio": round(res.damage_ratio, 4), "view": view,
                        "view_source": "filename" if view else None,
                        "centroid_x": None if res.centroid_x is None else round(res.centroid_x, 3),
                        "bbox": res.bbox, "detector": res.detector}))
        runs.append(AgentRun(agent="image", target=att.declared_ref, state=ErrorState.OK,
                             detail=f"{res.severity} ({res.damage_ratio:.2%})",
                             duration_ms=(time.perf_counter() - t0) * 1e3))
    return runs
