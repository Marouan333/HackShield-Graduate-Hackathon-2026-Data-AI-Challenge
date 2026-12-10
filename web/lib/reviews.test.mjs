import assert from "node:assert/strict";
import { appendFileSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";

import { ACTIONS, LOG_FILE, MAX_NOTE, readReviews, recordReview } from "./reviews.mjs";

function decision(id, route) {
  return {
    claim_id: id,
    decision: route === "automatic" ? "covered" : "undetermined",
    route,
    fraud_score: 0,
    fraud_risk: "low",
    fraud_signals: [],
    eligible_amount_eur: null,
    citations: ["C-01"],
    confidence: 0.9,
    needs_human_review: route !== "automatic",
    explanation: "Texte.",
    error_state: null,
  };
}

function fixture() {
  const dir = mkdtempSync(join(tmpdir(), "reviews-"));
  writeFileSync(join(dir, "CLM-AUTO.json"), JSON.stringify(decision("CLM-AUTO", "automatic")));
  writeFileSync(join(dir, "CLM-HUMAN.json"), JSON.stringify(decision("CLM-HUMAN", "human_review")));
  writeFileSync(join(dir, "CLM-FRAUD.json"), JSON.stringify(decision("CLM-FRAUD", "fraud_review")));
  return dir;
}

const FIXED_NOW = () => new Date("2026-12-11T09:00:00Z");

test("the three reviewer actions are the ones in the spec", () => {
  assert.deepEqual(ACTIONS, ["covered", "not_covered", "request_documents"]);
});

test("a claim decided automatically cannot be reviewed", () => {
  const dir = fixture();
  const result = recordReview(dir, { claimId: "CLM-AUTO", action: "covered", note: "Ok." });
  assert.equal(result.ok, false);
  assert.equal(result.code, "automatic");
  assert.match(result.error, /automatique/);
  assert.deepEqual(readReviews(dir), []);
});

test("an empty or blank note is refused", () => {
  const dir = fixture();
  for (const note of ["", "   \n ", undefined, null]) {
    const result = recordReview(dir, { claimId: "CLM-HUMAN", action: "covered", note });
    assert.equal(result.ok, false);
    assert.match(result.error, /note/);
  }
  assert.deepEqual(readReviews(dir), []);
});

test("a note longer than the limit is refused", () => {
  const dir = fixture();
  const result = recordReview(dir, { claimId: "CLM-HUMAN", action: "covered", note: "x".repeat(MAX_NOTE + 1) });
  assert.equal(result.ok, false);
});

test("an unknown action, an unknown claim or a path-like claim id is refused", () => {
  const dir = fixture();
  assert.equal(recordReview(dir, { claimId: "CLM-HUMAN", action: "approve_all", note: "x" }).ok, false);
  assert.equal(recordReview(dir, { claimId: "CLM-NONE", action: "covered", note: "x" }).ok, false);
  assert.equal(recordReview(dir, { claimId: "../CLM-HUMAN", action: "covered", note: "x" }).ok, false);
  assert.deepEqual(readReviews(dir), []);
});

test("an action is appended with the machine decision it answers, and the decision file is untouched", () => {
  const dir = fixture();
  const before = readFileSync(join(dir, "CLM-FRAUD.json"));
  const first = recordReview(
    dir,
    { claimId: "CLM-FRAUD", action: "request_documents", note: "  Demander la facture du garage.  " },
    FIXED_NOW,
  );
  const second = recordReview(dir, { claimId: "CLM-FRAUD", action: "not_covered", note: "Devis antidate." }, FIXED_NOW);
  assert.equal(first.ok, true);
  assert.equal(second.ok, true);
  assert.deepEqual(readFileSync(join(dir, "CLM-FRAUD.json")), before);

  const lines = readFileSync(join(dir, LOG_FILE), "utf8").trim().split("\n");
  assert.equal(lines.length, 2);
  const entry = JSON.parse(lines[0]);
  assert.equal(entry.claim_id, "CLM-FRAUD");
  assert.equal(entry.action, "request_documents");
  assert.equal(entry.note, "Demander la facture du garage.");
  assert.equal(entry.timestamp, "2026-12-11T09:00:00.000Z");
  assert.deepEqual(entry.machine_decision, {
    decision: "undetermined",
    route: "fraud_review",
    sha256: first.entry.machine_decision.sha256,
  });
  assert.match(entry.machine_decision.sha256, /^[0-9a-f]{64}$/);
});

test("reviews are read back per claim in order, and a damaged line is skipped", () => {
  const dir = fixture();
  recordReview(dir, { claimId: "CLM-HUMAN", action: "covered", note: "Premier." }, FIXED_NOW);
  appendFileSync(join(dir, LOG_FILE), "{ broken\n");
  recordReview(dir, { claimId: "CLM-FRAUD", action: "not_covered", note: "Autre." }, FIXED_NOW);
  recordReview(dir, { claimId: "CLM-HUMAN", action: "not_covered", note: "Second." }, FIXED_NOW);
  assert.deepEqual(
    readReviews(dir, "CLM-HUMAN").map((r) => r.note),
    ["Premier.", "Second."],
  );
  assert.equal(readReviews(dir).length, 3);
});
