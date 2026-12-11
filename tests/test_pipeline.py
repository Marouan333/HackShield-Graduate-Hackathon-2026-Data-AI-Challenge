import json
import re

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
    assert "pas un indice de faute" in decision.explanation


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


def test_contradictions_go_to_fraud_review_without_accusing(dataset, tmp_path):
    decision = by_id(run_claims(dataset, tmp_path / "results"))["CLM-SYN-003"]
    assert decision.decision == "undetermined"
    assert decision.route == "fraud_review"
    assert decision.fraud_risk == "high"
    assert decision.needs_human_review is True
    assert decision.eligible_amount_eur is None
    for cited in ("C-01", "C-04", "ev-form-amount", "ev-pdf-estimate-amount"):
        assert cited in decision.citations
    assert "estimate_dated_before_incident" in decision.fraud_signals
    text = decision.explanation.lower()
    assert "frauduleu" not in text
    assert "pas une preuve de fraude" in text


def test_a_date_perturbation_flips_the_estimate_date_signal(dataset, tmp_path):
    before = by_id(run_claims(dataset, tmp_path / "before"))["CLM-SYN-001"]
    assert "estimate_dated_before_incident" not in before.fraud_signals

    claims = json.loads(dataset.read_text(encoding="utf-8"))
    claims[0]["incident"]["date"] = "2026-11-19"
    dataset.write_text(json.dumps(claims), encoding="utf-8")
    after = by_id(run_claims(dataset, tmp_path / "after"))["CLM-SYN-001"]
    assert "estimate_dated_before_incident" in after.fraud_signals
    assert after.route != "automatic"
    assert after.decision == "undetermined"


def test_the_evidence_store_records_signals_and_issues(dataset, tmp_path):
    out = tmp_path / "results"
    run_claims(dataset, out)
    store = json.loads((out / "CLM-SYN-003.evidence.json").read_text(encoding="utf-8"))
    assert store["fraud"]["score"] >= 0.6
    assert store["consistency"]["status"] == "inconsistent"
    assert store["consistency"]["issues"]


def test_every_explanation_is_written_in_french(dataset, tmp_path):
    english = {"the", "is", "and", "was", "of", "no", "within", "must"}
    french = {"le", "la", "les", "du", "des", "est", "un", "une"}
    for decision in run_claims(dataset, tmp_path / "results"):
        words = set(re.findall(r"[a-zà-ÿ]+", decision.explanation.lower()))
        assert not words & english, (decision.claim_id, words & english)
        assert words & french, decision.claim_id


ENGLISH = {
    "the",
    "is",
    "and",
    "was",
    "of",
    "no",
    "within",
    "must",
    "shows",
    "declared",
    "covers",
    "runs",
}
FRENCH = {"le", "la", "les", "du", "des", "est", "un", "une", "de"}


def test_evidence_text_is_french_and_dates_read_day_month_year(dataset, tmp_path):
    out = tmp_path / "results"
    decisions = run_claims(dataset, out)
    iso = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
    for decision in decisions:
        assert not iso.search(decision.explanation), decision.explanation
        store = json.loads(
            (out / f"{decision.claim_id}.evidence.json").read_text(encoding="utf-8")
        )
        for evidence in store["evidences"]:
            text = evidence["claim"]
            words = set(re.findall(r"[a-zà-ÿ]+", text.lower()))
            assert not words & ENGLISH, (evidence["evidence_id"], text)
            assert words & FRENCH, (evidence["evidence_id"], text)
            assert not iso.search(text), (evidence["evidence_id"], text)


def test_cli_summary_is_french_and_keeps_the_codes(dataset, tmp_path, capsys):
    assert main(["run", str(dataset), "--out", str(tmp_path / "out")]) == 0
    printed = capsys.readouterr().out
    assert "CLM-SYN-001 : couvert [covered] | automatique [automatic] | risque faible" in printed
    assert "CLM-SYN-003 : indéterminé [undetermined] | revue fraude [fraud_review]" in printed
    assert "Résultats écrits dans" in printed
