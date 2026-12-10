import json
from pathlib import Path

DATA = Path(__file__).parents[1] / "data" / "synthetic-dataset"


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def test_every_claim_has_a_policy_and_an_expected_result():
    claims = load("claims.json")
    policies = {p["policy_id"] for p in load("policies.json")}
    expected = {r["claim_id"] for r in load("expected-results.json")}
    assert len(claims) == 4
    for claim in claims:
        assert claim["policy_id"] in policies
        assert claim["claim_id"] in expected
