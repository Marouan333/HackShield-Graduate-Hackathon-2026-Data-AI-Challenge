from vericlaim import consistency, fraud
from vericlaim.models import Evidence


def ev(evidence_id, value=None, source_type="form", **attributes):
    if value is not None:
        attributes["value"] = value
    return Evidence(
        evidence_id=evidence_id,
        source_type=source_type,
        claim="test",
        confidence=1.0,
        attributes=attributes,
    )


def clean_file(**changes):
    """A coherent claim: declared amount equals the estimate, estimate after the incident."""
    values = {
        "declared": 1850.0,
        "estimate": 1850.0,
        "incident": "2026-11-17",
        "estimate_date": "2026-11-18",
        "estimate_zone": "aile avant gauche et portiere avant gauche",
        "image_zone": "portiere avant gauche",
    }
    values.update(changes)
    return [
        ev("ev-form-amount", values["declared"]),
        ev("ev-form-incident-date", values["incident"]),
        ev("ev-pdf-estimate-amount", values["estimate"], "pdf"),
        ev("ev-pdf-estimate-date", values["estimate_date"], "pdf"),
        ev("ev-pdf-estimate-zone", values["estimate_zone"], "pdf"),
        ev(
            "ev-image-damage-left-side",
            source_type="image",
            damage_visible=True,
            zone=values["image_zone"],
        ),
    ]


def codes(evidences):
    return {c.code for c in consistency.find(evidences)}


def test_a_coherent_file_has_no_signal_and_a_zero_score():
    evidences = clean_file()
    assert codes(evidences) == set()
    result = fraud.score(consistency.find(evidences))
    assert result.score == 0
    assert result.signals == []
    assert consistency.summarize(consistency.find(evidences)).status == "consistent"


def test_declared_amount_far_above_the_estimate_is_a_signal():
    assert "amount_far_above_estimate" in codes(clean_file(declared=9800.0))
    assert "amount_far_above_estimate" not in codes(clean_file(declared=2000.0))


def test_an_estimate_dated_before_the_incident_is_a_signal():
    assert "estimate_dated_before_incident" in codes(clean_file(incident="2026-11-25"))
    assert "estimate_dated_before_incident" not in codes(
        clean_file(incident="2026-11-18")
    )


def test_an_image_zone_absent_from_the_estimate_is_a_signal():
    assert "damage_zone_mismatch" in codes(clean_file(image_zone="hayon arriere"))
    assert "damage_zone_mismatch" not in codes(
        clean_file(image_zone="Portière avant gauche")
    )


def test_missing_evidence_is_never_a_signal():
    evidences = [
        e for e in clean_file(declared=9800.0) if "estimate" not in e.evidence_id
    ]
    assert codes(evidences) == set()


def test_each_signal_cites_existing_evidence():
    evidences = clean_file(declared=9800.0, incident="2026-11-25", image_zone="toit")
    ids = {e.evidence_id for e in evidences}
    found = consistency.find(evidences)
    assert len(found) == 3
    for contradiction in found:
        assert contradiction.evidence_ids
        assert set(contradiction.evidence_ids) <= ids


def test_the_score_stays_between_zero_and_one():
    found = consistency.find(
        clean_file(declared=9800.0, incident="2026-11-25", image_zone="toit")
    )
    result = fraud.score(found)
    assert 0 <= result.score <= 1
    assert result.score >= 0.6
    assert set(result.signals) == {
        "amount_far_above_estimate",
        "estimate_dated_before_incident",
        "damage_zone_mismatch",
    }
    summary = consistency.summarize(found)
    assert summary.status == "inconsistent"
    assert len(summary.issues) == 3
