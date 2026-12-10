from vericlaim import arbiter
from vericlaim.citations import citation_problems
from vericlaim.contract import load_clauses
from vericlaim.loader import load_claims
from vericlaim.models import Decision
from vericlaim.pipeline import build_store, process


def setup(dataset):
    claims, policies = load_claims(dataset)
    claim = next(c for c in claims if c.claim_id == "CLM-SYN-004")
    clauses = load_clauses(dataset.parent / "contracts")
    return claim, policies, clauses, build_store(claim, policies, dataset.parent)[0]


def decision(citations, outcome="not_covered"):
    return Decision(
        claim_id="CLM-SYN-004",
        decision=outcome,
        route="automatic",
        fraud_score=0.0,
        fraud_risk="low",
        citations=citations,
        confidence=0.9,
        needs_human_review=False,
        explanation="test",
    )


def test_valid_citations_pass(dataset):
    _, _, clauses, store = setup(dataset)
    assert (
        citation_problems(decision(["ev-form-incident-type", "C-02"]), store, clauses)
        == []
    )


def test_an_invented_evidence_id_is_reported(dataset):
    _, _, clauses, store = setup(dataset)
    problems = citation_problems(decision(["ev-made-up", "C-02"]), store, clauses)
    assert any("ev-made-up" in p for p in problems)


def test_an_invented_clause_is_reported(dataset):
    _, _, clauses, store = setup(dataset)
    problems = citation_problems(
        decision(["ev-form-incident-type", "C-99"]), store, clauses
    )
    assert any("C-99" in p for p in problems)


def test_a_conclusion_without_evidence_or_clause_is_reported(dataset):
    _, _, clauses, store = setup(dataset)
    assert citation_problems(decision(["C-02"]), store, clauses)
    assert citation_problems(decision(["ev-form-incident-type"]), store, clauses)


def test_the_pipeline_rejects_an_output_with_an_invented_citation(dataset, monkeypatch):
    claim, policies, clauses, _ = setup(dataset)
    monkeypatch.setattr(
        arbiter, "decide", lambda store: decision(["ev-form-incident-type", "C-99"])
    )
    _, result = process(claim, policies, clauses, dataset.parent)
    assert result.error_state == "citation_invalid"
    assert result.decision == "undetermined"
    assert result.route == "human_review"
    assert result.needs_human_review
    assert "C-99" in result.explanation
