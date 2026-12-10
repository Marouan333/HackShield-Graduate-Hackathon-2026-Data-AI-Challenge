"""Fraud score: a weighted sum of named signals. A signal is a reason to look, never proof (clause C-04)."""

from vericlaim.consistency import Contradiction
from vericlaim.models import Fraud

# Weights are fixed in code and documented. Two independent signals reach high risk (>= 0.6).
WEIGHTS = {
    "amount_far_above_estimate": 0.45,
    "estimate_dated_before_incident": 0.45,
    "damage_zone_mismatch": 0.3,
}

# The evidence each signal rests on, so a decision can cite it.
SIGNAL_EVIDENCE = {
    "amount_far_above_estimate": ("ev-form-amount", "ev-pdf-estimate-amount"),
    "estimate_dated_before_incident": ("ev-form-incident-date", "ev-pdf-estimate-date"),
    "damage_zone_mismatch": ("ev-pdf-estimate-zone",),
}


def score(contradictions: list[Contradiction]) -> Fraud:
    signals = list(dict.fromkeys(c.code for c in contradictions))
    total = sum(WEIGHTS.get(code, 0.0) for code in signals)
    return Fraud(score=round(min(total, 1.0), 2), signals=signals)
