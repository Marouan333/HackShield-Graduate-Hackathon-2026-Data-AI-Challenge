"""Check an EvidenceStore against the official schema file."""

import json
from functools import cache
from pathlib import Path

from jsonschema import Draft202012Validator

SCHEMA_PATH = Path(__file__).parents[2] / "contracts" / "evidence-store.schema.json"


@cache
def _validator() -> Draft202012Validator:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def schema_errors(store: dict) -> list[str]:
    """Every schema violation as 'path: message'. An empty list means the store is valid."""
    errors = sorted(
        _validator().iter_errors(store), key=lambda e: list(e.absolute_path)
    )
    return [
        f"{'/'.join(map(str, e.absolute_path)) or '<root>'}: {e.message}"
        for e in errors
    ]
