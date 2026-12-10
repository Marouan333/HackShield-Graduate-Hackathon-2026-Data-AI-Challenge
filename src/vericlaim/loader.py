"""Read the claim and policy files. policies.json sits next to claims.json."""

import json
from pathlib import Path

from vericlaim.models import Claim, Policy


def load_claims(claims_path: Path) -> tuple[list[Claim], dict[str, Policy]]:
    claims_path = Path(claims_path)
    claims = [Claim.model_validate(c) for c in _read(claims_path)]
    policies = {
        p["policy_id"]: Policy.model_validate(p)
        for p in _read(claims_path.parent / "policies.json")
    }
    return claims, policies


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))
