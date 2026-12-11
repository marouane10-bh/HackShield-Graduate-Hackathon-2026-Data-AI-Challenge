"""Generate the held-out pieces (SVG photos, text and PDF estimates).

Deterministic: re-running produces identical files. Everything is synthetic.
Usage: python scripts/make_heldout_assets.py
"""
from __future__ import annotations

from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "heldout" / "pieces"

CAR_SIDE = ('<path d="M170 460 L260 300 Q290 250 370 245 L790 245 Q875 250 935 325 L1030 460 Z" '
            'fill="#f7f8f9" stroke="#243746" stroke-width="12"/>'
            '<circle cx="340" cy="470" r="72" fill="#243746"/><circle cx="865" cy="470" r="72" fill="#243746"/>')
CAR_FRONT = ('<path d="M250 470 L305 260 Q330 205 390 180 L810 180 Q870 205 895 260 L950 470 Z" '
             'fill="#f9fbfa" stroke="#29443d" stroke-width="12"/>'
             '<path d="M270 430 Q600 490 930 430 L950 505 Q600 570 250 505 Z" fill="#8eb2a7" stroke="#29443d" stroke-width="10"/>')
CAR_REAR = ('<path d="M245 470 L300 250 Q320 195 385 175 L815 175 Q880 195 900 250 L955 470 Z" '
            'fill="#fbfaf7" stroke="#4b4033" stroke-width="12"/>'
            '<rect x="350" y="365" width="500" height="85" rx="18" fill="#c8a878" stroke="#4b4033" stroke-width="9"/>')
DAMAGE = '<path d="{d}" fill="#dc4b4b" fill-opacity=".72" stroke="#a82222" stroke-width="10" stroke-dasharray="18 12"/>'


def svg(body: str, bg: str = "#eef2f5") -> str:
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="700" viewBox="0 0 1200 700">'
            f'<rect width="1200" height="700" fill="{bg}"/><rect y="520" width="1200" height="180" fill="#cbd5dc"/>'
            f'{body}</svg>\n')


def pdf_with_text(lines: list[str]) -> bytes:
    """Minimal one-page PDF with Helvetica text (no external library)."""
    content = "BT /F1 14 Tf 60 780 Td 18 TL " + " ".join(
        f"({ln.replace('(', '[').replace(')', ']')}) Tj T*" for ln in lines) + " ET"
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        f"<< /Length {len(content)} >>\nstream\n{content}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    out = b"%PDF-1.4\n"
    offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{off:010d} 00000 n \n" for off in offsets).encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


def estimate(ref: str, zone: str, amount: str, day: str) -> str:
    return (f"DOCUMENT SYNTHETIQUE - DEVIS DE REPARATION\nReference: {ref}\nVehicule: modele fictif VC-02\n"
            f"Zone: {zone}\nMontant total TTC: {amount} EUR\nDate du devis: {day}\n")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    files = {
        "rear-damage.svg": svg(CAR_REAR + DAMAGE.format(d="M420 370 L640 370 L640 450 L420 450 Z"), "#f3f0e9"),
        "front-damage.svg": svg(CAR_FRONT + DAMAGE.format(d="M300 440 L520 440 L520 520 L300 520 Z"), "#edf4f1"),
        "side-door-damage.svg": svg(CAR_SIDE + DAMAGE.format(d="M640 280 L790 280 L790 400 L640 400 Z")),
        "side-scratch-small.svg": svg(CAR_SIDE + DAMAGE.format(d="M500 330 L560 330 L560 360 L500 360 Z")),
        "blank-photo.svg": '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="700">'
                           '<rect width="1200" height="700" fill="#808080"/></svg>\n',
        "corrupted-photo.svg": "<svg xmlns='http://www.w3.org/2000/svg'><path d='M0 0 L\x00\x01 garbage",
        "estimate-rear.txt": estimate("DEV-H01", "hayon et pare-chocs arriere", "1200", "2026-10-04"),
        "estimate-front.txt": estimate("DEV-H05", "pare-chocs avant et capot", "2100", "2026-09-15"),
        "estimate-side-door.txt": estimate("DEV-H08", "portiere arriere droite", "1650", "2026-10-21"),
        "estimate-side-small.txt": estimate("DEV-H09", "portiere avant droite", "2000", "2026-08-30"),
        "estimate-early.txt": estimate("DEV-H13", "pare-chocs arriere", "900", "2026-03-14"),
        "estimate-no-amount.txt": "DOCUMENT SYNTHETIQUE - DEVIS DE REPARATION\nReference: DEV-H16\n"
                                  "Zone: portiere avant gauche\nDate du devis: 2026-10-02\n",
    }
    for name, text in files.items():
        (OUT / name).write_text(text, encoding="utf-8")
    (OUT / "estimate-unreadable.pdf").write_bytes(bytes(range(256)) * 8)
    (OUT / "estimate-front.pdf").write_bytes(pdf_with_text([
        "DOCUMENT SYNTHETIQUE - DEVIS DE REPARATION", "Reference: DEV-H12", "Vehicule: modele fictif VC-03",
        "Zone: pare-chocs avant", "Montant total TTC: 1340 EUR", "Date du devis: 2026-11-03"]))
    (OUT / "photo-notes.docx").write_bytes(b"PK\x03\x04 not a real docx")
    write_truth()
    print(f"wrote {len(files) + 3} files and extraction-truth.json to {OUT}")


# Ground truth of what each piece actually contains (the values written above),
# used to measure field extraction. Kit pieces are described from their content.
def _doc(amount, date, zone, ref):
    return {"kind": "document", "estimate_amount_eur": amount, "estimate_date": date, "estimate_zone": zone,
            "reference": ref}


def _img(damaged, usable=True):
    return {"kind": "image", "usable": usable, "damage_detected": damaged if usable else None}


TRUTH = {
    "data/sample-claim/repair-estimate.txt": _doc(1850, "2026-11-18", "side", "DEV-001"),
    "data/sample-claim/damage-left-side.svg": _img(True),
    "data/sample-claim/damage-front-bumper.svg": _img(False),
    "data/sample-claim/damage-rear-view.svg": _img(False),
    "data/heldout/pieces/estimate-rear.txt": _doc(1200, "2026-10-04", "rear", "DEV-H01"),
    "data/heldout/pieces/estimate-front.txt": _doc(2100, "2026-09-15", "front", "DEV-H05"),
    "data/heldout/pieces/estimate-side-door.txt": _doc(1650, "2026-10-21", "side", "DEV-H08"),
    "data/heldout/pieces/estimate-side-small.txt": _doc(2000, "2026-08-30", "side", "DEV-H09"),
    "data/heldout/pieces/estimate-early.txt": _doc(900, "2026-03-14", "rear", "DEV-H13"),
    "data/heldout/pieces/estimate-no-amount.txt": _doc(None, "2026-10-02", "side", "DEV-H16"),
    "data/heldout/pieces/estimate-front.pdf": _doc(1340, "2026-11-03", "front", "DEV-H12"),
    "data/heldout/pieces/estimate-unreadable.pdf": {"kind": "document", "readable": False},
    "data/heldout/pieces/rear-damage.svg": _img(True),
    "data/heldout/pieces/front-damage.svg": _img(True),
    "data/heldout/pieces/side-door-damage.svg": _img(True),
    "data/heldout/pieces/side-scratch-small.svg": _img(True),
    "data/heldout/pieces/blank-photo.svg": _img(None, usable=False),
    "data/heldout/pieces/corrupted-photo.svg": _img(None, usable=False),
}


def write_truth() -> None:
    import json

    (OUT.parent / "extraction-truth.json").write_text(json.dumps(TRUTH, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
