import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync, mkdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";

import { loadClaim, loadClauses, loadQueue, ROUTE_ORDER } from "./results.mjs";

function decision(id, route, extra = {}) {
  return {
    claim_id: id,
    decision: route === "automatic" ? "covered" : "undetermined",
    route,
    fraud_score: 0,
    fraud_risk: "low",
    fraud_signals: [],
    eligible_amount_eur: null,
    citations: ["ev-form-incident-type", "C-01"],
    confidence: 0.9,
    needs_human_review: route !== "automatic",
    explanation: "Texte.",
    error_state: null,
    ...extra,
  };
}

function fixture() {
  const dir = mkdtempSync(join(tmpdir(), "vericlaim-"));
  const write = (name, data) =>
    writeFileSync(join(dir, name), typeof data === "string" ? data : JSON.stringify(data));
  write("CLM-A.json", decision("CLM-A", "automatic"));
  write("CLM-B.json", decision("CLM-B", "fraud_review"));
  write("CLM-C.json", decision("CLM-C", "human_review"));
  write("CLM-A.evidence.json", {
    claim_id: "CLM-A",
    evidences: [
      { evidence_id: "ev-form-incident-type", source_type: "form", claim: "Collision.", confidence: 1, attributes: {} },
      { evidence_id: "ev-not-cited", source_type: "form", claim: "Autre.", confidence: 1, attributes: {} },
    ],
    fraud: { score: 0, signals: [] },
    consistency: { status: "consistent", issues: [] },
  });
  write("example-decision.json", decision("CLM-A", "automatic"));
  write("metrics.json", { dev: {} });
  write("perturbations.json", []);
  write("CLM-BROKEN.json", "{ not json");
  write("CLM-WRONG.json", { claim_id: "CLM-WRONG", decision: "maybe", route: "automatic" });
  return dir;
}

test("the queue holds every valid decision, review routes first", () => {
  const { claims } = loadQueue(fixture());
  assert.deepEqual(
    claims.map((c) => c.claim_id),
    ["CLM-B", "CLM-C", "CLM-A"],
  );
  assert.deepEqual(ROUTE_ORDER, ["fraud_review", "human_review", "automatic"]);
});

test("a malformed or invalid decision file is rejected and reported, not shown", () => {
  const { claims, problems } = loadQueue(fixture());
  assert.ok(!claims.some((c) => c.claim_id === "CLM-BROKEN" || c.claim_id === "CLM-WRONG"));
  assert.deepEqual(problems.map((p) => p.file).sort(), ["CLM-BROKEN.json", "CLM-WRONG.json"]);
});

test("evidence, metrics and example files are not taken for decisions", () => {
  const { claims } = loadQueue(fixture());
  assert.equal(claims.length, 3);
});

test("the queue can be filtered by route", () => {
  const { claims } = loadQueue(fixture(), "human_review");
  assert.deepEqual(claims.map((c) => c.claim_id), ["CLM-C"]);
});

test("a claim's detail joins its decision with the evidence it cites", () => {
  const claim = loadClaim(fixture(), "CLM-A");
  assert.equal(claim.decision.claim_id, "CLM-A");
  assert.deepEqual(claim.cited.map((e) => e.evidence_id), ["ev-form-incident-type"]);
  assert.deepEqual(claim.clauseIds, ["C-01"]);
});

test("a claim id that could escape the results folder is refused", () => {
  assert.equal(loadClaim(fixture(), "../secret"), null);
  assert.equal(loadClaim(fixture(), "CLM-A/../../x"), null);
  assert.equal(loadClaim(fixture(), "CLM-MISSING"), null);
});

test("contract clauses are read from the markdown headings", () => {
  const dir = mkdtempSync(join(tmpdir(), "contracts-"));
  mkdirSync(dir, { recursive: true });
  writeFileSync(
    join(dir, "policy.md"),
    "# Contrat\n\nIntro.\n\n## Clause C-01 - Collision damage\n\nCovered text.\n\n## Clause C-02 - Mechanical failure\n\nExcluded text.\n",
  );
  const clauses = loadClauses(dir);
  assert.equal(clauses["C-01"].title, "Collision damage");
  assert.equal(clauses["C-01"].text, "Covered text.");
  assert.equal(clauses["C-02"].text, "Excluded text.");
});

test("a claim's draft letter is read from letters/, and is null when there is none", () => {
  const dir = fixture();
  mkdirSync(join(dir, "letters"));
  writeFileSync(join(dir, "letters", "CLM-A.txt"), "PROJET DE COURRIER\nDossier : CLM-A\n");
  assert.match(loadClaim(dir, "CLM-A").letter, /^PROJET DE COURRIER/);
  assert.equal(loadClaim(dir, "CLM-B").letter, null);
});
