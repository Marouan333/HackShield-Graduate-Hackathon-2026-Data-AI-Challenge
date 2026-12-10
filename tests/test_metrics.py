import json

import evaluate as evaluate_module
import metrics
import pytest
from evaluate import evaluate
from generate import SCENARIOS, generate


def test_accuracy_counts_matches():
    assert metrics.accuracy(["a", "b", "c", "d"], ["a", "b", "x", "d"]) == 0.75
    assert metrics.accuracy([], []) is None


def test_confusion_matrix_rows_are_actual_columns_predicted():
    matrix = metrics.confusion(["a", "a", "b"], ["a", "b", "b"], ["a", "b"])
    assert matrix == {"a": {"a": 1, "b": 1}, "b": {"a": 0, "b": 1}}


def test_precision_recall_f1_on_known_counts():
    result = metrics.precision_recall_f1(
        [True, True, False, False], [True, False, True, False]
    )
    assert result == {
        "tp": 1,
        "fp": 1,
        "fn": 1,
        "tn": 1,
        "precision": 0.5,
        "recall": 0.5,
        "f1": 0.5,
    }


def test_precision_is_none_when_nothing_is_predicted():
    result = metrics.precision_recall_f1([True], [False])
    assert result["precision"] is None
    assert result["recall"] == 0.0
    assert result["f1"] is None


def test_p95_uses_nearest_rank():
    values = list(range(1, 101))
    assert metrics.percentile(values, 95) == 95
    assert metrics.percentile([4.0], 95) == 4.0


def _files(folder):
    return {
        p.relative_to(folder).as_posix(): p.read_bytes()
        for p in folder.rglob("*")
        if p.is_file()
    }


def test_the_generator_is_deterministic_per_seed(tmp_path):
    generate("dev", tmp_path / "a", n=12)
    generate("dev", tmp_path / "b", n=12)
    generate("test", tmp_path / "c", n=12)
    assert _files(tmp_path / "a") == _files(tmp_path / "b")
    assert _files(tmp_path / "a") != _files(tmp_path / "c")


def test_generated_claims_are_labeled_and_cover_every_scenario(tmp_path):
    out = tmp_path / "dev"
    generate("dev", out, n=30)
    claims = json.loads((out / "claims.json").read_text(encoding="utf-8"))
    labels = json.loads((out / "labels.json").read_text(encoding="utf-8"))
    assert len(claims) == 30
    assert {c["claim_id"] for c in claims} == {lab["claim_id"] for lab in labels}
    assert {lab["scenario"] for lab in labels} == set(SCENARIOS)
    for claim in claims:
        for attachment in claim["attachments"]:
            assert (out / attachment).is_file()


@pytest.fixture
def small_eval(tmp_path):
    split_dir = tmp_path / "generated" / "dev"
    generate("dev", split_dir, n=10)
    return evaluate(split_dir, tmp_path / "out")


def test_evaluation_reports_every_metric(small_eval):
    for key in (
        "claims",
        "decision_accuracy",
        "route_accuracy",
        "human_review_rate",
        "wrong_automatic_decisions",
        "invalid_citation_rate",
        "decision_confusion",
        "route_confusion",
        "fraud",
        "errors_per_stage",
        "latency_ms",
        "cost_per_claim_eur",
        "images",
        "misses",
    ):
        assert key in small_eval
    assert small_eval["claims"] == 10
    assert small_eval["invalid_citation_rate"] == 0.0
    assert small_eval["latency_ms"]["p95"] >= small_eval["latency_ms"]["min"]


def test_wrong_automatic_flags_bad_outcome_route_or_amount():
    from types import SimpleNamespace as D

    label = {
        "claim_id": "X",
        "route": "automatic",
        "decision": "covered",
        "eligible_amount_eur": 100,
    }
    ok = D(route="automatic", decision="covered", eligible_amount_eur=100)
    wrong_amount = D(route="automatic", decision="covered", eligible_amount_eur=90)
    sent_to_human = D(
        route="human_review", decision="undetermined", eligible_amount_eur=None
    )
    review_label = {**label, "route": "fraud_review"}
    assert evaluate_module.wrong_automatic([(label, ok), (label, sent_to_human)]) == []
    assert evaluate_module.wrong_automatic([(label, wrong_amount)]) == ["X"]
    assert evaluate_module.wrong_automatic([(review_label, ok)]) == ["X"]
