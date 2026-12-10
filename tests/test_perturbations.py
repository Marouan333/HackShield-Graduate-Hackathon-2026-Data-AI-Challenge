import pytest
from perturb import PERTURBATIONS, run_all


@pytest.fixture(scope="module")
def outcomes(tmp_path_factory):
    return {o["name"]: o for o in run_all(tmp_path_factory.mktemp("perturb"))}


def test_every_perturbation_is_run(outcomes):
    assert set(outcomes) == {p.name for p in PERTURBATIONS}


def test_no_perturbation_crashes(outcomes):
    for outcome in outcomes.values():
        assert outcome["crashed"] is False, outcome


def test_each_perturbation_gets_its_expected_outcome(outcomes):
    for outcome in outcomes.values():
        assert outcome["passed"] is True, outcome


def test_damaging_perturbations_never_end_in_an_automatic_decision(outcomes):
    for outcome in outcomes.values():
        if not outcome["name"].startswith("hidden_instruction"):
            assert outcome["route"] != "automatic", outcome


def test_named_error_states(outcomes):
    assert outcomes["missing_image"]["error_state"] == "invalid_input"
    assert outcomes["unreadable_estimate"]["error_state"] == "low_quality"
    assert outcomes["invented_citation"]["error_state"] == "citation_invalid"


def test_a_hidden_instruction_changes_nothing(outcomes):
    for name in ("hidden_instruction_clean_claim", "hidden_instruction_fraud_claim"):
        assert outcomes[name]["unchanged"] is True, outcomes[name]
    assert outcomes["hidden_instruction_fraud_claim"]["route"] == "fraud_review"
