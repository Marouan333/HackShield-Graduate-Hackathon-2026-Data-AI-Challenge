from vericlaim.evidence import schema_errors


def store(**overrides):
    data = {
        "claim_id": "CLM-X",
        "domain": "auto",
        "evidences": [
            {
                "evidence_id": "ev-form-incident-date",
                "source_type": "form",
                "claim": "Incident on 2026-11-17",
                "confidence": 1.0,
            }
        ],
        "fraud": {"score": 0.0, "signals": []},
        "consistency": {"status": "consistent", "issues": []},
    }
    data.update(overrides)
    return data


def test_a_valid_store_has_no_schema_errors():
    assert schema_errors(store()) == []


def test_a_bad_evidence_id_is_rejected():
    bad = store(
        evidences=[
            {
                "evidence_id": "EV_1",
                "source_type": "form",
                "claim": "x",
                "confidence": 1.0,
            }
        ]
    )
    assert schema_errors(bad)


def test_a_missing_section_is_rejected():
    bad = store()
    del bad["fraud"]
    assert schema_errors(bad)
