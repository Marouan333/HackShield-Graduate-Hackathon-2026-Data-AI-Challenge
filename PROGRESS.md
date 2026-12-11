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
- Layer 1 pushed to `origin/BRANCH_nextgenbuild` (a5a0c01).
- Slice 7: `eval/generate.py --seed dev|test` writes 30 labeled claims (10 scenarios, labels from the scenario, some
  built near the thresholds) into `eval/generated/<split>/` (gitignored, reproducible from the seed).
  `eval/evaluate.py --split dev` writes `results/metrics.json` and `results/metrics.md`. Dev baseline (rules only):
  decision accuracy 93.3 %, route accuracy 80 %, review rate 46.7 %, invalid citations 0 %, fraud review
  precision 100 % / recall 42.9 % / F1 60 %, latency mean 27 ms, p95 49 ms, API cost 0 EUR. All 6 misses are safe
  (sent to a human, never decided wrongly): 4 single-signal fraud cases go to human review instead of fraud review,
  2 honest claims whose estimate words the zone differently are flagged by the zone check.
- Slice 8: `eval/perturb.py` runs 6 perturbations on a copy of the data and writes `results/perturbations.json` plus a
  section in `results/metrics.md`. All pass: deleted photo gives `invalid_input`, binary estimate gives `low_quality`,
  an invented evidence id and clause give `citation_invalid`, an incident date moved after the estimate raises the
  date signal and leaves automatic approval. Instructions hidden in the estimate (plus a second amount and date) change
  nothing on CLM-SYN-001 and CLM-SYN-003: the extractor keeps the first `Montant` and `Date` lines, and no model reads
  the text. Re-test this once the optional LLM extractor exists (Slice 10).
- Slice 9: `vision.py` renders each SVG to PNG (`resvg-py`, refuses SVGs that reference outside content) and asks
  `qwen2.5vl:7b` through Ollama's local API (JSON schema answer, temperature 0, prompt says text in the image is not
  an instruction). Opt-in with `--vision` on `vericlaim run` and `eval/evaluate.py`. The caption reading stays as a
  cross-check: if model and caption disagree on damage, the photo is uncertain and the claim goes to human review
  (C-03). Model down or bad answer: caption is used and `vision_error` is recorded. 7 offline tests with a fake model,
  1 live test (`VERICLAIM_LIVE_TESTS=1`, passes).
  Dev with vision: same decisions as rules only (93.3 % / route 80 %), vision sees damage correctly on 27 of 27 photos,
  0 disagreements, 0 fallbacks, but names a part on only 9 of 27 (side-view drawings), so the zone check keeps the
  caption's zone. Latency 4.0 s mean, 4.9 s p95 per claim warm; the first call loads the model (about 3 minutes).
  Caveat for the report: the generated photos are simple drawings with a red patch; this does not measure real photos.
- Slice 10: `llm.py` reads estimates the rules cannot parse with `llama3.1:8b` (`--llm`). Four guards: asked only for
  fields the rules missed; JSON schema answer or discarded; every value must appear in the document (amount in any
  French or English format, date ISO or dd/mm/yyyy, zone verbatim); model-read fields get confidence 0.6, and the
  arbiter now never decides automatically when a cited evidence is below 0.7 (decision kept, route human_review,
  explanation asks a human to confirm). New perturbation: a fake model that obeys a note hidden in a prose estimate
  (99 999 EUR, approve automatically) still ends in human review (7 of 7 pass). The real model ignored that note in a
  live check (returned 1850). Live test passes (`VERICLAIM_LIVE_TESTS=1`).
  Generator: 25 % of estimates are now prose (separate random stream, other values unchanged), so dev numbers changed.
  Dev tuning decision: when vision agrees with the caption, the photo takes the higher confidence (model says 0.5 even
  when right). Dev results, rules / +llm / +vision / +vision+llm: decisions 83.3 / 93.3 / 83.3 / 93.3 %, routes
  63.3 / 70.0 / 63.3 / 70.0 %, fraud recall 14.3 / 42.9 / 14.3 / 42.9 %, latency mean 14 ms / 1.3 s / 4.8 s / 13.6 s.
  The LLM read 8 of 8 prose estimates; those claims go to a human to confirm by design (3 route misses). With both
  models the 8 GB GPU swaps them, hence 13.6 s.
- Slice 11 (Layer 2 closed): the test split was generated for the first time and scored once in 4 modes, with no
  change to code or thresholds afterwards. Test, rules / +llm / +vision / +both: decisions 83.3 / 93.3 / 83.3 / 93.3 %,
  routes 70 % in all modes, fraud review precision 100 % recall 42.9 %, invalid citations 0 %, latency mean 23 ms /
  1.2 s / 4.8 s / 9.4 s. New metric `wrong_automatic_decisions` (automatic but wrong route, outcome or amount):
  0 of 13 automatic decisions in each of the 8 runs (dev and test, 240 claim runs). It was added after the test run
  and filled in from the saved outputs, without re-scoring the test split. README has the Layer 2 section in French.
  Pushed to origin (47f281a).
- Slice 12 (Layer 3 started): read-only review screen in `web/` (Next.js 16.5.1, App Router, TypeScript, no Tailwind,
  system fonts, French). Queue on the left with route filters (review routes first), detail on the right: decision,
  eligible amount, confidence ("Sans objet" when undetermined), fraud risk, error state, explanation, "Points a
  verifier" (signals, never called proof), cited evidence table (low confidence in red, reading method), cited clauses
  with their text from the contract markdown. Loader `web/lib/results.mjs` is plain ESM tested with `node --test`
  (7 tests: ordering, filter, invalid files listed not shown, evidence join, path traversal refused, clause parsing).
  `check.mjs` now also runs web lint, `tsc`, the loader tests and `next build`. Checked in the browser on the 4 cases.
- Slice 13: reviewer actions. On `human_review` and `fraud_review` claims only, the detail view has a form: covered,
  not covered or request documents (no preselected choice), note required (max 2000 chars). A Server Action (Next.js
  checks Origin against Host) calls `web/lib/reviews.mjs`, which validates again on the server and appends one line
  to `results/review-log.jsonl`: claim_id, action, note, timestamp, machine decision reference (decision, route,
  sha256 of the decision file). The decision file is never written; a test compares its bytes. Errors come back as
  codes mapped to fixed French messages, never as text from the URL. History per claim, "Revu" marker in the queue.
  `results/review-log.jsonl` is gitignored (local reviewer notes). 7 new `node --test` tests (14 web tests in all).
  Browser check: a review was logged with the right hash; a blank note was refused by the server; an automatic
  claim shows no form. The 9 build tracing warnings are gone (`turbopackIgnore` on the runtime paths).
- Slice 14: measures page `/mesures` (spec approved by the user: as drafted). Header links the two pages. Pick a split
  (dev or test, default test) and a mode (rules, +LLM, +vision, +vision+LLM; unmeasured modes greyed out). Banner says
  test was scored once and never tuned on; dev numbers are optimistic. 6 tiles (decisions, routes, automatic / wrong,
  review rate, fraud precision / recall with F1 and counts, latency mean / p95), invalid citation rate, decision and
  route confusion matrices (rows expected, columns obtained, counts always shown), mode comparison table, misses with
  French scenario names, the 7 perturbations in French with pass / fail. Loader `web/lib/metrics.mjs`: incomplete
  runs and malformed perturbation entries are reported, not shown; unknown split or mode falls back to test + rules.
  6 new `node --test` tests (20 web tests in all). Checked in the browser on test + rules and dev + vision + LLM.
- Slice 15 (Layer 3 closed): `src/vericlaim/letter.py` writes a French draft letter per claim to
  `results/letters/<id>.txt` during `run_claims`, from the decision and its cited evidence only (an uncited value
  is never written; a cited value missing from the store is left out). Letters use accents (client-facing) and are
  headed "PROJET DE COURRIER", to be reread before sending. Four kinds: covered (estimate, deductible C-05, amount),
  not covered (C-02 exclusion or C-01 period, with a re-examination sentence), under review (neutral: no signal,
  score or suspicion; missing evidence under C-03 lists the photo and estimate to send), unreadable attachment (send
  it again). Shown on the detail view. 10 new pytest tests, 1 new web test (88 Python, 21 web). Regenerating the 4
  sample results changed no decision or evidence file; only the letters were added.
  Pushed to origin (831c2ee).
- README pass for the jury: summary table answering the evaluator guide's "before the defence" list (launch, models,
  test set, limits, cost, data), full install including `npm --prefix web ci`, how to run the guide's 5
  traceability checks on our files, fraud false positives discussed, errors per stage, unmeasured areas, short
  answers to the 5 defence questions in SUBMISSION.md, our folders in the structure list.
- Fresh-clone test of every README command (clone of origin into the scratchpad): uv sync, run, npm ci, generate,
  evaluate, perturb all worked; dev metrics reproduced exactly (only latency differs). It found one real bug: the
  check failed at typecheck because `app/layout.tsx` used `LayoutProps`, a type Next.js only generates after `dev`
  or `build`. Now typed explicitly; the full check passes on the fresh clone with no generated files.
  Pushed to origin (ad58cd6).
- Review screen restyle (user approved direction A, light console, after research on Shift Technology's claims UI,
  Sardine-style fraud case management and Stripe/Linear dense data UIs): left rail (Revue, Mesures), queue with
  segmented views (A traiter, Automatiques, Tous), search by claim id and a risk meter per claim; claim in the
  centre with one recommended action (`web/lib/recommend.mjs`, derived from the machine decision, never changes it,
  6 web tests) and tabs (Synthese, Preuves, Contrat, Courrier, Historique); risk meter with the 0.60 threshold and
  the reviewer form in a right panel. Mesures page moved onto the same rail and tokens. Below 1280 px the right
  panel goes under the claim; below 860 px everything stacks. Browser-checked at 1440 px and in the narrow pane;
  a test review saved, opened the history tab and was then deleted. `app/site-header.tsx` is no longer used.

- Pushed the restyle to origin (44e23cf).
- Accuracy pass (user approved: fix the misses, close loose ends, fresh held-out set). Fixes made on dev only:
  amount and date signals weigh 0.6 each (one alone reaches fraud review), the zone signal stays 0.3 (alone it is
  medium, human review); the zone check maps usual synonyms (portiere/porte, pare-chocs/bouclier, hayon/coffre,
  aile/garde-boue, droit/droite) and matches each zone of a multi-zone estimate on its own. Tests written first and
  seen failing. All decision explanations, validation and citation messages are now French (a test checks the
  four cases). CLM-SYN-003 now scores 1.0 (was 0.9). Recommend test shown failing against a stub (5 of 6), passing
  with the module. `web/app/site-header.tsx` deleted.
  Dev, rules / +llm: decisions 90 / 100 %, routes 76.7 / 90 %, fraud recall 42.9 / 100 %, precision 100 %.
  The first test split was NOT re-scored; its numbers stay as the Layer 2 record. A new split `holdout`
  (seed 20261212, never generated before) was generated after the fix and scored once in four modes, no change
  after. Holdout, rules / +llm / +vision / +both: decisions 86.7 / 100 / 86.7 / 100 %, routes 76.7 / 86.7 / 76.7 /
  86.7 %, fraud precision 100 %, recall 57.1 / 100 / 57.1 / 100 %, automatic 14 with 0 wrong in every mode,
  latency mean 34 ms / 1.5 s / 4.7 s / 15.6 s. Remaining misses: prose estimates (rules cannot read them; with the
  LLM the amount is right but a human confirms by design). 7 of 7 perturbations pass (changed date now goes to fraud
  review). Live Ollama tests pass (19 passed with VERICLAIM_LIVE_TESTS=1). Mesures page opens on holdout.

- Pushed the accuracy pass to origin (a9782cd).
- French pass: every evidence sentence in the EvidenceStore is French, like the organizers' sample
  (`expected-evidence-store.json`); dates read dd/mm/yyyy in evidence and explanations (`vericlaim/fr.py`, shared
  with the letters); coverage codes and incident types in French; `vericlaim run` prints French with the codes in
  brackets and writes UTF-8. Tests written first and seen failing (French words, no ISO date, CLI summary). The
  screens now carry accents (word list applied to visible strings only, every changed line reviewed by hand; three
  wrong replacements on a CSS class, an object key and a test title were reverted).
- Pushed the French pass to origin (713df9c).
- Premium console redesign (spec approved by the user): Geist via next/font/google, 15px base, cool canvas, one ink
  blue accent for actions, tinted shadows. Review screen: queue rows with route stripe, amount and risk bar; a verdict
  card (decision, amount, confidence, risk with the 0,60 mark and signals, recommended action with one primary
  button); evidence grouped by source with confidence bars, below 70 % in red. The reviewer form moved into a
  slide-over panel (`?panneau=decision`, server rendered, no client JS); a saved decision or an error reopens it.
  Mesures: changes versus test v1 on holdout, confusion matrices as heatmaps, bars in the mode table. Copy, routes,
  tests and the review flow unchanged. Checked in the browser at 1440 px and 375 px (no horizontal overflow, no
  console errors); the blank-note error path was exercised without writing the review log.
- Pushed the redesign to origin (1d3cd75).
- Clarity pass: a claim with no fraud score shows "Non évalué" in the queue (it showed 0 %, which read as checked
  and safe); the queue bar is labeled "Risque"; an amount not computed reads "Non calculé"; evidence details read
  "Lu par" and "Fichier", the evidence id stays visible but muted; Mesures tiles carry plain-French captions instead
  of VP/FP/FN/VN and p95.
- Pushed the clarity pass to origin (456e0cc).
- Final delivery check: a fresh clone of the fork reproduces `results/` with no diff and passes the full check. With
  Ollama unreachable (`OLLAMA_URL` on a closed port), `--vision --llm` exits 0 with the rules results and notes the
  unavailability in the evidence. Found and fixed: the screen fetched Geist from Google Fonts at build time, and
  next/font raises an error when that fails, so an offline jury machine could not build the screen. Geist and Geist
  Mono (latin subset) now ship in `web/app/fonts/` with their OFL license and load through `next/font/local`.
- README pass: accents throughout our section, screen description matches the redesign, Ollama settings table
  (`OLLAMA_URL`, model names, live tests), behavior without Ollama, untranslated customer descriptions listed as a
  limit. The organizers' kit section below is unchanged (checked by diff).

## Next
- Push the README and offline font commit to `origin` (ask the user first).
- Deliverables: PDF report (team table only in private/), 5 to 8 minute demo.
- Fresh clone: run `npm --prefix web ci` before `node scripts/check.mjs`, or the web steps fail.
- Do not re-score `test` or `holdout` after any change: both are held out and scored once.
- After regenerating `results/`, copy `results/CLM-SYN-001.json` to `results/example-decision.json` or the test fails.
- Before the demo: delete `results/review-log.jsonl` if a rehearsal created it.

## How to check
- `node scripts/check.mjs` (needs uv, node and gitleaks on PATH)

## Open questions
- Exact deadline hour: noon or midnight on December 11. Planning for noon.
- Installs: all approved and done (resvg-py, qwen2.5vl:7b, Next.js).
