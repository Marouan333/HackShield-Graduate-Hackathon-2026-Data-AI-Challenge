"""Turn raw inputs into evidence. Each function reads only its own source."""

import html
import re
from pathlib import Path

from vericlaim import fr
from vericlaim.models import Claim, Evidence, Policy


def from_form(claim: Claim) -> list[Evidence]:
    ref = f"claim:{claim.claim_id}"
    incident = claim.incident
    return [
        Evidence(
            evidence_id="ev-form-incident-date",
            source_type="form",
            source_ref=ref,
            claim=f"Sinistre déclaré le {fr.french_date(incident.date)}.",
            confidence=1.0,
            attributes={"field": "incident_date", "value": incident.date},
        ),
        Evidence(
            evidence_id="ev-form-incident-type",
            source_type="form",
            source_ref=ref,
            claim=f"Type de sinistre déclaré : {fr.incident_type(incident.type)}.",
            confidence=1.0,
            attributes={"field": "incident_type", "value": incident.type},
        ),
        Evidence(
            evidence_id="ev-form-description",
            source_type="form",
            source_ref=ref,
            claim=f"Description du sinistre déclarée par l'assuré : « {incident.description} »",
            confidence=1.0,
            attributes={"field": "description", "value": incident.description},
        ),
        Evidence(
            evidence_id="ev-form-amount",
            source_type="form",
            source_ref=ref,
            claim=f"Le montant estimé déclaré par l'assuré est de {claim.estimated_amount_eur:g} EUR.",
            confidence=1.0,
            attributes={
                "field": "estimated_amount_eur",
                "value": claim.estimated_amount_eur,
            },
        ),
    ]


def from_policy(policy: Policy) -> list[Evidence]:
    return [
        Evidence(
            evidence_id="ev-policy-terms",
            source_type="contract",
            source_ref=f"policy:{policy.policy_id}",
            claim=(
                f"Le contrat {policy.policy_id} ({policy.product}) est valable du "
                f"{fr.french_date(policy.effective_from)} au {fr.french_date(policy.effective_to)}, "
                f"garanties : {fr.coverage(policy.coverage)} ; franchise de {policy.deductible_eur:g} EUR."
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


# --- Repair estimate (text document) -----------------------------------------------------------

ESTIMATE_FIELDS = {
    "amount": re.compile(
        r"^\s*Montant total TTC\s*:\s*([\d .,]+?)\s*EUR\s*$",
        re.IGNORECASE | re.MULTILINE,
    ),
    "date": re.compile(
        r"^\s*Date du devis\s*:\s*(\d{4}-\d{2}-\d{2})\s*$", re.IGNORECASE | re.MULTILINE
    ),
    "zone": re.compile(r"^\s*Zone\s*:\s*(.+?)\s*$", re.IGNORECASE | re.MULTILINE),
}


def _amount(raw: str) -> float:
    return float(raw.replace(" ", "").replace(",", "."))


def from_estimate(path: Path, ref: str) -> list[Evidence]:
    """Fields of a repair estimate. A field that is not found gives no evidence (never a guess)."""
    text = Path(path).read_text(encoding="utf-8")
    found = {
        name: m.group(1)
        for name, rx in ESTIMATE_FIELDS.items()
        if (m := rx.search(text))
    }
    evidences = []
    if "amount" in found:
        amount = _amount(found["amount"])
        evidences.append(
            Evidence(
                evidence_id="ev-pdf-estimate-amount",
                source_type="pdf",
                source_ref=f"{ref}#Montant total TTC",
                claim=f"Le devis de réparation indique un total de {amount:g} EUR.",
                confidence=0.99,
                attributes={"field": "estimate_amount_eur", "value": amount},
            )
        )
    if "date" in found:
        evidences.append(
            Evidence(
                evidence_id="ev-pdf-estimate-date",
                source_type="pdf",
                source_ref=f"{ref}#Date du devis",
                claim=f"Le devis de réparation est daté du {fr.french_date(found['date'])}.",
                confidence=0.99,
                attributes={"field": "estimate_date", "value": found["date"]},
            )
        )
    if "zone" in found:
        evidences.append(
            Evidence(
                evidence_id="ev-pdf-estimate-zone",
                source_type="pdf",
                source_ref=f"{ref}#Zone",
                claim=f"Le devis de réparation porte sur : « {found['zone']} ».",
                confidence=0.95,
                attributes={"field": "estimate_zone", "value": found["zone"]},
            )
        )
    return evidences


# --- Images: SVG caption reader (rule-based fallback for the vision model) --------------------

SVG_TEXT = {
    tag: re.compile(rf"<{tag}\b[^>]*>(.*?)</{tag}>", re.DOTALL | re.IGNORECASE)
    for tag in ("title", "desc")
}
NO_DAMAGE = re.compile(r"sans dommage|intact", re.IGNORECASE)
DAMAGE = re.compile(r"dommage|zone rouge|enfonc|rayure", re.IGNORECASE)
ZONE = re.compile(r"\bsur (?:la |le |les |l')(.+?)\s*\.?\s*$", re.IGNORECASE)


def from_image(path: Path, ref: str) -> list[Evidence]:
    """Read the title and description embedded in a synthetic SVG. Regex, not an XML parser: no entity expansion."""
    raw = Path(path).read_text(encoding="utf-8")
    parts = {
        tag: html.unescape(m.group(1).strip())
        for tag, rx in SVG_TEXT.items()
        if (m := rx.search(raw))
    }
    caption = " ".join(parts.values())
    damage_visible = bool(DAMAGE.search(caption)) and not NO_DAMAGE.search(caption)
    zone_match = ZONE.search(parts.get("desc", ""))
    zone = zone_match.group(1) if zone_match and damage_visible else None
    stem = re.sub(r"[^a-z0-9]+", "-", Path(ref).stem.lower()).strip("-")
    seen = (
        f"montre un dommage visible sur la zone « {zone} »"
        if zone
        else (
            "montre un dommage visible"
            if damage_visible
            else "ne montre pas de dommage notable"
        )
    )
    return [
        Evidence(
            evidence_id=f"ev-image-{stem}",
            source_type="image",
            source_ref=ref,
            claim=f"L'image {ref} {seen}.",
            confidence=0.8 if caption else 0.3,
            attributes={
                "damage_visible": damage_visible,
                "zone": zone,
                "caption": caption,
                "method": "svg_caption",
            },
        )
    ]
