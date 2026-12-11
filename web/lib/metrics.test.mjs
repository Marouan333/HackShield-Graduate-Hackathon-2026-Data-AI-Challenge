import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";

import { MODES, SPLITS, compareModes, loadMetrics, loadPerturbations, pickRun, runKey } from "./metrics.mjs";

function run(overrides = {}) {
  return {
    claims: 30,
    decision_accuracy: 0.9,
    route_accuracy: 0.7,
    exact_match: 0.7,
    human_review_rate: 0.5,
    invalid_citation_rate: 0,
    automatic_decisions: 13,
    wrong_automatic_decisions: [],
    decision_confusion: { covered: { covered: 1, not_covered: 0, undetermined: 0 } },
    route_confusion: { automatic: { automatic: 1, human_review: 0, fraud_review: 0 } },
    fraud: { tp: 1, fp: 0, fn: 1, tn: 2, precision: 1, recall: 0.5, f1: 0.667 },
    latency_ms: { mean: 20, p95: 50 },
    misses: [],
    ...overrides,
  };
}

function folder(files) {
  const dir = mkdtempSync(join(tmpdir(), "metrics-"));
  for (const [name, data] of Object.entries(files)) {
    writeFileSync(join(dir, name), typeof data === "string" ? data : JSON.stringify(data));
  }
  return dir;
}

test("splits and modes map to the keys written by eval/evaluate.py", () => {
  assert.deepEqual(SPLITS, ["dev", "test", "holdout"]);
  assert.deepEqual(
    MODES.map((m) => runKey("test", m.id)),
    ["test", "test + llm", "test + vision", "test + vision + llm"],
  );
});

test("an unknown split or mode falls back to the fresh holdout split with rules only", () => {
  assert.deepEqual(pickRun({}), { split: "holdout", mode: "rules", key: "holdout" });
  assert.deepEqual(pickRun({ split: "../x", mode: "evil" }), { split: "holdout", mode: "rules", key: "holdout" });
  assert.deepEqual(pickRun({ split: "test" }), { split: "test", mode: "rules", key: "test" });
  assert.deepEqual(pickRun({ split: "dev", mode: "vision_llm" }), {
    split: "dev",
    mode: "vision_llm",
    key: "dev + vision + llm",
  });
});

test("valid runs are loaded and a run missing its numbers is reported, not shown", () => {
  const dir = folder({
    "metrics.json": {
      test: run(),
      "test + llm": run({ decision_accuracy: "high" }),
      "dev + vision": run({ fraud: undefined }),
    },
  });
  const { runs, problems } = loadMetrics(dir);
  assert.deepEqual(Object.keys(runs), ["test"]);
  assert.deepEqual(problems.map((p) => p.run).sort(), ["dev + vision", "test + llm"]);
});

test("a missing or unreadable metrics file gives no runs and one problem, never a crash", () => {
  assert.equal(loadMetrics(folder({})).problems.length, 1);
  const broken = loadMetrics(folder({ "metrics.json": "{ nope" }));
  assert.deepEqual(broken.runs, {});
  assert.equal(broken.problems.length, 1);
});

test("the mode comparison keeps the fixed mode order and skips modes that were not run", () => {
  const dir = folder({
    "metrics.json": { "test + vision + llm": run({ decision_accuracy: 0.93 }), test: run({ decision_accuracy: 0.83 }) },
  });
  const rows = compareModes(loadMetrics(dir).runs, "test");
  assert.deepEqual(
    rows.map((r) => [r.mode, r.metrics.decision_accuracy]),
    [
      ["rules", 0.83],
      ["vision_llm", 0.93],
    ],
  );
});

test("perturbations are loaded with a pass count; malformed entries are reported", () => {
  const dir = folder({
    "perturbations.json": [
      { name: "missing_image", what: "x", expected: "y", passed: true, crashed: false },
      { name: "invented_citation", what: "x", expected: "y", passed: false, crashed: false },
      { what: "no name" },
    ],
  });
  const { items, passed, problems } = loadPerturbations(dir);
  assert.deepEqual(items.map((i) => i.name), ["missing_image", "invented_citation"]);
  assert.equal(passed, 1);
  assert.equal(problems.length, 1);
});
