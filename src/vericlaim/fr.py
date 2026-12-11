"""French wording shared by evidence, explanations and letters."""

COVERAGE = {
    "collision_damage": "dommages de collision",
    "theft": "vol",
    "third_party_liability": "responsabilité civile",
    "glass": "bris de glace",
}
INCIDENT_TYPE = {
    "collision": "collision",
    "mechanical_failure": "panne mécanique",
    "theft": "vol",
    "glass": "bris de glace",
}


def french_date(iso: str) -> str:
    """'2026-11-17' -> '17/11/2026'; anything else is returned as it is."""
    parts = str(iso).split("-")
    return "/".join(reversed(parts)) if len(parts) == 3 else str(iso)


def coverage(codes: list[str]) -> str:
    return ", ".join(COVERAGE.get(c, c) for c in codes)


def incident_type(code: str) -> str:
    return INCIDENT_TYPE.get(code, code)
