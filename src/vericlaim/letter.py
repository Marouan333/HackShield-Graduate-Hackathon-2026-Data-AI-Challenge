"""Draft letter to the policyholder, in French, from a decision and the evidence it cites.

The letter reads only the evidences whose id is in decision.citations. A value that is not cited
is never written, and a cited value missing from the store is left out rather than guessed.
A claim under review gets a neutral letter: no signal, score or suspicion is ever mentioned.
"""

from vericlaim.models import Decision, EvidenceStore

UNREADABLE_STATES = {"invalid_input", "low_quality", "extraction_failed"}

OPENING = "Madame, Monsieur,"
CLOSING = (
    "Nous vous prions d'agréer, Madame, Monsieur, l'expression de nos salutations distinguées.\n\n"
    "Le service sinistres automobile"
)
REVIEW_NOTE = (
    "Ce projet a été préparé automatiquement à partir de la décision et des pièces citées. "
    "Il doit être relu par un gestionnaire avant tout envoi."
)


def euros(amount: float) -> str:
    """1550 -> '1 550,00 EUR'."""
    whole, cents = f"{amount:,.2f}".split(".")
    return f"{whole.replace(',', ' ')},{cents} EUR"


def french_date(iso: str) -> str:
    """'2026-11-17' -> '17/11/2026'; anything else is returned as it is."""
    parts = iso.split("-")
    return "/".join(reversed(parts)) if len(parts) == 3 else iso


def _cited(decision: Decision, store: EvidenceStore) -> dict:
    cited = set(decision.citations)
    return {e.evidence_id: e for e in store.evidences if e.evidence_id in cited}


def _value(cited: dict, evidence_id: str):
    evidence = cited.get(evidence_id)
    return evidence.attributes.get("value") if evidence else None


def _policy_line(cited: dict) -> list[str]:
    terms = cited.get("ev-policy-terms")
    if terms and terms.source_ref and terms.source_ref.startswith("policy:"):
        return [f"Contrat : {terms.source_ref.removeprefix('policy:')}"]
    return []


def _incident_phrase(cited: dict) -> str:
    date = _value(cited, "ev-form-incident-date")
    return (
        f"le sinistre survenu le {french_date(date)}"
        if date
        else "le sinistre que vous nous avez déclaré"
    )


def _covered(decision: Decision, cited: dict) -> list[str]:
    lines = [
        (
            f"Nous avons le plaisir de vous informer que {_incident_phrase(cited)} est pris en charge "
            "au titre de la garantie dommages de collision de votre contrat (clause C-01)."
        )
    ]
    estimate = _value(cited, "ev-pdf-estimate-amount")
    terms = cited.get("ev-policy-terms")
    deductible = terms.attributes.get("deductible_eur") if terms else None
    details = []
    if estimate is not None:
        details.append(f"- Montant du devis de réparation : {euros(estimate)}")
    if deductible is not None and "C-05" in decision.citations:
        details.append(
            f"- Franchise prévue par votre contrat (clause C-05) : {euros(deductible)}"
        )
    if decision.eligible_amount_eur is not None:
        details.append(
            f"- Montant pris en charge : {euros(decision.eligible_amount_eur)}"
        )
    if details:
        lines.append("\n".join(details))
    lines.append(
        "Le règlement interviendra selon les modalités prévues par votre contrat."
    )
    return lines


def _not_covered(decision: Decision, cited: dict) -> list[str]:
    if "C-02" in decision.citations:
        reason = (
            f"Après examen, {_incident_phrase(cited)} relève d'une panne mécanique. "
            "Les dommages résultant d'une panne mécanique sont exclus des garanties de votre contrat "
            "(clause C-02). Nous ne pouvons donc pas le prendre en charge."
        )
    else:
        terms = cited.get("ev-policy-terms")
        period = ""
        if (
            terms
            and terms.attributes.get("effective_from")
            and terms.attributes.get("effective_to")
        ):
            period = (
                f", valable du {french_date(terms.attributes['effective_from'])}"
                f" au {french_date(terms.attributes['effective_to'])}"
            )
        clause = " (clause C-01)" if "C-01" in decision.citations else ""
        reason = (
            f"Après examen, {_incident_phrase(cited)} se situe en dehors de la période de validité "
            f"de votre contrat{period}{clause}. Nous ne pouvons donc pas le prendre en charge."
        )
    return [
        reason,
        (
            "Si vous disposez d'éléments nouveaux, vous pouvez demander un réexamen de votre dossier "
            "en répondant à ce courrier."
        ),
    ]


def _missing_documents(cited: dict) -> list[str]:
    missing = []
    has_damage_photo = any(
        e.source_type == "image" and e.attributes.get("damage_visible") is True
        for e in cited.values()
    )
    if not has_damage_photo:
        missing.append("- une photo nette montrant les dommages du véhicule ;")
    if "ev-pdf-estimate-amount" not in cited:
        missing.append("- le devis de réparation établi par votre garage.")
    return missing


def _under_review(decision: Decision, cited: dict) -> list[str]:
    date = _value(cited, "ev-form-incident-date")
    about = (
        f" concernant le sinistre survenu le {french_date(date)}"
        if date
        else " de sinistre"
    )
    lines = [
        (
            f"Nous accusons réception de votre déclaration{about}. "
            "Votre dossier fait l'objet d'un examen par un gestionnaire avant toute décision."
        )
    ]
    if decision.decision == "undetermined" and "C-03" in decision.citations:
        missing = _missing_documents(cited)
        if missing:
            lines.append(
                "Pour poursuivre l'instruction de votre dossier, merci de nous adresser "
                "(clause C-03) :\n" + "\n".join(missing)
            )
    else:
        lines.append(
            "Le gestionnaire pourra vous contacter pour obtenir des précisions. "
            "Nous reviendrons vers vous dès que l'examen sera terminé."
        )
    return lines


def _unreadable() -> list[str]:
    return [
        "Nous accusons réception de votre déclaration de sinistre.",
        (
            "Une pièce jointe de votre dossier n'a pas pu être exploitée : fichier manquant, illisible "
            "ou dans un format que nous ne pouvons pas lire. Merci de nous la transmettre à nouveau "
            "afin que nous puissions examiner votre demande."
        ),
    ]


def render(decision: Decision, store: EvidenceStore) -> str:
    cited = _cited(decision, store)
    if decision.error_state in UNREADABLE_STATES:
        body = _unreadable()
    elif decision.route != "automatic":
        body = _under_review(decision, cited)
    elif decision.decision == "covered":
        body = _covered(decision, cited)
    elif decision.decision == "not_covered":
        body = _not_covered(decision, cited)
    else:
        body = _under_review(decision, cited)
    header = [
        "PROJET DE COURRIER",
        REVIEW_NOTE,
        "",
        f"Dossier : {decision.claim_id}",
        *_policy_line(cited),
        "Objet : votre déclaration de sinistre automobile",
    ]
    return "\n".join([*header, "", OPENING, "", "\n\n".join(body), "", CLOSING]) + "\n"
