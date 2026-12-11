"""Cross-checks between pieces of evidence. Each contradiction names the evidence it rests on.

A check that lacks one of its two sides finds nothing: missing evidence is handled by clause C-03
(human review), never counted as a contradiction.
"""

import re
import unicodedata
from dataclasses import dataclass

from vericlaim.fr import french_date
from vericlaim.models import Consistency, Evidence

AMOUNT_RATIO_FLAG = 1.5  # declared amount above 1.5 times the estimate


@dataclass(frozen=True)
class Contradiction:
    code: str
    message: str
    evidence_ids: tuple[str, ...]


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return " ".join(
        "".join(c for c in decomposed if not unicodedata.combining(c)).lower().split()
    )


# Usual French wordings of the same car part or side, mapped to one form. Only words that
# name the same thing: a synonym never turns one side, position or part into another.
ZONE_SYNONYMS = {
    "portiere": "porte",
    "bouclier": "pare-chocs",
    "pare-choc": "pare-chocs",
    "parechoc": "pare-chocs",
    "parechocs": "pare-chocs",
    "coffre": "hayon",
    "garde-boue": "aile",
    "droit": "droite",
    "ar": "arriere",
    "av": "avant",
}
ZONE_FILLER = {"de", "du", "la", "le", "l", "les", "d", "moteur"}


def _zone_words(text: str) -> frozenset[str]:
    words = re.split(r"[\s']+", _plain(text))
    return frozenset(
        ZONE_SYNONYMS.get(w, w) for w in words if w and w not in ZONE_FILLER
    )


def _zone_named(image_zone: str, estimate_zone: str) -> bool:
    """True when one zone of the estimate names every word of the image zone."""
    wanted = _zone_words(image_zone)
    parts = re.split(r"\s+et\s+|[,;+/]", _plain(estimate_zone))
    return any(wanted <= _zone_words(part) for part in parts)


def find(evidences: list[Evidence]) -> list[Contradiction]:
    by_id = {e.evidence_id: e for e in evidences}

    def value(evidence_id):
        e = by_id.get(evidence_id)
        return None if e is None else e.attributes.get("value")

    found = []
    declared, estimate = value("ev-form-amount"), value("ev-pdf-estimate-amount")
    if declared is not None and estimate and declared > AMOUNT_RATIO_FLAG * estimate:
        found.append(
            Contradiction(
                "amount_far_above_estimate",
                f"Le montant déclaré de {declared:g} EUR vaut "
                f"{f'{declared / estimate:.1f}'.replace('.', ',')} fois le devis de réparation "
                f"de {estimate:g} EUR.",
                ("ev-form-amount", "ev-pdf-estimate-amount"),
            )
        )

    incident, estimate_date = (
        value("ev-form-incident-date"),
        value("ev-pdf-estimate-date"),
    )
    if incident and estimate_date and estimate_date < incident:
        found.append(
            Contradiction(
                "estimate_dated_before_incident",
                f"Le devis de réparation est daté du {french_date(estimate_date)}, avant la date "
                f"du sinistre déclarée ({french_date(incident)}).",
                ("ev-form-incident-date", "ev-pdf-estimate-date"),
            )
        )

    estimate_zone = value("ev-pdf-estimate-zone")
    if estimate_zone:
        for image in evidences:
            zone = (
                image.attributes.get("zone") if image.source_type == "image" else None
            )
            if zone and not _zone_named(zone, estimate_zone):
                found.append(
                    Contradiction(
                        "damage_zone_mismatch",
                        f"L'image {image.evidence_id} montre un dommage sur « {zone} », que le "
                        f"devis de réparation (« {estimate_zone} ») ne mentionne pas.",
                        (image.evidence_id, "ev-pdf-estimate-zone"),
                    )
                )
                break
    return found


def summarize(contradictions: list[Contradiction]) -> Consistency:
    if not contradictions:
        return Consistency(status="consistent", issues=[])
    return Consistency(
        status="inconsistent", issues=[c.message for c in contradictions]
    )
