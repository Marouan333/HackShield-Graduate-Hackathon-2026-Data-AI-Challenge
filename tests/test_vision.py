import json
import os

import pytest

from vericlaim import vision
from vericlaim.pipeline import run_claims

SAMPLE = os.path.join(os.path.dirname(__file__), "..", "data", "sample-claim")
LEFT = os.path.join(SAMPLE, "damage-left-side.svg")
FRONT = os.path.join(SAMPLE, "damage-front-bumper.svg")


def answer(damage, zone=None, confidence=0.9):
    return lambda png: vision.VisionAnswer(
        damage_visible=damage, zone=zone, confidence=confidence
    )


def test_an_svg_renders_to_png():
    with open(LEFT, encoding="utf-8") as f:
        png = vision.render_png(f.read())
    assert png.startswith(b"\x89PNG")


def test_an_svg_that_points_to_other_files_is_not_rendered():
    svg = '<svg xmlns="http://www.w3.org/2000/svg"><image href="file:///C:/secret.png"/></svg>'
    with pytest.raises(vision.VisionError):
        vision.render_png(svg)


def test_vision_agreeing_with_the_caption_is_used():
    [ev] = vision.from_image(
        LEFT, "damage-left-side.svg", ask=answer(True, "portiere avant gauche")
    )
    assert ev.evidence_id == "ev-image-damage-left-side"
    assert ev.attributes["damage_visible"] is True
    assert ev.attributes["method"].startswith("vision:")
    assert ev.attributes["caption_damage_visible"] is True
    assert ev.attributes["vision_zone"] == "portiere avant gauche"


def test_vision_disagreeing_with_the_caption_makes_the_image_uncertain():
    [ev] = vision.from_image(
        FRONT, "damage-front-bumper.svg", ask=answer(True, "pare-chocs avant")
    )
    assert ev.attributes["damage_visible"] is None
    assert ev.confidence <= 0.4
    assert "en désaccord" in ev.claim


def test_an_unavailable_model_falls_back_to_the_caption():
    def down(png):
        raise vision.VisionError("connection refused")

    [ev] = vision.from_image(LEFT, "damage-left-side.svg", ask=down)
    assert ev.attributes["method"] == "svg_caption"
    assert ev.attributes["damage_visible"] is True
    assert "connection refused" in ev.attributes["vision_error"]


def test_a_malformed_model_answer_is_rejected():
    with pytest.raises(vision.VisionError):
        vision.parse_answer('{"damage_visible": "maybe"}')
    with pytest.raises(vision.VisionError):
        vision.parse_answer("not json")
    assert (
        vision.parse_answer(
            '{"damage_visible": false, "zone": null, "confidence": 0.7}'
        ).damage_visible
        is False
    )


def test_an_uncertain_image_sends_a_clean_claim_to_human_review(
    dataset, tmp_path, monkeypatch
):
    monkeypatch.setattr(vision, "ask_ollama", answer(False))
    decisions = {
        d.claim_id: d for d in run_claims(dataset, tmp_path / "out", vision=True)
    }
    assert decisions["CLM-SYN-001"].route == "human_review"
    assert "C-03" in decisions["CLM-SYN-001"].citations
    saved = json.loads(
        (tmp_path / "out" / "CLM-SYN-001.evidence.json").read_text(encoding="utf-8")
    )
    image = next(e for e in saved["evidences"] if e["source_type"] == "image")
    assert image["attributes"]["damage_visible"] is None


@pytest.mark.skipif(
    os.environ.get("VERICLAIM_LIVE_TESTS") != "1",
    reason="live model test: set VERICLAIM_LIVE_TESTS=1 with Ollama running",
)
def test_live_model_sees_the_red_damage_zone():
    with open(LEFT, encoding="utf-8") as f:
        result = vision.ask_ollama(vision.render_png(f.read()))
    assert result.damage_visible is True


def test_agreement_with_the_caption_lifts_a_low_model_confidence():
    [ev] = vision.from_image(LEFT, "damage-left-side.svg", ask=answer(True, None, 0.5))
    assert ev.confidence == 0.8
    assert "concorde avec la légende" in ev.claim


def test_without_a_caption_the_model_confidence_stands(tmp_path):
    photo = tmp_path / "photo.svg"
    photo.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="10" height="10"/></svg>',
        encoding="utf-8",
    )
    [ev] = vision.from_image(photo, "photo.svg", ask=answer(True, None, 0.5))
    assert ev.confidence == 0.5
