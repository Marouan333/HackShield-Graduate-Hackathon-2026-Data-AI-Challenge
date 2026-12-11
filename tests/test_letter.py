"""Slice 15: French draft letters, built from the decision and its cited evidence only."""

import re

import pytest

from vericlaim import letter
from vericlaim.models import Decision, Evidence, EvidenceStore
from vericlaim.pipeline import run_claims

NEUTRAL_BANNED = re.compile(
    r"fraud|fraude|suspic|soupçon|soupcon|signal|score|C-04|anomal", re.IGNORECASE
)


@pytest.fixture
def run(dataset, tmp_path):
    out = tmp_path / "results"
    decisions = {d.claim_id: d for d in run_claims(dataset, out)}
    stores = {
        cid: EvidenceStore.model_validate_json(
            (out / f"{cid}.evidence.json").read_text(encoding="utf-8")
        )
        for cid in decisions
    }
    return out, decisions, stores


def text(run, claim_id):
    out, _, _ = run
    return (out / "letters" / f"{claim_id}.txt").read_text(encoding="utf-8")


def test_every_decision_gets_a_draft_letter(run):
    _out, decisions, _ = run
    for claim_id in decisions:
        body = text(run, claim_id)
        assert body.startswith("PROJET DE COURRIER")
        assert f"Dossier : {claim_id}" in body
        assert "—" not in body


def test_covered_letter_gives_the_amount_and_the_deductible(run):
    body = text(run, "CLM-SYN-001")
    assert "pris en charge" in body
    assert "1 850,00 EUR" in body
    assert "300,00 EUR" in body
    assert "1 550,00 EUR" in body
    assert "C-01" in body and "C-05" in body
    assert "17/11/2026" in body


def test_mechanical_failure_letter_refuses_with_the_exclusion_clause(run):
    body = text(run, "CLM-SYN-004")
    assert "C-02" in body
    assert "panne mécanique" in body
    assert "réexamen" in body
    assert "EUR" not in body


def test_missing_evidence_letter_asks_for_the_missing_documents(run):
    body = text(run, "CLM-SYN-002")
    assert "photo" in body
    assert "devis" in body
    assert "pris en charge" not in body


def test_fraud_review_letter_is_neutral(run):
    body = text(run, "CLM-SYN-003")
    assert "examen" in body
    assert not NEUTRAL_BANNED.search(body), NEUTRAL_BANNED.search(body)
    assert "9 800" not in body and "1 850" not in body


def test_clauses_in_a_letter_are_cited_by_its_decision(run):
    _, decisions, _ = run
    for claim_id, decision in decisions.items():
        for clause in set(re.findall(r"C-\d+", text(run, claim_id))):
            assert clause in decision.citations, (claim_id, clause)


def test_only_cited_evidence_is_used(run):
    _, decisions, stores = run
    decision = decisions["CLM-SYN-001"]
    store = stores["CLM-SYN-001"]
    # An uncited evidence with a striking amount must never reach the letter.
    planted = Evidence(
        evidence_id="ev-pdf-other-estimate",
        source_type="pdf",
        claim="Another estimate of 7777 EUR.",
        confidence=1,
        attributes={"field": "estimate_amount_eur", "value": 7777.0},
    )
    body = letter.render(
        decision, store.model_copy(update={"evidences": [planted, *store.evidences]})
    )
    assert "7 777" not in body and "7777" not in body
    # And a cited value that is missing from the store is left out rather than invented.
    without_estimate = [
        e for e in store.evidences if e.evidence_id != "ev-pdf-estimate-amount"
    ]
    body = letter.render(
        decision, store.model_copy(update={"evidences": without_estimate})
    )
    assert "1 850,00 EUR" not in body


def test_error_state_letter_asks_to_send_the_file_again(run):
    _, decisions, stores = run
    broken = decisions["CLM-SYN-001"].model_copy(
        update={
            "decision": "undetermined",
            "route": "human_review",
            "eligible_amount_eur": None,
            "error_state": "invalid_input",
            "needs_human_review": True,
            "citations": [],
        }
    )
    body = letter.render(broken, stores["CLM-SYN-001"])
    assert "transmettre à nouveau" in body
    assert "pris en charge" not in body


def test_an_amount_is_written_the_french_way():
    assert letter.euros(1550) == "1 550,00 EUR"
    assert letter.euros(300.5) == "300,50 EUR"


def test_letter_is_the_same_on_every_run(run):
    _, decisions, stores = run
    decision: Decision = decisions["CLM-SYN-001"]
    assert letter.render(decision, stores["CLM-SYN-001"]) == letter.render(
        decision, stores["CLM-SYN-001"]
    )
