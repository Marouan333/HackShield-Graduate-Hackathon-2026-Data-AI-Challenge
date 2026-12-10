"""Command line: `vericlaim run <claims.json> [--out results]`."""

import argparse
import sys
from pathlib import Path

from vericlaim.pipeline import run_claims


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

    for d in run_claims(args.claims, args.out, vision=args.vision, llm=args.llm):
        print(
            f"{d.claim_id}: {d.decision} / {d.route} / risk {d.fraud_risk} / cites {', '.join(d.citations) or '-'}"
        )
    print(f"Results written to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
