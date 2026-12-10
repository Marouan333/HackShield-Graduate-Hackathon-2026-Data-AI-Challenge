"""Parse contract clauses from the policy Markdown files.

A clause starts at a heading `## Clause C-xx - Title` and runs until the next heading.
"""

import re
from pathlib import Path

from pydantic import BaseModel

HEADING = re.compile(r"^#+\s+Clause\s+(C-\d+)\s+-\s+(.+?)\s*$")
ANY_HEADING = re.compile(r"^#+\s")


class Clause(BaseModel):
    clause_id: str
    title: str
    text: str
    source: str


def parse_clauses(markdown: str, source: str) -> dict[str, Clause]:
    clauses: dict[str, Clause] = {}
    current: tuple[str, str] | None = None
    body: list[str] = []

    def close():
        if current:
            clause_id, title = current
            clauses[clause_id] = Clause(
                clause_id=clause_id,
                title=title,
                text="\n".join(body).strip(),
                source=source,
            )

    for line in markdown.splitlines():
        match = HEADING.match(line)
        if match or ANY_HEADING.match(line):
            close()
            current, body = (match.groups() if match else None), []
        elif current:
            body.append(line)
    close()
    return clauses


def load_clauses(contracts_dir: Path) -> dict[str, Clause]:
    clauses: dict[str, Clause] = {}
    for path in sorted(Path(contracts_dir).glob("*.md")):
        clauses.update(
            parse_clauses(path.read_text(encoding="utf-8"), source=path.name)
        )
    return clauses
