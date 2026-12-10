"""Cross-checks between pieces of evidence. Each contradiction names the evidence it rests on.

A check that lacks one of its two sides finds nothing: missing evidence is handled by clause C-03
(human review), never counted as a contradiction.
"""

import unicodedata
from dataclasses import dataclass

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
                f"The declared amount of {declared:g} EUR is {declared / estimate:.1f} times "
                f"the repair estimate of {estimate:g} EUR.",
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
                f"The repair estimate is dated {estimate_date}, before the declared incident "
                f"date {incident}.",
                ("ev-form-incident-date", "ev-pdf-estimate-date"),
            )
        )

    estimate_zone = value("ev-pdf-estimate-zone")
    if estimate_zone:
        for image in evidences:
            zone = (
                image.attributes.get("zone") if image.source_type == "image" else None
            )
            if zone and _plain(zone) not in _plain(estimate_zone):
                found.append(
                    Contradiction(
                        "damage_zone_mismatch",
                        f"The image {image.evidence_id} shows damage on '{zone}', which the "
                        f"repair estimate ('{estimate_zone}') does not mention.",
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
