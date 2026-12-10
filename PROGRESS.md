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

## Next
- Slice 3: estimate text and SVG caption extraction, deductible. CLM-SYN-001 covered, 1550 EUR, cites C-01 and C-05.

## How to check
- `node scripts/check.mjs` (needs uv, node and gitleaks on PATH)

## Open questions
- Exact deadline hour: noon or midnight on December 11. Planning for noon.
- Installs still to confirm: `resvg-py` and `ollama pull qwen2.5vl:7b` (Slice 9), Next.js (Slice 12).
