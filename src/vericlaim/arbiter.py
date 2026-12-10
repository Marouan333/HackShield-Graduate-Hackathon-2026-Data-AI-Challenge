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
    common = {
        "claim_id": store.claim_id,
        "fraud_score": score,
        "fraud_signals": store.fraud.signals,
    }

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

    terms = store.get("ev-policy-terms")
    incident_date = _value(store, "ev-form-incident-date")
    if (
        terms
        and incident_date
        and not (
            terms.attributes["effective_from"]
            <= incident_date
            <= terms.attributes["effective_to"]
        )
    ):
        return Decision(
            **common,
            decision="not_covered",
            route="automatic",
            fraud_risk=fraud_risk(score),
            citations=["ev-form-incident-date", "ev-policy-terms", "C-01"],
            confidence=0.95,
            needs_human_review=False,
            explanation=(
                f"The incident date {incident_date} is outside the policy period "
                f"{terms.attributes['effective_from']} to {terms.attributes['effective_to']} (clause C-01)."
            ),
        )

    damaged_images = [
        e
        for e in store.evidences
        if e.source_type == "image" and e.attributes.get("damage_visible")
    ]
    estimate = _value(store, "ev-pdf-estimate-amount")
    if (
        _value(store, "ev-form-incident-type") == "collision"
        and terms
        and "collision_damage" in terms.attributes["coverage"]
        and damaged_images
        and estimate is not None
    ):
        deductible = terms.attributes["deductible_eur"]
        eligible = max(estimate - deductible, 0)
        return Decision(
            **common,
            decision="covered",
            route="automatic",
            fraud_risk=fraud_risk(score),
            eligible_amount_eur=eligible,
            citations=[
                "ev-form-incident-type",
                "ev-form-incident-date",
                "ev-policy-terms",
                *[e.evidence_id for e in damaged_images],
                "ev-pdf-estimate-amount",
                "C-01",
                "C-05",
            ],
            confidence=0.9,
            needs_human_review=False,
            explanation=(
                f"Collision within the policy period and covered by collision damage (clause C-01). "
                f"The eligible amount is the estimate of {estimate:g} EUR minus the deductible of "
                f"{deductible:g} EUR (clause C-05): {eligible:g} EUR."
            ),
        )

    images = [e for e in store.evidences if e.source_type == "image"]
    missing = []
    if not damaged_images:
        missing.append(
            "no attached image shows damage" if images else "no image was attached"
        )
    if estimate is None:
        missing.append("no repair estimate was provided")
    if _value(store, "ev-form-incident-type") == "collision" and missing:
        return Decision(
            **common,
            decision="undetermined",
            route="human_review",
            fraud_risk="unknown",
            citations=[
                "ev-form-incident-type",
                "ev-form-description",
                *[e.evidence_id for e in images],
                "C-03",
            ],
            confidence=0.0,
            needs_human_review=True,
            explanation=(
                "The evidence of damage is incomplete: "
                + "; ".join(missing)
                + ". Missing evidence is not a sign of wrongdoing; a human reviewer should "
                "request the missing documents before deciding (clause C-03)."
            ),
            error_state="needs_human_review",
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
