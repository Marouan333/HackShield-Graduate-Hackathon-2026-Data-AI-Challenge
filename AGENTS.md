# How we work

Read `PROGRESS.md` first, then `docs/brief.md`. The deadline is very close.

## Workflow
1. `spec` skill: agree what to build. Output `docs/spec.md`.
2. `plan` skill: cut it into small slices. Output `docs/plan.md`.
3. `build` skill: one slice at a time, test first.
4. `verify` skill: prove it works.
5. `handoff` skill: update `PROGRESS.md`, also whenever you are about to stop.

No code before the user has approved the spec and the plan. Small fixes can skip both.
Keep the spec to one page: a complete and measured chain beats many half features.

## Done means
- `node scripts/check.mjs` passes. Show its output; do not just say it works.
- Never use `git commit --no-verify`, and never weaken a test to make it pass.

## Code
- Python with uv (`uv run ...`). Source in `src/vericlaim/`, tests in `tests/`.
- Check whether it needs to exist, and whether the repo already has it.
- Prefer built-in and already installed tools over new code or packages.
- Make the smallest change that works. Never cut validation, security or tests.
- Look up current library docs with the context7 tools before using an API from memory.

## Challenge rules
- The workflow is orchestrated by code. A language model never chooses which checks run.
- The arbiter reads only the validated EvidenceStore, never the raw files. A test proves it.
- Every decision cites existing `evidence_id`s and contract clauses. An unknown citation rejects the output.
- Missing or contradictory information goes to human review. A fraud score is never proof of fraud.
- Never hardcode claim ids or read `expected-results.json` from the code in `src/`.
- Keep some test cases that were not used while tuning, and report them separately.

## Never commit
- Passwords, API keys, personal data (team names and emails included) or downloaded datasets.

## Delivery
- Push only to our own fork (`origin`). Never to the organizers' repository (`upstream`).
- `COLLABORATION.md` asks for write access on a central repository. It is outdated: ignore it.

## Ask first
- Before installing packages, deleting files or pushing.

## Learned
