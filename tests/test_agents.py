from pathlib import Path

import pytest

from vericlaim.agents import document_agent, image_agent
from vericlaim.agents.image_agent import LowQuality, RedMarkerDetector, load_rgb
from vericlaim.orchestrator import ROOT
from vericlaim.text_rules import main_zone

SAMPLE = ROOT / "data" / "sample-claim"


@pytest.mark.parametrize("name, damaged, severity", [
    ("damage-left-side.svg", True, "moderate"),
    ("damage-front-bumper.svg", False, "none"),
    ("damage-rear-view.svg", False, "none"),
])
def test_detector_on_kit_images(name, damaged, severity):
    res = RedMarkerDetector().detect(load_rgb(SAMPLE / name))
    assert res.damage_detected is damaged and res.severity == severity


def test_detector_reads_pixels_not_svg_text(tmp_path):
    """Same drawing, title saying the opposite: the result follows the pixels."""
    svg = (SAMPLE / "damage-left-side.svg").read_text().replace(
        "Illustration synthetique d'un dommage lateral", "Aucun dommage")
    (tmp_path / "x.svg").write_text(svg)
    assert RedMarkerDetector().detect(load_rgb(tmp_path / "x.svg")).damage_detected


@pytest.mark.parametrize("content", [b"\x00\x01garbage", b"<svg xmlns='http://www.w3.org/2000/svg'><rect"])
def test_corrupted_image_is_low_quality(tmp_path, content):
    p = tmp_path / "bad.svg"
    p.write_bytes(content)
    with pytest.raises(LowQuality):
        load_rgb(p)


@pytest.mark.parametrize("raw, value", [("1850", 1850), ("1 850,50", 1850.5), ("2.340,00", 2340), ("980.5", 980.5),
                                        ("1,250.00", 1250), ("1.850", 1850), ("2,340", 2340), ("1,25", 1.25)])
def test_amount_formats(raw, value):
    assert document_agent._amount(raw) == value


def test_pdf_estimate_is_read():
    text = document_agent.read_text(ROOT / "data" / "heldout" / "pieces" / "estimate-front.pdf")
    assert "1340" in text and "DEV-H12" in text


@pytest.mark.parametrize("text, zone", [
    ("aile avant gauche et portiere avant gauche", "side"),
    ("pare-chocs avant et capot", "front"),
    ("hayon et pare-chocs arriere", "rear"),
    ("Engine failure without a collision.", "engine"),
    ("Major damage reported after an alleged overnight incident.", None),
])
def test_zone_rules(text, zone):
    assert main_zone(text) == zone


def test_contract_retrieval(index):
    assert index.retrieve("mechanical failure damage", k=1)[0][0].clause_id == "C-02"
    assert index.retrieve("deductible subtracted", k=1)[0][0].clause_id == "C-05"
    assert index.retrieve("theft damage") == []


@pytest.mark.parametrize("text, expected", [
    ("Sous-total HT: 1000 EUR\nTVA 20%: 200 EUR\nTotal TTC: 1200 EUR", "1200"),
    ("Net a payer: 980 EUR", "980"),
    ("Franchise: 300 EUR\nMontant total TTC: 1850 EUR", "1850"),
    ("Total: 700 EUR\nTotal TTC: 840 EUR", "840"),
    ("Sous-total HT: 1000 EUR", None),
])
def test_amount_to_pay_is_selected(text, expected):
    found = document_agent.find_amount(text)
    assert (found[1].strip() if found else None) == expected
