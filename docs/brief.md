# Brief: HackShield Graduate Hackathon 2026, Data and AI challenge (AXA)

Summary of the organizers' emails and of this repository. Where they disagree, the latest email wins.

## Deadline: Friday December 11, 2026. Assume 12:00 noon, Moroccan time
- The registration email says Friday December 11 at 12:00 PM.
- Later emails say "December 11th at midnight".
- Until the organizers confirm in writing, plan for the earlier one. Late work is refused.
- Questions go only to axahackshield.hackthon@axa.com.

## Goal
A prototype that takes an automobile insurance claim and produces an explainable, traceable decision.

## Must do
- [ ] Receive and validate a claim file
- [ ] Analyze at least two types of information (form, image, PDF, contract)
- [ ] Extract and structure evidence into the EvidenceStore (`contracts/evidence-store.schema.json`)
- [ ] Identify the applicable policy clauses
- [ ] Detect fraud indicators and give an explainable fraud risk score
- [ ] Decide: covered, not covered, or human review
- [ ] Handle missing documents, contradictions and invalid outputs
- [ ] Demonstration, tests and measured results

## Expected results (`data/synthetic-dataset/`)
| Case | Expected | Must cite |
|---|---|---|
| CLM-SYN-001 | covered, automatic, low risk, deductible applied | C-01, C-05 |
| CLM-SYN-002 | human review (a document is missing) | C-03 |
| CLM-SYN-003 | fraud review, contradictions listed, no accusation | C-01, C-04 |
| CLM-SYN-004 | not covered, low risk | C-02 |

Also test at least one perturbation: remove a file, change a date, or give an unreadable file.

## Deliver
- [ ] Source code in our GitHub fork, on branch `BRANCH_<Squad-Name>` (registered team name, spaces become hyphens)
- [ ] README with installation and run instructions (replace the starter one)
- [ ] Test results for the four synthetic cases
- [ ] An example decision in `results/example-decision.json` (format in `RESULTS_EXPECTATIONS.md`)
- [ ] PDF report (outline in `docs/report.md`)
- [ ] Demonstration, 5 to 8 minutes (`SUBMISSION.md`)
- [ ] No secrets, personal data or unauthorized datasets in git

## Grading (100 points)
| Criterion | Points |
|---|---:|
| Working, complete prototype | 25 |
| Multimodal approach | 20 |
| Fraud and decision | 15 |
| Measurements and evaluation | 15 |
| Traceability | 10 |
| Code and documentation | 10 |
| Presentation | 5 |

Details of each level: `EVALUATOR_GUIDE.md`.

## Target: top marks on every criterion
This phase eliminates teams. Aim for the advanced level (`BRIEF.md`), built in layers, so that
there is always a working version to submit. Finish and commit a layer before starting the next.

### Layer 1: complete chain
- Claim validation, form and PDF or text extraction, EvidenceStore checked against its schema
- Contract clause retrieval with citations; unknown citations reject the output
- Explainable fraud score, with the signals cited
- Arbiter that reads only the EvidenceStore, with a test that runs it without the raw files
- The four synthetic cases give the expected results

### Layer 2: what separates the top teams
- A real image modality, and conflicts detected between image, form and estimate
- Extra test cases never used for tuning, plus perturbations (missing file, changed date, unreadable file, invented citation, instructions hidden in a PDF)
- Metrics: decision accuracy, human review rate, fraud precision, recall and F1, confusion matrix, errors per stage, latency (mean and p95), cost per claim

### Layer 3: the demonstration
- Review screen showing evidence, decision, score and citations, where a human can decide the flagged cases
- Evaluation dashboard, draft decision letter

Optional, only if everything above is finished: audio, VehiDE training.

A criterion scored at the top needs (`EVALUATOR_GUIDE.md`): several modalities with conflicts detected,
measured fraud signals with false positives discussed, a separate test split, automatic citation
checking, documented code with tests, and a short demo with numbers and limits.
