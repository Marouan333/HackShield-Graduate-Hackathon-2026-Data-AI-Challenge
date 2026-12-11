// Server-side reader for the evaluation outputs (results/metrics.json, results/perturbations.json). Read only.
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

import { RESULTS_DIR } from "./results.mjs";

export const SPLITS = ["dev", "test", "holdout"];
export const MODES = [
  { id: "rules", suffix: "" },
  { id: "llm", suffix: " + llm" },
  { id: "vision", suffix: " + vision" },
  { id: "vision_llm", suffix: " + vision + llm" },
];
const NUMBERS = [
  "claims",
  "decision_accuracy",
  "route_accuracy",
  "human_review_rate",
  "invalid_citation_rate",
  "automatic_decisions",
];

/** @param {string} split @param {string} mode */
export function runKey(split, mode) {
  return split + (MODES.find((m) => m.id === mode)?.suffix ?? "");
}

/**
 * The run named by the query string, or the fresh holdout split with rules only.
 * @param {{ split?: unknown, mode?: unknown }} params
 */
export function pickRun(params) {
  const split = SPLITS.includes(/** @type {string} */ (params.split)) ? /** @type {string} */ (params.split) : "holdout";
  const mode = MODES.some((m) => m.id === params.mode) ? /** @type {string} */ (params.mode) : "rules";
  return { split, mode, key: runKey(split, mode) };
}

/** @param {any} m */
function runProblems(m) {
  if (!m || typeof m !== "object") return ["not an object"];
  const wrong = NUMBERS.filter((k) => typeof m[k] !== "number");
  if (!m.fraud || typeof m.fraud.precision !== "number" || typeof m.fraud.recall !== "number") wrong.push("fraud");
  if (!m.latency_ms || typeof m.latency_ms.mean !== "number") wrong.push("latency_ms");
  if (!m.decision_confusion || !m.route_confusion) wrong.push("confusion");
  return wrong;
}

/** @param {string} path */
function readJson(path) {
  if (!existsSync(/*turbopackIgnore: true*/ path)) throw new Error("file not found");
  return JSON.parse(readFileSync(/*turbopackIgnore: true*/ path, "utf8"));
}

/**
 * Every complete run in metrics.json, by key. Incomplete runs are listed in problems, not returned.
 * @param {string} [dir]
 */
export function loadMetrics(dir = RESULTS_DIR) {
  /** @type {Record<string, any>} */
  const runs = {};
  const problems = [];
  let data;
  try {
    data = readJson(join(/*turbopackIgnore: true*/ dir, "metrics.json"));
  } catch (error) {
    return { runs, problems: [{ run: "metrics.json", reason: String(/** @type {Error} */ (error).message) }] };
  }
  for (const [key, m] of Object.entries(data ?? {})) {
    const wrong = runProblems(m);
    if (wrong.length) problems.push({ run: key, reason: `missing or invalid: ${wrong.join(", ")}` });
    else runs[key] = m;
  }
  return { runs, problems };
}

/**
 * The runs of one split in the fixed mode order, skipping modes that were not run.
 * @param {Record<string, any>} runs
 * @param {string} split
 */
export function compareModes(runs, split) {
  return MODES.filter((m) => runs[runKey(split, m.id)]).map((m) => ({
    mode: m.id,
    metrics: runs[runKey(split, m.id)],
  }));
}

/**
 * The perturbation results and how many passed. Entries without a name or a pass flag are reported.
 * @param {string} [dir]
 */
export function loadPerturbations(dir = RESULTS_DIR) {
  const items = [];
  const problems = [];
  let data;
  try {
    data = readJson(join(/*turbopackIgnore: true*/ dir, "perturbations.json"));
  } catch (error) {
    return { items, passed: 0, problems: [{ reason: String(/** @type {Error} */ (error).message) }] };
  }
  for (const [index, p] of (Array.isArray(data) ? data : []).entries()) {
    if (p && typeof p.name === "string" && typeof p.passed === "boolean") items.push(p);
    else problems.push({ reason: `entry ${index} has no name or pass flag` });
  }
  return { items, passed: items.filter((p) => p.passed).length, problems };
}
