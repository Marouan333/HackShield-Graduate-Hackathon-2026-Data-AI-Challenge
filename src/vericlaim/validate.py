"""Input checks that run before any extractor. A bad file becomes an error state, never a crash."""

from dataclasses import dataclass
from pathlib import Path

SUPPORTED_SUFFIXES = {".svg", ".txt"}
MAX_BYTES = 5_000_000


@dataclass(frozen=True)
class Problem:
    error_state: str  # invalid_input or low_quality
    message: str


def check_attachment(path: Path, data_root: Path) -> Problem | None:
    """Return the problem with one attachment, or None when an extractor may read it."""
    path = Path(path)
    name = path.name
    if not path.resolve().is_relative_to(Path(data_root).resolve()):
        return Problem(
            "invalid_input", f"La pièce {name} est en dehors du dossier de données."
        )
    if path.suffix.lower() not in SUPPORTED_SUFFIXES:
        return Problem(
            "invalid_input", f"La pièce {name} a un type de fichier non pris en charge."
        )
    if not path.is_file():
        return Problem("invalid_input", f"La pièce {name} est introuvable.")
    size = path.stat().st_size
    if size == 0:
        return Problem("low_quality", f"La pièce {name} est vide.")
    if size > MAX_BYTES:
        return Problem(
            "invalid_input", f"La pièce {name} est trop volumineuse pour être lue."
        )
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return Problem("low_quality", f"La pièce {name} n'est pas un texte lisible.")
    if "\x00" in text or not text.strip():
        return Problem("low_quality", f"La pièce {name} n'a aucun contenu lisible.")
    return None
