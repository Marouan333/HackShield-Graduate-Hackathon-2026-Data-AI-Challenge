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
        f"{c} n'existe pas dans l'EvidenceStore"
        for c in evidence_ids
        if store.get(c) is None
    ]
    problems += [
        f"{c} n'est pas une clause du contrat" for c in clause_ids if c not in clauses
    ]

    if decision.decision != "undetermined":
        if not evidence_ids:
            problems.append("la décision ne cite aucune preuve")
        if not clause_ids:
            problems.append("la décision ne cite aucune clause du contrat")
    return problems
