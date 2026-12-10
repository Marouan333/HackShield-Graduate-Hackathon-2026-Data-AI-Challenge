"""Turn raw inputs into evidence. Each function reads only its own source."""

import html
import re
from pathlib import Path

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
                claim=f"The repair estimate total is {amount:g} EUR.",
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
                claim=f"The repair estimate is dated {found['date']}.",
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
                claim=f"The repair estimate covers: {found['zone']}.",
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
        f"visible damage on {zone}"
        if zone
        else ("visible damage" if damage_visible else "no notable damage")
    )
    return [
        Evidence(
            evidence_id=f"ev-image-{stem}",
            source_type="image",
            source_ref=ref,
            claim=f"Image {ref} shows {seen}.",
            confidence=0.8 if caption else 0.3,
            attributes={
                "damage_visible": damage_visible,
                "zone": zone,
                "caption": caption,
                "method": "svg_caption",
            },
        )
    ]
