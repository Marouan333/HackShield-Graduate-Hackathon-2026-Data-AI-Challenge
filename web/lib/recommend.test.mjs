import assert from "node:assert/strict";
import { test } from "node:test";

import { recommend } from "./recommend.mjs";

const base = {
  claim_id: "X",
  decision: "covered",
  route: "automatic",
  fraud_signals: [],
  eligible_amount_eur: 1550,
  citations: ["C-01", "C-05"],
  error_state: null,
};

test("an automatic acceptance needs no action and names the amount", () => {
  const r = recommend(base);
  assert.equal(r.kind, "none");
  assert.match(r.text, /1\s550,00/);
});

test("an automatic refusal needs no action", () => {
  assert.equal(recommend({ ...base, decision: "not_covered", eligible_amount_eur: null }).kind, "none");
});

test("fraud review asks to check the flagged points and says a score is not proof", () => {
  const r = recommend({
    ...base,
    decision: "undetermined",
    route: "fraud_review",
    fraud_signals: ["a", "b"],
    eligible_amount_eur: null,
  });
  assert.equal(r.kind, "check");
  assert.match(r.text, /2 points signalés/);
  assert.match(r.text, /pas une preuve/);
});

test("missing evidence under C-03 asks for the documents", () => {
  const r = recommend({ ...base, decision: "undetermined", route: "human_review", citations: ["C-03"] });
  assert.equal(r.kind, "request");
});

test("a kept proposal with weak evidence asks for confirmation", () => {
  assert.equal(recommend({ ...base, route: "human_review" }).kind, "confirm");
});

test("an unreadable attachment asks to resend it, and a rejected citation asks for a manual decision", () => {
  assert.equal(recommend({ ...base, decision: "undetermined", route: "human_review", error_state: "low_quality" }).kind, "resend");
  assert.equal(
    recommend({ ...base, decision: "undetermined", route: "human_review", error_state: "citation_invalid" }).kind,
    "manual",
  );
});
