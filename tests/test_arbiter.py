import builtins
import inspect
import shutil

from vericlaim import arbiter
from vericlaim.loader import load_claims
from vericlaim.pipeline import build_store


def test_arbiter_takes_only_the_evidence_store():
    assert list(inspect.signature(arbiter.decide).parameters) == ["store"]


def test_arbiter_decides_with_the_raw_files_gone(dataset, monkeypatch):
    claims, policies = load_claims(dataset)
    claim = next(c for c in claims if c.claim_id == "CLM-SYN-004")
    store, _ = build_store(claim, policies, dataset.parent)

    # Remove every raw file, then forbid any file access while the arbiter runs.
    shutil.rmtree(dataset.parents[1])

    def no_file_access(*args, **kwargs):
        raise AssertionError("the arbiter tried to open a file")

    monkeypatch.setattr(builtins, "open", no_file_access)
    decision = arbiter.decide(store)

    assert decision.decision == "not_covered"
    assert "C-02" in decision.citations
