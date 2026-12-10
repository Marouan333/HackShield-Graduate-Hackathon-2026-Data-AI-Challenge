"""Acceptance test: the four synthetic cases against the organizers' expected results.

Only tests read expected-results.json. The code in src/ never does.
"""

import json
from pathlib import Path

import pytest

from vericlaim.pipeline import run_claims

ROOT = Path(__file__).parents[1]
EXPECTED = json.loads(
    (ROOT / "data" / "synthetic-dataset" / "expected-results.json").read_text(
        encoding="utf-8"
    )
)


@pytest.fixture
def decisions(dataset, tmp_path):
    return {d.claim_id: d for d in run_claims(dataset, tmp_path / "results")}


@pytest.mark.parametrize("expected", EXPECTED, ids=lambda e: e["claim_id"])
def test_case_matches_the_expected_result(decisions, expected):
    decision = decisions[expected["claim_id"]]
    assert decision.decision == expected["coverage_decision"]
    assert decision.route == expected["route"]
    assert decision.fraud_risk == expected["fraud_risk"]
    for clause in expected["required_citations"]:
        assert clause in decision.citations
    assert decision.error_state != "citation_invalid"


def test_example_decision_is_the_current_output_for_clm_syn_001(decisions):
    saved = json.loads(
        (ROOT / "results" / "example-decision.json").read_text(encoding="utf-8")
    )
    assert saved == decisions["CLM-SYN-001"].model_dump()
