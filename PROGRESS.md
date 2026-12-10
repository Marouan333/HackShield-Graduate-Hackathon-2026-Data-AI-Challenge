# Progress

## Done
- Project folder prepared: challenge repository cloned, harness added, Python skeleton, brief written.
- Fork created and set as `origin`; branch `BRANCH_<Squad-Name>` pushed.
- `docs/spec.md` and `docs/plan.md` approved (15 slices, 3 layers).
- Slice 1: walking skeleton. `uv run vericlaim run data/synthetic-dataset/claims.json` writes a decision and an
  EvidenceStore per claim. CLM-SYN-004 is `not_covered`, cites C-02. The arbiter is tested blind (raw files deleted,
  file access forbidden). The EvidenceStore is checked against the official schema with `jsonschema`.
- Slice 2: clauses parsed from `contracts/*.md`. Every arbiter output goes through the citation checker: an unknown
  `ev-` id or clause, or a conclusion without both evidence and a clause, gives `citation_invalid` and human review.
- Slice 3: repair estimate (amount, date, zone) and SVG captions (damage, zone) become evidence. CLM-SYN-001 is
  covered, 1550 EUR after the deductible, cites C-01 and C-05. An incident outside the policy period is not covered (C-01).
- Slice 4: `validate.py` checks every attachment before extraction. Missing file, unsupported type, path outside
  `data/` or unknown policy gives `invalid_input`; empty or binary file gives `low_quality`; all go to human review
  without a crash. CLM-SYN-002 (no damage visible, no estimate) is undetermined, human review, cites C-03, and the
  explanation says missing evidence is not a sign of wrongdoing.
- Slice 5: `consistency.py` finds contradictions (declared amount above 1.5 times the estimate, estimate dated before
  the incident, image damage zone absent from the estimate), each citing its evidence. `fraud.py` sums fixed weights
  (0.45, 0.45, 0.3) into a score capped at 1. CLM-SYN-003 scores 0.9: fraud review, high risk, cites C-01 and C-04,
  and the explanation says the signals are not proof of fraud. Medium risk goes to human review. Moving CLM-SYN-001's
  incident date after the estimate date flips the date signal (tested).
  Design choice: fraud checks run only on claims the contract could pay. A refusal on contract terms (C-02 exclusion,
  outside the policy period) uses no contested document, so it gets no fraud score. Without this, CLM-SYN-004 would be
  flagged because it reuses the sample estimate (3100 vs 1850 EUR, estimate dated before the incident).
- All four synthetic cases now match `expected-results.json`.
- Slice 6 (Layer 1 closed): `tests/test_synthetic_cases.py` checks the four cases against `expected-results.json` on
  every run. `results/` holds the decision and EvidenceStore for each case, and `results/example-decision.json` is
  tested to equal the current output for CLM-SYN-001. README has a French section on install, run, results, how the
  chain decides, and limits, above the organizers' kit text.

## Next
- Push Layer 1 to `origin` (waiting for the user's yes).
- Slice 7: seeded generator (`eval/generate.py`) with dev and test splits, and `eval/evaluate.py` with the metrics
  from RESULTS_EXPECTATIONS.md.
- After regenerating `results/`, copy `results/CLM-SYN-001.json` to `results/example-decision.json` or the test fails.
- Decision explanations are in English; the jury reads French. Decide before the demo whether to translate them.

## How to check
- `node scripts/check.mjs` (needs uv, node and gitleaks on PATH)

## Open questions
- Exact deadline hour: noon or midnight on December 11. Planning for noon.
- Installs still to confirm: `resvg-py` and `ollama pull qwen2.5vl:7b` (Slice 9), Next.js (Slice 12).
