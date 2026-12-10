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

## Next
- Slice 5: fraud signals and consistency. CLM-SYN-003 to fraud review, high risk, cites C-01 and C-04.
- Known gap until Slice 5: CLM-SYN-003 is wrongly covered automatically (no contradiction checks yet). Do not submit
  before Slice 5.

## How to check
- `node scripts/check.mjs` (needs uv, node and gitleaks on PATH)

## Open questions
- Exact deadline hour: noon or midnight on December 11. Planning for noon.
- Installs still to confirm: `resvg-py` and `ollama pull qwen2.5vl:7b` (Slice 9), Next.js (Slice 12).
