"""Blind arbiter: decides from the validated EvidenceStore only.

It receives no file path and no raw document. Every rule below is plain code, and every
conclusion cites the evidence ids and contract clauses it rests on.
"""

from vericlaim.models import Decision, EvidenceStore

LOW_RISK_BELOW = 0.3
HIGH_RISK_FROM = 0.6


def fraud_risk(score: float) -> str:
    if score < LOW_RISK_BELOW:
        return "low"
    return "high" if score >= HIGH_RISK_FROM else "medium"


def _value(store: EvidenceStore, evidence_id: str):
    evidence = store.get(evidence_id)
    return None if evidence is None else evidence.attributes.get("value")


def decide(store: EvidenceStore) -> Decision:
    score = store.fraud.score
    common = {"claim_id": store.claim_id, "fraud_score": score, "fraud_signals": store.fraud.signals}

    if _value(store, "ev-form-incident-type") == "mechanical_failure":
        return Decision(
            **common,
            decision="not_covered",
            route="automatic",
            fraud_risk=fraud_risk(score),
            citations=["ev-form-incident-type", "ev-policy-terms", "C-02"],
            confidence=0.95,
            needs_human_review=False,
            explanation=(
                "Mechanical failure without an insured collision is excluded from collision damage "
                "coverage (clause C-02)."
            ),
        )

    return Decision(
        **common,
        decision="undetermined",
        route="human_review",
        fraud_risk="unknown",
        citations=[],
        confidence=0.0,
        needs_human_review=True,
        explanation="No rule reached a conclusion from the available evidence. A human must decide.",
        error_state="needs_human_review",
    )
