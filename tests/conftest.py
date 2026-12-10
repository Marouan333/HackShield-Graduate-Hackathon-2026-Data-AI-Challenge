import shutil
from pathlib import Path

import pytest

DATA = Path(__file__).parents[1] / "data"


@pytest.fixture
def dataset(tmp_path):
    """A private copy of the synthetic data, so tests can delete or alter files freely."""
    for name in ("synthetic-dataset", "sample-claim"):
        shutil.copytree(DATA / name, tmp_path / "data" / name)
    return tmp_path / "data" / "synthetic-dataset" / "claims.json"
