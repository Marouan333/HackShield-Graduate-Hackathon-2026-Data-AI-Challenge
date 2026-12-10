from vericlaim.contract import load_clauses, parse_clauses


def test_the_synthetic_contract_has_five_clauses(dataset):
    clauses = load_clauses(dataset.parent / "contracts")
    assert sorted(clauses) == ["C-01", "C-02", "C-03", "C-04", "C-05"]
    assert clauses["C-02"].title == "Mechanical failure"
    assert "excluded" in clauses["C-02"].text


def test_text_outside_a_clause_is_ignored():
    text = "# Title\n\nIntro text.\n\n## Clause C-07 - Glass\n\nGlass is covered.\n"
    clauses = parse_clauses(text, source="x.md")
    assert list(clauses) == ["C-07"]
    assert clauses["C-07"].text == "Glass is covered."
    assert clauses["C-07"].source == "x.md"
