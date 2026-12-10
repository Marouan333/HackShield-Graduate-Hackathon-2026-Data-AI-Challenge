# Plan: VeriClaim

Source: `docs/spec.md` (approved). One slice at a time, test first, `node scripts/check.mjs` green after each.
A layer is committed and pushed to `origin` before the next layer starts.

## Conventions (from the repo)
- Python in `src/vericlaim/`, flat modules, Pydantic models, pytest in `tests/test_<module>.py`, ruff.
- CLI with stdlib `argparse`, entry point `vericlaim = "vericlaim.cli:main"` in `pyproject.toml`.
- Errors are values, not exceptions: every claim gets a Decision with `error_state` set (names from `ARCHITECTURE.md`).
- Labels are read only by `eval/` and `tests/`, never by `src/`. Ollama is called over its local HTTP API with stdlib `urllib` (no client package).

## Installs to confirm (ask first, per AGENTS.md)
| When | What | Why |
|---|---|---|
| Slice 1 | `jsonschema` (Python) | Validate the EvidenceStore against the official schema file, not a copy |
| Slice 9 | `resvg-py` (Python, binary wheel, no system libs) | Render SVG to PNG on Windows for the vision model |
| Slice 9 | `ollama pull qwen2.5vl:7b` (about 6 GB) | Vision model |
| Slice 12 | Next.js via `create-next-app` in `web/` | Review screen and dashboard |

## Layer 1: complete chain, rule-based, offline

**Slice 1: walking skeleton on CLM-SYN-004**
- Can do: `uv run vericlaim run data/synthetic-dataset/claims.json` writes `results/CLM-SYN-004.json` with `not_covered`, cites C-02.
- Files: `models.py` (Claim, Policy, Evidence, EvidenceStore, Decision), `loader.py`, `extract.py` (form only), `evidence.py` (build and schema check), `arbiter.py`, `pipeline.py`, `cli.py`, `pyproject.toml`.
- Tests: `test_pipeline.py` (CLM-SYN-004 result), `test_arbiter.py` (arbiter is a pure function of the EvidenceStore and runs with the `data/` folder renamed away).
- Risk: the arbiter must take no path and no raw object. Its signature takes only `EvidenceStore` and the clause catalog.

**Slice 2: contract clauses and citation checker**
- Can do: decisions cite clauses parsed from the contract file. An invented `ev-` id or `C-99` gives `citation_invalid` and human review.
- Files: `contract.py`, `citations.py`, `pipeline.py`.
- Tests: `test_contract.py` (5 clauses parsed), `test_citations.py` (unknown evidence id and unknown clause both rejected).

**Slice 3: estimate and image caption extraction, deductible**
- Can do: CLM-SYN-001 is `covered`, automatic, eligible 1550 EUR, cites C-01 and C-05 plus its evidence ids.
- Files: `extract.py` (estimate text: amount, date, zone; SVG title and desc), `arbiter.py`.
- Tests: `test_extract.py` (fields from `repair-estimate.txt` and each SVG), `test_pipeline.py` (CLM-SYN-001).

**Slice 4: validation, error states, missing evidence**
- Can do: CLM-SYN-002 goes to human review, coverage undetermined, cites C-03. Missing file gives `invalid_input`, empty or binary file gives `low_quality`, and neither crashes.
- Files: `validate.py`, `pipeline.py`, `arbiter.py`.
- Tests: `test_validate.py`, `test_pipeline.py` (CLM-SYN-002, deleted attachment, unreadable attachment on temp copies).

**Slice 5: fraud signals and consistency**
- Can do: CLM-SYN-003 goes to fraud review with high risk, contradictions listed, cites C-01 and C-04, and the wording never accuses.
- Files: `fraud.py` (named weighted signals citing evidence, thresholds as constants), `consistency.py`, `arbiter.py`.
- Tests: `test_fraud.py` (each signal on and off; score bounds; no word "fraudulent" in the explanation), `test_pipeline.py` (CLM-SYN-003; date perturbation flips a signal).

**Slice 6: Layer 1 closing**
- Can do: all 4 cases match the expected results. `results/example-decision.json` is written, and the README explains install and run.
- Files: `tests/test_synthetic_cases.py` (reads `expected-results.json`), `README.md`, `results/`.
- Then commit and push Layer 1.

## Layer 2: multimodal and measured

**Slice 7: seeded generator and evaluation**
- Can do: `uv run python eval/generate.py --seed dev|test` writes about 30 labeled claims per split. `uv run python eval/evaluate.py --split dev` writes `results/metrics.json` and `metrics.md`.
- Metrics: decision accuracy, human review rate, fraud precision, recall and F1, confusion matrix, errors per stage, latency mean and p95, cost per claim.
- Tests: `test_metrics.py` (metric functions on tiny known inputs), generator determinism per seed.
- Risk: the test split is generated and scored once, at the end of Layer 2, and reported apart.

**Slice 8: perturbation suite**
- Can do: `eval/perturb.py` runs missing file, changed date, unreadable file, invented citation, and instructions hidden in the estimate text. Each outcome is reported in `metrics.md`.
- Tests: `test_perturbations.py` (none ends in a crash or an automatic decision; the hidden instruction changes nothing).

**Slice 9: real vision**
- Can do: images are rendered to PNG and read by `qwen2.5vl:7b`. Zone and severity become image evidence, and conflicts with the form or the estimate become consistency issues. Without Ollama the caption is used and the evidence records `fallback`.
- Files: `vision.py`, `consistency.py`.
- Tests: `test_vision.py` with a fake HTTP client (parse, invalid JSON, timeout leading to fallback); a live test marked `ollama`, skipped when the server is down.
- Risk: the model sees one image only, and its text is data; malformed output is rejected, not repaired by guessing.

**Slice 10: optional LLM text extraction**
- Can do: `--llm` extracts estimate fields with `llama3.1:8b`; output must pass the schema or the rule extractor is used. `evaluate.py --llm` compares both.
- Files: `llm.py`, `extract.py`.
- Tests: `test_llm.py` (fake client; schema failure leads to fallback; injected instruction ignored).

**Slice 11: Layer 2 closing**: run the test split once with and without vision and LLM, write the numbers in `metrics.md`, then commit and push Layer 2.

## Layer 3: demonstration

**Slice 12: review screen, read-only**
- Can do: `npm --prefix web run dev` shows the queue on the left and the detail on the right (decision, explanation, evidence table, clauses, signals), in French.
- Files: `web/` (Next.js app; server-side loader reading `results/*.json`), `package.json` build step extended to build `web/`.
- Tests: `node --test` on the loader (reads all decisions, rejects a malformed file).

**Slice 13: reviewer actions**
- Can do: on `human_review` and `fraud_review` claims, choose covered, not covered or request documents, with a required note. Each action is appended to `results/review-log.jsonl`.
- Files: `web/app/api/review/route.ts`, the detail view.
- Tests: `node --test` (rejects automatic-route claims, rejects an empty note, appends without changing the decision file).
- Risk: the write path is fixed server-side; the client never sends a path.

**Slice 14: evaluation dashboard**: a page built from `results/metrics.json`: accuracy, review rate, fraud P/R/F1, confusion matrix, latency, perturbations. Test: loader test on a sample metrics file.

**Slice 15: draft decision letter**
- Can do: each decision has a French letter in `results/letters/`, built from a template, shown on the detail view.
- Files: `letter.py`, the detail view.
- Tests: `test_letter.py` (only cited evidence appears; fraud review wording is neutral).
- Then commit and push Layer 3.

## After the slices (deliverables, not features)
README final, PDF report (`docs/report.md` outline; team table only in `private/`), 5 to 8 minute demo.

## Coverage of the spec "What it does"
1: S1 | 2: S4 | 3: S1, S3 | 4: S1 | 5: S2 | 6: S5 | 7: S5 | 8: S1, S3 | 9: S2 | 10: S6 | 11: S9 | 12: S10 | 13: S7 | 14: S7, S8 | 15: S12 | 16: S13 | 17: S14 | 18: S15
