"""Command line: `vericlaim run <claims.json> [--out results]`."""

import argparse
import sys
from pathlib import Path

from vericlaim.pipeline import run_claims

DECISION = {
    "covered": "couvert",
    "not_covered": "non couvert",
    "undetermined": "indéterminé",
}
ROUTE = {
    "automatic": "automatique",
    "human_review": "revue humaine",
    "fraud_review": "revue fraude",
}
RISK = {"low": "faible", "medium": "moyen", "high": "élevé", "unknown": "inconnu"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="vericlaim", description="Explainable auto claim decisions."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Process every claim in a claims.json file.")
    run.add_argument(
        "claims",
        type=Path,
        help="Path to claims.json (policies.json must sit next to it).",
    )
    run.add_argument(
        "--out",
        type=Path,
        default=Path("results"),
        help="Output folder (default: results).",
    )
    run.add_argument(
        "--vision",
        action="store_true",
        help="Judge photos with the local vision model (Ollama); the caption reading stays as a check.",
    )
    run.add_argument(
        "--llm",
        action="store_true",
        help="Read estimates the rules cannot parse with the local text model (Ollama).",
    )
    args = parser.parse_args(argv)
    # French accents: write UTF-8 even where Windows would pick an old code page.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    for d in run_claims(args.claims, args.out, vision=args.vision, llm=args.llm):
        print(
            f"{d.claim_id} : {DECISION[d.decision]} [{d.decision}] | {ROUTE[d.route]} [{d.route}]"
            f" | risque {RISK[d.fraud_risk]} | cite : {', '.join(d.citations) or '-'}"
        )
    print(f"Résultats écrits dans {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
