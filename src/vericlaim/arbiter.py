"""Blind arbiter: decides from the validated EvidenceStore only.

It receives no file path and no raw document. Every rule below is plain code, and every
conclusion cites the evidence ids and contract clauses it rests on.
"""

from vericlaim.fr import french_date
from vericlaim.fraud import SIGNAL_EVIDENCE
from vericlaim.models import Decision, EvidenceStore

LOW_RISK_BELOW = 0.3
HIGH_RISK_FROM = 0.6
# An automatic decision needs every cited piece of evidence at or above this confidence.
# Fields read by a language model (0.6) therefore always reach a human.
MIN_AUTOMATIC_CONFIDENCE = 0.7

ROUTE_LABEL = {"fraud_review": "revue fraude", "human_review": "revue humaine"}


def fraud_risk(score: float) -> str:
    if score < LOW_RISK_BELOW:
        return "low"
    return "high" if score >= HIGH_RISK_FROM else "medium"


def _value(store: EvidenceStore, evidence_id: str):
    evidence = store.get(evidence_id)
    return None if evidence is None else evidence.attributes.get("value")


def _common(store: EvidenceStore) -> dict:
    return {
        "claim_id": store.claim_id,
        "fraud_score": store.fraud.score,
        "fraud_signals": store.fraud.signals,
    }


def contract_refusal(store: EvidenceStore) -> Decision | None:
    """Refusals that follow from the contract alone (incident type, policy period).

    They use no contested document, so the orchestrator runs no fraud check for them.
    """
    common = _common(store)
    score = store.fraud.score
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
                "Une panne mécanique sans collision assurée est exclue de la garantie dommages "
                "de collision (clause C-02). Ce refus repose uniquement sur le contrat : aucun "
                "contrôle de fraude n'a été lancé."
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
                f"La date du sinistre ({french_date(incident_date)}) est hors de la période de "
                f"validité du contrat, du {french_date(terms.attributes['effective_from'])} au "
                f"{french_date(terms.attributes['effective_to'])} (clause C-01). Ce refus repose uniquement sur "
                "le contrat : aucun contrôle de fraude n'a été lancé."
            ),
        )

    return None


def decide(store: EvidenceStore) -> Decision:
    decision = _decide_by_rules(store)
    if decision.route != "automatic":
        return decision
    weak = [
        e
        for evidence_id in decision.citations
        if (e := store.get(evidence_id)) and e.confidence < MIN_AUTOMATIC_CONFIDENCE
    ]
    if not weak:
        return decision
    listed = ", ".join(f"{e.evidence_id} ({e.confidence:g})" for e in weak)
    return decision.model_copy(
        update={
            "route": "human_review",
            "needs_human_review": True,
            "confidence": min(decision.confidence, *(e.confidence for e in weak)),
            "error_state": "needs_human_review",
            "explanation": decision.explanation
            + f" Certaines preuves citées ont été lues avec une confiance faible ({listed}) : "
            "un gestionnaire doit les confirmer avant d'appliquer la décision.",
        }
    )


def _decide_by_rules(store: EvidenceStore) -> Decision:
    refusal = contract_refusal(store)
    if refusal:
        return refusal

    common = _common(store)
    score = store.fraud.score
    terms = store.get("ev-policy-terms")
    damaged_images = [
        e
        for e in store.evidences
        if e.source_type == "image" and e.attributes.get("damage_visible")
    ]
    estimate = _value(store, "ev-pdf-estimate-amount")

    if store.fraud.signals:
        risk = fraud_risk(score)
        route = "fraud_review" if risk == "high" else "human_review"
        evidence_ids = [
            evidence_id
            for signal in store.fraud.signals
            for evidence_id in SIGNAL_EVIDENCE.get(signal, ())
            if store.get(evidence_id)
        ]
        if "damage_zone_mismatch" in store.fraud.signals:
            evidence_ids += [e.evidence_id for e in damaged_images]
        issues = " ".join(store.consistency.issues)
        issues = issues[:1].lower() + issues[1:]
        return Decision(
            **common,
            decision="undetermined",
            route=route,
            fraud_risk=risk,
            citations=[
                *dict.fromkeys(evidence_ids),
                "ev-policy-terms",
                "C-01",
                "C-04",
            ],
            confidence=0.0,
            needs_human_review=True,
            explanation=(
                "Le sinistre se situe dans la période de validité du contrat (clause C-01), "
                f"mais le dossier contient des contradictions à vérifier avant tout paiement : "
                f"{issues} Ces signaux orientent le dossier vers une {ROUTE_LABEL[route]} ; ils "
                "ne sont pas une preuve de fraude (clause C-04). Aucun montant n'est proposé "
                "tant qu'un gestionnaire ne les a pas vérifiés."
            ),
            error_state="needs_human_review",
        )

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
                "Collision survenue pendant la période de validité du contrat et couverte par la "
                "garantie dommages de collision (clause C-01). Le montant éligible est le devis "
                f"de {estimate:g} EUR moins la franchise de {deductible:g} EUR (clause C-05) : "
                f"{eligible:g} EUR."
            ),
        )

    images = [e for e in store.evidences if e.source_type == "image"]
    missing = []
    if not damaged_images:
        missing.append(
            "aucune image jointe ne montre de dommage"
            if images
            else "aucune image n'a été jointe"
        )
    if estimate is None:
        missing.append("aucun devis de réparation n'a été fourni")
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
                "Les preuves du dommage sont incomplètes : "
                + " ; ".join(missing)
                + ". Une pièce manquante n'est pas un indice de faute : un gestionnaire doit "
                "demander les pièces manquantes avant de décider (clause C-03)."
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
        explanation=(
            "Aucune règle n'a permis de conclure à partir des preuves disponibles. "
            "Un gestionnaire doit décider."
        ),
        error_state="needs_human_review",
    )
