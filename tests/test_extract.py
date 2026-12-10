from pathlib import Path

from vericlaim.extract import from_estimate, from_image

SAMPLE = Path(__file__).parents[1] / "data" / "sample-claim"


def by_id(evidences):
    return {e.evidence_id: e for e in evidences}


def test_estimate_fields_are_extracted():
    ev = by_id(from_estimate(SAMPLE / "repair-estimate.txt", "repair-estimate.txt"))
    assert ev["ev-pdf-estimate-amount"].attributes["value"] == 1850
    assert ev["ev-pdf-estimate-date"].attributes["value"] == "2026-11-18"
    assert "portiere avant gauche" in ev["ev-pdf-estimate-zone"].attributes["value"]
    assert all(e.source_type == "pdf" for e in ev.values())


def test_damaged_image_caption_gives_zone_and_damage():
    [ev] = from_image(SAMPLE / "damage-left-side.svg", "damage-left-side.svg")
    assert ev.evidence_id == "ev-image-damage-left-side"
    assert ev.source_type == "image"
    assert ev.attributes["damage_visible"] is True
    assert ev.attributes["zone"] == "portiere avant gauche"
    assert ev.attributes["method"] == "svg_caption"


def test_undamaged_image_caption_says_no_damage():
    [front] = from_image(SAMPLE / "damage-front-bumper.svg", "damage-front-bumper.svg")
    [rear] = from_image(SAMPLE / "damage-rear-view.svg", "damage-rear-view.svg")
    assert front.attributes["damage_visible"] is False
    assert rear.attributes["damage_visible"] is False
