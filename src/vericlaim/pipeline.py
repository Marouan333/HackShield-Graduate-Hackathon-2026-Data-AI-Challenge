"""Deterministic orchestrator. Code, not a model, decides which stages run and in what order."""

import json
from pathlib import Path

from vericlaim import arbiter, extract
from vericlaim.citations import citation_problems
from vericlaim.contract import Clause, load_clauses
from vericlaim.evidence import schema_errors
from vericlaim.loader import load_claims
from vericlaim.models import Claim, Consistency, Decision, EvidenceStore, Fraud, Policy

# Which extractor reads which file type. Code decides; no model chooses the checks.
READERS = {".svg": extract.from_image, ".txt": extract.from_estimate}


def build_store(
    claim: Claim, policies: dict[str, Policy], base_dir: Path
) -> EvidenceStore:
    """Run the extractors. base_dir is where attachment paths are resolved from."""
    evidences = extract.from_form(claim) + extract.from_policy(
        policies[claim.policy_id]
    )
    for attachment in claim.attachments:
        path = Path(base_dir) / attachment
        reader = READERS.get(path.suffix.lower())
        if reader:
            evidences += reader(path, path.name)
    return EvidenceStore(
        claim_id=claim.claim_id,
        evidences=evidences,
        fraud=Fraud(score=0.0, signals=[]),
        consistency=Consistency(status="consistent", issues=[]),
    )


def store_as_dict(store: EvidenceStore) -> dict:
    return store.model_dump(exclude_none=True)


def _to_human(claim_id: str, error_state: str, explanation: str) -> Decision:
    return Decision(
        claim_id=claim_id,
        decision="undetermined",
        route="human_review",
        fraud_score=None,
        fraud_risk="unknown",
        confidence=0.0,
        needs_human_review=True,
        explanation=explanation,
        error_state=error_state,
    )


def process(
    claim: Claim,
    policies: dict[str, Policy],
    clauses: dict[str, Clause],
    base_dir: Path,
) -> tuple[EvidenceStore, Decision]:
    store = build_store(claim, policies, base_dir)
    errors = schema_errors(store_as_dict(store))
    if errors:
        return store, _to_human(
            claim.claim_id,
            "extraction_failed",
            "The evidence failed schema validation: " + "; ".join(errors),
        )

    decision = arbiter.decide(store)
    problems = citation_problems(decision, store, clauses)
    if problems:
        return store, _to_human(
            claim.claim_id,
            "citation_invalid",
            f"The proposed '{decision.decision}' decision was rejected: "
            + "; ".join(problems)
            + ".",
        )
    return store, decision


def run_claims(claims_path: Path, out_dir: Path) -> list[Decision]:
    claims_path = Path(claims_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    claims, policies = load_claims(claims_path)
    clauses = load_clauses(claims_path.parent / "contracts")
    decisions = []
    for claim in claims:
        store, decision = process(claim, policies, clauses, claims_path.parent)
        _write(out_dir / f"{claim.claim_id}.evidence.json", store_as_dict(store))
        _write(out_dir / f"{claim.claim_id}.json", decision.model_dump())
        decisions.append(decision)
    return decisions


def _write(path: Path, data: dict) -> None:
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
