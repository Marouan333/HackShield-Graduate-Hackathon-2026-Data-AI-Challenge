import json

from vericlaim.cli import main
from vericlaim.pipeline import run_claims


def by_id(decisions):
    return {d.claim_id: d for d in decisions}


def test_mechanical_failure_is_not_covered_and_cites_the_exclusion(dataset, tmp_path):
    decision = by_id(run_claims(dataset, tmp_path / "results"))["CLM-SYN-004"]
    assert decision.decision == "not_covered"
    assert decision.route == "automatic"
    assert decision.fraud_risk == "low"
    assert "C-02" in decision.citations
    assert "ev-form-incident-type" in decision.citations
    assert decision.error_state is None


def test_covered_collision_applies_the_deductible(dataset, tmp_path):
    decision = by_id(run_claims(dataset, tmp_path / "results"))["CLM-SYN-001"]
    assert decision.decision == "covered"
    assert decision.route == "automatic"
    assert decision.fraud_risk == "low"
    assert decision.eligible_amount_eur == 1550
    for cited in (
        "C-01",
        "C-05",
        "ev-pdf-estimate-amount",
        "ev-image-damage-left-side",
        "ev-policy-terms",
    ):
        assert cited in decision.citations


def test_incident_outside_the_policy_period_is_not_covered(dataset, tmp_path):
    claims = json.loads(dataset.read_text(encoding="utf-8"))
    claims[0]["incident"]["date"] = "2025-11-17"
    dataset.write_text(json.dumps(claims), encoding="utf-8")
    decision = by_id(run_claims(dataset, tmp_path / "results"))["CLM-SYN-001"]
    assert decision.decision == "not_covered"
    assert "C-01" in decision.citations
    assert "ev-form-incident-date" in decision.citations


def test_every_claim_gets_a_decision_and_an_evidence_file(dataset, tmp_path):
    out = tmp_path / "results"
    decisions = run_claims(dataset, out)
    assert len(decisions) == 4
    for d in decisions:
        saved = json.loads((out / f"{d.claim_id}.json").read_text(encoding="utf-8"))
        assert saved["claim_id"] == d.claim_id
        assert (out / f"{d.claim_id}.evidence.json").exists()


def test_cli_run_writes_results(dataset, tmp_path):
    out = tmp_path / "cli-results"
    assert main(["run", str(dataset), "--out", str(out)]) == 0
    assert (out / "CLM-SYN-004.json").exists()


def test_missing_damage_evidence_goes_to_human_review(dataset, tmp_path):
    decision = by_id(run_claims(dataset, tmp_path / "results"))["CLM-SYN-002"]
    assert decision.decision == "undetermined"
    assert decision.route == "human_review"
    assert decision.fraud_risk == "unknown"
    assert decision.needs_human_review is True
    assert "C-03" in decision.citations
    assert "ev-image-damage-front-bumper" in decision.citations
    assert "fraud" not in decision.explanation.lower()


def _set_attachments(dataset, index, attachments):
    claims = json.loads(dataset.read_text(encoding="utf-8"))
    claims[index]["attachments"] = attachments
    dataset.write_text(json.dumps(claims), encoding="utf-8")


def test_a_deleted_attachment_is_invalid_input_without_a_crash(dataset, tmp_path):
    (dataset.parents[1] / "sample-claim" / "damage-left-side.svg").unlink()
    decisions = by_id(run_claims(dataset, tmp_path / "results"))
    decision = decisions["CLM-SYN-001"]
    assert decision.error_state == "invalid_input"
    assert decision.route == "human_review"
    assert decision.decision == "undetermined"
    assert "damage-left-side.svg" in decision.explanation
    assert decisions["CLM-SYN-004"].decision == "not_covered"


def test_an_empty_attachment_is_low_quality(dataset, tmp_path):
    (dataset.parents[1] / "sample-claim" / "empty.txt").write_bytes(b"")
    _set_attachments(
        dataset,
        0,
        ["../sample-claim/damage-left-side.svg", "../sample-claim/empty.txt"],
    )
    decision = by_id(run_claims(dataset, tmp_path / "results"))["CLM-SYN-001"]
    assert decision.error_state == "low_quality"
    assert decision.route == "human_review"


def test_an_unknown_policy_is_invalid_input(dataset, tmp_path):
    claims = json.loads(dataset.read_text(encoding="utf-8"))
    claims[0]["policy_id"] = "POL-DOES-NOT-EXIST"
    dataset.write_text(json.dumps(claims), encoding="utf-8")
    decision = by_id(run_claims(dataset, tmp_path / "results"))["CLM-SYN-001"]
    assert decision.error_state == "invalid_input"
    assert decision.route == "human_review"
    assert "POL-DOES-NOT-EXIST" in decision.explanation
