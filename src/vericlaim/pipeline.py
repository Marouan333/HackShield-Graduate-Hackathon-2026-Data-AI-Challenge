"""Deterministic orchestrator. Code, not a model, decides which stages run and in what order."""

import json
from pathlib import Path

from vericlaim import arbiter, extract
from vericlaim.evidence import schema_errors
from vericlaim.loader import load_claims
from vericlaim.models import Claim, Consistency, Decision, EvidenceStore, Fraud, Policy


def build_store(claim: Claim, policies: dict[str, Policy], base_dir: Path) -> EvidenceStore:
    """Run the extractors. base_dir is where attachment paths are resolved from."""
    evidences = extract.from_form(claim) + extract.from_policy(policies[claim.policy_id])
    return EvidenceStore(
        claim_id=claim.claim_id,
        evidences=evidences,
        fraud=Fraud(score=0.0, signals=[]),
        consistency=Consistency(status="consistent", issues=[]),
    )


def store_as_dict(store: EvidenceStore) -> dict:
    return store.model_dump(exclude_none=True)


def process(claim: Claim, policies: dict[str, Policy], base_dir: Path) -> tuple[EvidenceStore, Decision]:
    store = build_store(claim, policies, base_dir)
    errors = schema_errors(store_as_dict(store))
    if errors:
        return store, Decision(
            claim_id=claim.claim_id,
            decision="undetermined",
            route="human_review",
            fraud_score=None,
            fraud_risk="unknown",
            confidence=0.0,
            needs_human_review=True,
            explanation="The evidence failed schema validation: " + "; ".join(errors),
            error_state="extraction_failed",
        )
    return store, arbiter.decide(store)


def run_claims(claims_path: Path, out_dir: Path) -> list[Decision]:
    claims_path = Path(claims_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    claims, policies = load_claims(claims_path)
    decisions = []
    for claim in claims:
        store, decision = process(claim, policies, claims_path.parent)
        _write(out_dir / f"{claim.claim_id}.evidence.json", store_as_dict(store))
        _write(out_dir / f"{claim.claim_id}.json", decision.model_dump())
        decisions.append(decision)
    return decisions


def _write(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
