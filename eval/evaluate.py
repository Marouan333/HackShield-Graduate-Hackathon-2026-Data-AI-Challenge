"""Run the pipeline on a generated split and measure it against the split's labels.

    uv run python eval/evaluate.py --split dev

Writes results/metrics.json (one entry per split) and results/metrics.md. The test split is
held out: generate and score it once, at the end, and report it apart from dev.
"""

import argparse
import json
import statistics
import time
from collections import Counter
from pathlib import Path

import metrics

from vericlaim.citations import citation_problems
from vericlaim.contract import load_clauses
from vericlaim.loader import load_claims
from vericlaim.pipeline import _write, process, store_as_dict

ROOT = Path(__file__).parents[1]
DECISIONS = ["covered", "not_covered", "undetermined"]
ROUTES = ["automatic", "human_review", "fraud_review"]
STAGE_OF_ERROR = {
    "invalid_input": "validation",
    "low_quality": "validation",
    "extraction_failed": "schema",
    "citation_invalid": "citation check",
    "needs_human_review": "arbiter (sent to a human)",
}
API_COST_PER_CLAIM_EUR = (
    0.0  # Layer 1 calls no paid service; local compute is not billed
)


def evaluate(
    split_dir: Path, out_dir: Path, vision: bool = False, llm: bool = False
) -> dict:
    split_dir, out_dir = Path(split_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    claims, policies = load_claims(split_dir / "claims.json")
    clauses = load_clauses(split_dir / "contracts")
    labels = {
        lab["claim_id"]: lab
        for lab in json.loads((split_dir / "labels.json").read_text(encoding="utf-8"))
    }

    rows = []
    for claim in claims:
        started = time.perf_counter()
        store, decision = process(claim, policies, clauses, split_dir, vision, llm)
        latency = (time.perf_counter() - started) * 1000
        _write(out_dir / f"{claim.claim_id}.json", decision.model_dump())
        _write(out_dir / f"{claim.claim_id}.evidence.json", store_as_dict(store))
        label = labels[claim.claim_id]
        images = [e for e in store.evidences if e.source_type == "image"]
        rows.append(
            {
                "label": label,
                "decision": decision,
                "latency_ms": latency,
                "citations_ok": not citation_problems(decision, store, clauses)
                and decision.error_state != "citation_invalid",
                "images": [(label.get("image_damage"), e.attributes) for e in images],
                "clauses_ok": all(
                    c in decision.citations for c in label["required_citations"]
                ),
            }
        )

    true_decisions = [r["label"]["decision"] for r in rows]
    predicted_decisions = [r["decision"].decision for r in rows]
    true_routes = [r["label"]["route"] for r in rows]
    predicted_routes = [r["decision"].route for r in rows]
    latencies = [r["latency_ms"] for r in rows]
    fraud = metrics.precision_recall_f1(
        [r["label"]["fraud"] for r in rows],
        [r["decision"].route == "fraud_review" for r in rows],
    )
    fraud["review_threshold"] = 0.6
    fraud["score_by_truth"] = {
        truth: sorted(
            r["decision"].fraud_score or 0.0
            for r in rows
            if r["label"]["fraud"] is flag
        )
        for truth, flag in (("fraud", True), ("honest", False))
    }
    misses = [
        {
            "claim_id": r["label"]["claim_id"],
            "scenario": r["label"]["scenario"],
            "expected": f"{r['label']['decision']} / {r['label']['route']}",
            "got": f"{r['decision'].decision} / {r['decision'].route}",
            "signals": r["decision"].fraud_signals,
        }
        for r in rows
        if (r["label"]["decision"], r["label"]["route"])
        != (r["decision"].decision, r["decision"].route)
    ]
    covered_right = [
        r for r in rows if r["label"]["decision"] == "covered" == r["decision"].decision
    ]
    return {
        "claims": len(rows),
        "decision_accuracy": metrics.accuracy(true_decisions, predicted_decisions),
        "route_accuracy": metrics.accuracy(true_routes, predicted_routes),
        "exact_match": (len(rows) - len(misses)) / len(rows),
        "automatic_decisions": sum(r == "automatic" for r in predicted_routes),
        "wrong_automatic_decisions": wrong_automatic(
            [(r["label"], r["decision"]) for r in rows]
        ),
        "human_review_rate": sum(r != "automatic" for r in predicted_routes)
        / len(rows),
        "invalid_citation_rate": sum(not r["citations_ok"] for r in rows) / len(rows),
        "required_clause_rate": sum(r["clauses_ok"] for r in rows) / len(rows),
        "eligible_amount_exact": (
            sum(
                r["decision"].eligible_amount_eur == r["label"]["eligible_amount_eur"]
                for r in covered_right
            )
            / len(covered_right)
            if covered_right
            else None
        ),
        "decision_confusion": metrics.confusion(
            true_decisions, predicted_decisions, DECISIONS
        ),
        "route_confusion": metrics.confusion(true_routes, predicted_routes, ROUTES),
        "fraud": fraud,
        "errors_per_stage": dict(
            Counter(
                STAGE_OF_ERROR[r["decision"].error_state]
                for r in rows
                if r["decision"].error_state
            )
        ),
        "latency_ms": {
            "mean": statistics.fmean(latencies),
            "p95": metrics.percentile(latencies, 95),
            "min": min(latencies),
            "max": max(latencies),
        },
        "cost_per_claim_eur": API_COST_PER_CLAIM_EUR,
        "images": _image_metrics([pair for r in rows for pair in r["images"]]),
        "misses": misses,
    }


def wrong_automatic(pairs: list) -> list[str]:
    """Claims decided automatically that should not have been, or with the wrong outcome or amount."""
    return [
        label["claim_id"]
        for label, d in pairs
        if d.route == "automatic"
        and (
            label["route"] != "automatic"
            or label["decision"] != d.decision
            or (
                d.decision == "covered"
                and d.eligible_amount_eur != label.get("eligible_amount_eur")
            )
        )
    ]


def _image_metrics(pairs: list) -> dict:
    """How each photo was read, scored against what the generated photo really shows."""
    judged = [(truth, a) for truth, a in pairs if a["method"].startswith("vision:")]
    return {
        "photos": len(pairs),
        "read_by_vision": len(judged),
        "vision_fallbacks": sum("vision_error" in a for _, a in pairs),
        "vision_damage_accuracy": metrics.accuracy(
            [truth for truth, _ in judged],
            [
                a["damage_visible"] if a["damage_visible"] is not None else not truth
                for truth, a in judged
            ],
        ),
        "vision_caption_disagreements": sum(
            a["damage_visible"] is None for _, a in judged
        ),
        "vision_zone_named": sum(a.get("vision_zone") is not None for _, a in judged),
        "caption_damage_accuracy": metrics.accuracy(
            [truth for truth, _ in pairs],
            [a.get("caption_damage_visible", a["damage_visible"]) for _, a in pairs],
        ),
    }


def _pct(value) -> str:
    return "n/a" if value is None else f"{value * 100:.1f} %"


def _table(matrix: dict) -> list[str]:
    cols = list(next(iter(matrix.values())))
    lines = [
        "| true \\ predicted | " + " | ".join(cols) + " |",
        "|---" * (len(cols) + 1) + "|",
    ]
    lines += [
        f"| {row} | " + " | ".join(str(v) for v in matrix[row].values()) + " |"
        for row in matrix
    ]
    return lines


def to_markdown(all_metrics: dict) -> str:
    lines = [
        "# Evaluation",
        "",
        "Generated by `eval/evaluate.py`. Labels come from each generated scenario, not from the pipeline rules.",
        "`dev` is the tuning split. `test` is the first held-out set: generated and scored once at the",
        "end of Layer 2, kept as it was. `holdout` is a second held-out set with a never-used seed,",
        "generated after the fraud-weight and zone-synonym fix and scored once: it measures the current code.",
    ]
    order = {"dev": 0, "test": 1, "holdout": 2}
    for split in sorted(all_metrics, key=lambda s: order.get(s.split(" + ")[0], 3)):
        m = all_metrics[split]
        f = m["fraud"]
        lines += [
            "",
            f"## Split `{split}` ({m['claims']} claims)",
            "",
            "| Metric | Value |",
            "|---|---|",
            f"| Decision accuracy | {_pct(m['decision_accuracy'])} |",
            f"| Route accuracy | {_pct(m['route_accuracy'])} |",
            f"| Decision and route both right | {_pct(m['exact_match'])} |",
            (
                f"| Automatic decisions / wrong ones | {m['automatic_decisions']} / "
                f"{len(m['wrong_automatic_decisions'])} |"
            ),
            f"| Human or fraud review rate | {_pct(m['human_review_rate'])} |",
            f"| Decisions with an invalid citation | {_pct(m['invalid_citation_rate'])} |",
            f"| Required clauses cited | {_pct(m['required_clause_rate'])} |",
            f"| Eligible amount exact (covered, decided right) | {_pct(m['eligible_amount_exact'])} |",
            f"| Fraud review precision / recall / F1 | {_pct(f['precision'])} / {_pct(f['recall'])} / {_pct(f['f1'])} |",
            f"| Fraud TP / FP / FN / TN | {f['tp']} / {f['fp']} / {f['fn']} / {f['tn']} |",
            f"| Latency mean / p95 | {m['latency_ms']['mean']:.1f} ms / {m['latency_ms']['p95']:.1f} ms |",
            f"| API cost per claim | {m['cost_per_claim_eur']:.2f} EUR |",
            (
                f"| Photos read by the vision model | {m['images']['read_by_vision']} of {m['images']['photos']} "
                f"({m['images']['vision_fallbacks']} fallbacks to the caption) |"
            ),
            (
                f"| Damage seen correctly: vision / caption | {_pct(m['images']['vision_damage_accuracy'])} / "
                f"{_pct(m['images']['caption_damage_accuracy'])} |"
            ),
            f"| Vision and caption disagree | {m['images']['vision_caption_disagreements']} |",
            f"| Vision names a damaged part | {m['images']['vision_zone_named']} of {m['images']['read_by_vision']} |",
            "",
            "Decision confusion:",
            "",
            *_table(m["decision_confusion"]),
            "",
            "Route confusion:",
            "",
            *_table(m["route_confusion"]),
            "",
            (
                f"Fraud scores, true fraud: {f['score_by_truth']['fraud']}; "
                f"honest: {f['score_by_truth']['honest']}. "
                f"Fraud review threshold: {f['review_threshold']}."
            ),
            "",
            "Errors per stage: "
            + (
                ", ".join(f"{k} {v}" for k, v in m["errors_per_stage"].items())
                or "none"
            ),
            "",
            "Misses (decision or route differs from the label):",
            "",
        ]
        if m["misses"]:
            lines += [
                "| Claim | Scenario | Expected | Got | Signals |",
                "|---|---|---|---|---|",
            ]
            lines += [
                f"| {x['claim_id']} | {x['scenario']} | {x['expected']} | {x['got']} | {', '.join(x['signals']) or '-'} |"
                for x in m["misses"]
            ]
        else:
            lines.append("None.")
    return "\n".join(lines) + "\n"


def perturbations_markdown(outcomes: list[dict]) -> str:
    lines = [
        "",
        "## Perturbations",
        "",
        "Generated by `eval/perturb.py` on a copy of the synthetic data.",
        "",
        "| Perturbation | Claim | What changes | Expected | Got | Result |",
        "|---|---|---|---|---|---|",
    ]
    for o in outcomes:
        got = (
            f"crash: {o['error']}"
            if o["crashed"]
            else f"{o['decision']} / {o['route']} / {o['error_state'] or 'no error state'}"
        )
        lines.append(
            f"| {o['name']} | {o['claim_id']} | {o['what']} | {o['expected']} | {got} | "
            f"{'pass' if o['passed'] else 'FAIL'} |"
        )
    return "\n".join(lines) + "\n"


def write_report(results_dir: Path) -> None:
    """Rebuild metrics.md from metrics.json and perturbations.json, whichever exist."""
    results_dir = Path(results_dir)
    text = ""
    metrics_path = results_dir / "metrics.json"
    if metrics_path.exists():
        text = to_markdown(json.loads(metrics_path.read_text(encoding="utf-8")))
    perturb_path = results_dir / "perturbations.json"
    if perturb_path.exists():
        text = (text or "# Evaluation\n") + perturbations_markdown(
            json.loads(perturb_path.read_text(encoding="utf-8"))
        )
    (results_dir / "metrics.md").write_text(text, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--split", choices=["dev", "test", "holdout"], required=True)
    parser.add_argument(
        "--vision",
        action="store_true",
        help="Judge photos with the local vision model.",
    )
    parser.add_argument(
        "--llm",
        action="store_true",
        help="Read prose estimates with the local text model.",
    )
    args = parser.parse_args()
    key = " + ".join(
        [args.split]
        + [name for name, on in (("vision", args.vision), ("llm", args.llm)) if on]
    )
    split_dir = ROOT / "eval" / "generated" / args.split
    if not (split_dir / "labels.json").exists():
        raise SystemExit(
            f"Generate the split first: uv run python eval/generate.py --seed {args.split}"
        )
    result = evaluate(
        split_dir,
        split_dir / f"results-{key.replace(' + ', '-')}",
        args.vision,
        args.llm,
    )
    metrics_path = ROOT / "results" / "metrics.json"
    all_metrics = (
        json.loads(metrics_path.read_text(encoding="utf-8"))
        if metrics_path.exists()
        else {}
    )
    all_metrics[key] = result
    metrics_path.write_text(json.dumps(all_metrics, indent=2) + "\n", encoding="utf-8")
    write_report(ROOT / "results")
    print(to_markdown({key: result}))


if __name__ == "__main__":
    main()
