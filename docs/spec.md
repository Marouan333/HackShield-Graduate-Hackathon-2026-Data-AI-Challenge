# VeriClaim: explainable auto claim decisions

## Problem
An auto claim arrives as a form, damage photos and a repair estimate. Someone must check coverage, find
contradictions and decide, and justify every decision with evidence and contract clauses. A wrong automatic
decision, or a fraud accusation without proof, is costly. The prototype must produce a traceable decision or
send the claim to a human.

## User
- Claim handler or fraud reviewer: decides the claims the system flags.
- Jury (`EVALUATOR_GUIDE.md`): runs the 4 synthetic cases and one perturbation, then checks traceability on a random decision.

## Evidence
- `docs/brief.md`, `EVALUATOR_GUIDE.md`, `RESULTS_EXPECTATIONS.md`, `ARCHITECTURE.md`, `data/synthetic-dataset/`.
- CLM-SYN-003 contradictions exist in the data: the estimate says 1850 EUR but the claim says 9800 EUR, and the estimate is dated 2026-11-18, before the 2026-11-25 incident.
- Assumption: the jury may run without Ollama. Test: a fresh clone with `--no-llm` passes the 4 cases.
- Assumption: deadline is Dec 11, 12:00 Morocco time (`docs/brief.md`).

## Success measure
- 4 of 4 synthetic cases match the expected decision, route, risk level and required clauses.
- 0 decisions with an invalid citation. The arbiter test passes with the raw files deleted.
- Held-out test split (separate seed, run once, reported apart from dev): decision accuracy, human review rate,
  fraud precision, recall, F1, confusion matrix, errors per stage, latency (mean and p95), cost per claim.
- Every perturbation (missing file, changed date, unreadable file, invented citation, instructions hidden in a
  document) ends in a named error state or human review, never in a crash or an automatic decision.
- `node scripts/check.mjs` passes.

## What it does
Layer 1: complete chain, rule-based, offline
1. `uv run vericlaim run <claims.json>` writes one decision JSON per claim to `results/`.
2. Validation: unknown policy, missing or unsupported attachment gives `invalid_input`; unreadable file gives `low_quality`. The claim still gets an output.
3. Extractors turn the form, the estimate text and the SVG caption into evidence with an `ev-` id, source, text and confidence.
4. The EvidenceStore is checked against `contracts/evidence-store.schema.json`; failure gives `extraction_failed`.
5. Contract reasoner parses clauses `C-xx` from the contract file and selects them with code rules (policy dates, coverage type, exclusion, evidence present).
6. Fraud aggregator: named, weighted signals (amount mismatch, estimate dated before incident, damage zone mismatch, new policy), each citing evidence ids. Score 0 to 1, documented thresholds, worded as a signal, never as proof.
7. Consistency auditor sets `consistent`, `ambiguous` or `inconsistent` with the issues listed.
8. Blind arbiter receives only the validated EvidenceStore and clause ids. It returns decision, route, eligible amount (estimate minus deductible), confidence and explanation.
9. Citation checker: an `evidence_id` or clause that does not exist gives `citation_invalid`, rejects the output and routes it to human review.
10. `results/example-decision.json` follows `RESULTS_EXPECTATIONS.md`.

Layer 2: multimodal and measured
11. Vision: SVG rendered to PNG, `qwen2.5vl:7b` (Ollama) reports damaged zone and severity. Conflicts with the form and the estimate become consistency issues. Without Ollama it falls back to the SVG caption and records that.
12. Optional `--llm` text extraction with `llama3.1:8b`. Its output must pass the schema, or the rules are used. Measured against the rules.
13. Seeded generator: about 30 labeled claims per split (dev seed, test seed) from templates: covered, missing document, contradictions, exclusion, outside policy dates.
14. Perturbation suite and `eval` command write `results/metrics.json` and `results/metrics.md`.

Layer 3: demonstration
15. Next.js app on localhost reads `results/`. Queue on the left (claim, route badge, score); detail on the right (decision, explanation, evidence table, clauses, fraud signals, reviewer form). French copy, sober blue and white, no emojis.
16. Reviewer acts only on `human_review` and `fraud_review` claims: covered, not covered or request documents, note required. Appended to `results/review-log.jsonl`; the machine decision is never changed.
17. Evaluation dashboard page built from `results/metrics.json`.
18. Draft decision letter in French per claim, built from a template and the cited evidence only.

## Out of scope
Audio, VehiDE download and training, cloud LLM APIs, login, hosted deployment, real customer data,
an LLM choosing which checks run.

## Data
- Claim: claim_id, policy_id, incident (date, type, description), estimated_amount_eur, attachments, reported_by.
- Policy: policy_id, product, effective_from, effective_to, coverage, deductible_eur.
- Clause: clause_id, title, text (parsed from `contracts/auto-policy-synthetic.md`).
- EvidenceStore: as in the schema (evidences, fraud, consistency).
- Decision: claim_id, decision, route, fraud_score, fraud_signals, eligible_amount_eur, citations, confidence, needs_human_review, explanation, error_state, stage_timings_ms.
- ReviewAction (append-only): claim_id, action, note, timestamp, machine decision reference.
- Labels (`expected-results.json`, generated labels) are read only by evaluation code and tests, never by `src/`.

## Access
- Pipeline: reads `data/`, writes `results/`.
- Arbiter: reads only the validated EvidenceStore and clause catalog, with no file paths.
- Models: each sees only the attachment it extracts from. Their output is data: it cannot change routing or which checks run. Instructions inside documents are ignored (tested).
- Reviewer (local, no login): reads all claims, acts only on flagged ones, append-only.
- No secrets needed. `.env` stays out of git.

## Deployment
Local only. Python 3.11+ with uv, Ollama with `qwen2.5vl:7b` (download to confirm) and `llama3.1:8b`, Node for
Next.js. `--no-llm` runs the full chain without Ollama. Each layer is committed and pushed to `origin` before the next.
