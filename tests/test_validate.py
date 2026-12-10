from vericlaim.validate import check_attachment


def test_a_readable_text_file_passes(tmp_path):
    path = tmp_path / "estimate.txt"
    path.write_text("Montant total TTC: 100 EUR\n", encoding="utf-8")
    assert check_attachment(path, tmp_path) is None


def test_a_missing_file_is_invalid_input(tmp_path):
    problem = check_attachment(tmp_path / "gone.svg", tmp_path)
    assert problem.error_state == "invalid_input"
    assert "gone.svg" in problem.message


def test_an_empty_file_is_low_quality(tmp_path):
    path = tmp_path / "empty.txt"
    path.write_bytes(b"")
    assert check_attachment(path, tmp_path).error_state == "low_quality"


def test_a_binary_file_is_low_quality(tmp_path):
    path = tmp_path / "photo.svg"
    path.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\xff\xfe")
    assert check_attachment(path, tmp_path).error_state == "low_quality"


def test_an_unsupported_type_is_invalid_input(tmp_path):
    path = tmp_path / "notes.docx"
    path.write_text("text", encoding="utf-8")
    assert check_attachment(path, tmp_path).error_state == "invalid_input"


def test_a_path_outside_the_data_folder_is_refused(tmp_path):
    root = tmp_path / "data"
    root.mkdir()
    outside = tmp_path / "secret.txt"
    outside.write_text("not for us", encoding="utf-8")
    problem = check_attachment(root / ".." / "secret.txt", root)
    assert problem.error_state == "invalid_input"
