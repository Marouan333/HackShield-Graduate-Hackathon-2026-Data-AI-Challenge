"""Deterministic orchestrator. Code, not a model, decides which stages run and in what order."""

import json
from pathlib import Path

from vericlaim import arbiter, consistency, extract, fraud, letter, llm, vision
from vericlaim.citations import citation_problems
from vericlaim.contract import Clause, load_clauses
from vericlaim.evidence import schema_errors
from vericlaim.loader import load_claims
from vericlaim.models import Claim, Consistency, Decision, EvidenceStore, Fraud, Policy
from vericlaim.validate import Problem, check_attachment

DECISION_LABEL = {
    "covered": "couvert",
    "not_covered": "non couvert",
    "undetermined": "indéterminé",
}

# Which extractor reads which file type. Code decides; no model chooses the checks.
READERS = {".svg": extract.from_image, ".txt": extract.from_estimate}
OPTIONAL_READERS = {
    "vision": {".svg": vision.from_image},
    "llm": {".txt": llm.from_estimate},
}


def readers_for(use_vision: bool = False, use_llm: bool = False) -> dict:
    readers = dict(READERS)
    if use_vision:
        readers.update(OPTIONAL_READERS["vision"])
    if use_llm:
        readers.update(OPTIONAL_READERS["llm"])
    return readers


def build_store(
    claim: Claim,
    policies: dict[str, Policy],
    base_dir: Path,
    use_vision: bool = False,
    use_llm: bool = False,
) -> tuple[EvidenceStore, list[Problem]]:
    """Check the inputs, then run the extractors on what passed.

    base_dir is where attachment paths are resolved from; its parent is the data folder
    that no attachment may leave.
    """
    problems = []
    evidences = extract.from_form(claim)
    policy = policies.get(claim.policy_id)
    if policy is None:
        problems.append(
            Problem("invalid_input", f"Le contrat {claim.policy_id} est inconnu.")
        )
    else:
        evidences += extract.from_policy(policy)
    for attachment in claim.attachments:
        path = Path(base_dir) / attachment
        problem = check_attachment(path, Path(base_dir).parent)
        if problem:
            problems.append(problem)
            continue
        readers = readers_for(use_vision, use_llm)
        evidences += readers[path.suffix.lower()](path, path.name)
    store = EvidenceStore(
        claim_id=claim.claim_id,
        evidences=evidences,
        fraud=Fraud(score=0.0, signals=[]),
        consistency=Consistency(status="consistent", issues=[]),
    )
    return store, problems


def with_checks(store: EvidenceStore) -> EvidenceStore:
    """Cross-check the evidence and score the fraud signals. Runs for every claim the contract could pay."""
    contradictions = consistency.find(store.evidences)
    return store.model_copy(
        update={
            "fraud": fraud.score(contradictions),
            "consistency": consistency.summarize(contradictions),
        }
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
    vision: bool = False,
    llm: bool = False,
) -> tuple[EvidenceStore, Decision]:
    store, problems = build_store(claim, policies, base_dir, vision, llm)
    if problems:
        worst = (
            "invalid_input"
            if any(p.error_state == "invalid_input" for p in problems)
            else "low_quality"
        )
        return store, _to_human(
            claim.claim_id,
            worst,
            "Certaines pièces du dossier n'ont pas pu être lues : aucune décision automatique "
            "n'a été prise. " + " ".join(p.message for p in problems),
        )
    if arbiter.contract_refusal(store) is None:
        store = with_checks(store)
    errors = schema_errors(store_as_dict(store))
    if errors:
        return store, _to_human(
            claim.claim_id,
            "extraction_failed",
            "Les preuves extraites ne respectent pas le schéma : " + " ; ".join(errors),
        )

    decision = arbiter.decide(store)
    problems = citation_problems(decision, store, clauses)
    if problems:
        return store, _to_human(
            claim.claim_id,
            "citation_invalid",
            f"La décision proposée ({DECISION_LABEL[decision.decision]}) a été rejetée : "
            + " ; ".join(problems)
            + ".",
        )
    return store, decision


def run_claims(
    claims_path: Path, out_dir: Path, vision: bool = False, llm: bool = False
) -> list[Decision]:
    claims_path = Path(claims_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    letters = out_dir / "letters"
    letters.mkdir(exist_ok=True)
    claims, policies = load_claims(claims_path)
    clauses = load_clauses(claims_path.parent / "contracts")
    decisions = []
    for claim in claims:
        store, decision = process(
            claim, policies, clauses, claims_path.parent, vision, llm
        )
        _write(out_dir / f"{claim.claim_id}.evidence.json", store_as_dict(store))
        _write(out_dir / f"{claim.claim_id}.json", decision.model_dump())
        (letters / f"{claim.claim_id}.txt").write_text(
            letter.render(decision, store), encoding="utf-8"
        )
        decisions.append(decision)
    return decisions


def _write(path: Path, data: dict) -> None:
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
