"""Turn raw inputs into evidence. Each function reads only its own source."""

from vericlaim.models import Claim, Evidence, Policy


def from_form(claim: Claim) -> list[Evidence]:
    ref = f"claim:{claim.claim_id}"
    incident = claim.incident
    return [
        Evidence(
            evidence_id="ev-form-incident-date",
            source_type="form",
            source_ref=ref,
            claim=f"Incident declared on {incident.date}.",
            confidence=1.0,
            attributes={"field": "incident_date", "value": incident.date},
        ),
        Evidence(
            evidence_id="ev-form-incident-type",
            source_type="form",
            source_ref=ref,
            claim=f"Incident type declared as {incident.type}.",
            confidence=1.0,
            attributes={"field": "incident_type", "value": incident.type},
        ),
        Evidence(
            evidence_id="ev-form-description",
            source_type="form",
            source_ref=ref,
            claim=f"Declared description: {incident.description}",
            confidence=1.0,
            attributes={"field": "description", "value": incident.description},
        ),
        Evidence(
            evidence_id="ev-form-amount",
            source_type="form",
            source_ref=ref,
            claim=f"Declared estimated amount {claim.estimated_amount_eur:g} EUR.",
            confidence=1.0,
            attributes={"field": "estimated_amount_eur", "value": claim.estimated_amount_eur},
        ),
    ]


def from_policy(policy: Policy) -> list[Evidence]:
    return [
        Evidence(
            evidence_id="ev-policy-terms",
            source_type="contract",
            source_ref=f"policy:{policy.policy_id}",
            claim=(
                f"Policy {policy.policy_id} ({policy.product}) runs from {policy.effective_from} to "
                f"{policy.effective_to}, covers {', '.join(policy.coverage)}, deductible {policy.deductible_eur:g} EUR."
            ),
            confidence=1.0,
            attributes={
                "effective_from": policy.effective_from,
                "effective_to": policy.effective_to,
                "coverage": policy.coverage,
                "deductible_eur": policy.deductible_eur,
            },
        )
    ]
