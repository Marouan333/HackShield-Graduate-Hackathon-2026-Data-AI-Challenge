"""Check that every citation in a decision exists, and that a conclusion rests on both evidence and contract."""

from vericlaim.contract import Clause
from vericlaim.models import Decision, EvidenceStore


def citation_problems(
    decision: Decision, store: EvidenceStore, clauses: dict[str, Clause]
) -> list[str]:
    problems = []
    evidence_ids = [c for c in decision.citations if c.startswith("ev-")]
    clause_ids = [c for c in decision.citations if not c.startswith("ev-")]

    problems += [
        f"{c} is not in the EvidenceStore" for c in evidence_ids if store.get(c) is None
    ]
    problems += [
        f"{c} is not a clause of the contract" for c in clause_ids if c not in clauses
    ]

    if decision.decision != "undetermined":
        if not evidence_ids:
            problems.append(f"a '{decision.decision}' decision cites no evidence")
        if not clause_ids:
            problems.append(
                f"a '{decision.decision}' decision cites no contract clause"
            )
    return problems
