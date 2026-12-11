// Server-side reader for the pipeline outputs in results/. Read only: this module never writes.
// Plain ES module so `node --test` can check it without a build step.
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";

export const ROUTE_ORDER = ["fraud_review", "human_review", "automatic"];
const DECISIONS = ["covered", "not_covered", "undetermined"];
const CLAIM_ID = /^[A-Za-z0-9][A-Za-z0-9-]*$/;
const NOT_DECISIONS = new Set(["example-decision.json", "metrics.json", "perturbations.json"]);
const CLAUSE_HEADING = /^#+\s+Clause\s+(C-\d+)\s+-\s+(.+?)\s*$/;

/** Folders, relative to web/ unless set in the environment. */
export const RESULTS_DIR = resolve(/*turbopackIgnore: true*/ process.env.VERICLAIM_RESULTS ?? join(process.cwd(), "..", "results"));
export const CONTRACTS_DIR = resolve(
  /*turbopackIgnore: true*/
  process.env.VERICLAIM_CONTRACTS ?? join(process.cwd(), "..", "data", "synthetic-dataset", "contracts"),
);

/** Returns a list of problems; empty when the object has the fields the screen relies on. */
function decisionProblems(d, file) {
  const problems = [];
  if (!d || typeof d !== "object") return ["not an object"];
  if (typeof d.claim_id !== "string" || !CLAIM_ID.test(d.claim_id)) problems.push("claim_id");
  else if (`${d.claim_id}.json` !== file) problems.push("claim_id does not match the file name");
  if (!DECISIONS.includes(d.decision)) problems.push("decision");
  if (!ROUTE_ORDER.includes(d.route)) problems.push("route");
  if (!Array.isArray(d.citations)) problems.push("citations");
  if (typeof d.explanation !== "string") problems.push("explanation");
  if (typeof d.confidence !== "number") problems.push("confidence");
  return problems;
}

function readJson(path) {
  return JSON.parse(readFileSync(/*turbopackIgnore: true*/ path, "utf8"));
}

/**
 * Every valid decision in the folder, review routes first. Invalid files are listed, not shown.
 * @param {string} [dir]
 * @param {string} [route]
 */
export function loadQueue(dir = RESULTS_DIR, route = undefined) {
  const claims = [];
  const problems = [];
  if (!existsSync(/*turbopackIgnore: true*/ dir)) return { claims, problems: [{ file: dir, reason: "results folder not found" }] };
  for (const file of readdirSync(/*turbopackIgnore: true*/ dir).sort()) {
    if (!file.endsWith(".json") || file.endsWith(".evidence.json") || NOT_DECISIONS.has(file)) continue;
    let data;
    try {
      data = readJson(join(/*turbopackIgnore: true*/ dir, file));
    } catch {
      problems.push({ file, reason: "not valid JSON" });
      continue;
    }
    const wrong = decisionProblems(data, file);
    if (wrong.length) problems.push({ file, reason: `invalid fields: ${wrong.join(", ")}` });
    else claims.push(data);
  }
  claims.sort(
    (a, b) =>
      ROUTE_ORDER.indexOf(a.route) - ROUTE_ORDER.indexOf(b.route) || a.claim_id.localeCompare(b.claim_id),
  );
  return { claims: route ? claims.filter((c) => c.route === route) : claims, problems };
}

/**
 * One claim: its decision, the evidence it cites (in citation order), its clause ids and its draft letter.
 * @param {string | undefined} dir
 * @param {string} claimId
 */
export function loadClaim(dir = RESULTS_DIR, claimId) {
  if (typeof claimId !== "string" || !CLAIM_ID.test(claimId)) return null;
  const decisionPath = join(/*turbopackIgnore: true*/ dir, `${claimId}.json`);
  if (!existsSync(/*turbopackIgnore: true*/ decisionPath)) return null;
  let decision;
  try {
    decision = readJson(decisionPath);
  } catch {
    return null;
  }
  if (decisionProblems(decision, `${claimId}.json`).length) return null;
  /** @type {any} */
  let store = { evidences: [], fraud: { score: 0, signals: [] }, consistency: { status: "consistent", issues: [] } };
  const storePath = join(/*turbopackIgnore: true*/ dir, `${claimId}.evidence.json`);
  if (existsSync(/*turbopackIgnore: true*/ storePath)) {
    try {
      store = readJson(storePath);
    } catch {
      // The decision is still shown; the evidence table says it could not be read.
      store = { ...store, unreadable: true };
    }
  }
  const byId = new Map((store.evidences ?? []).map((e) => [e.evidence_id, e]));
  const cited = decision.citations.filter((id) => byId.has(id)).map((id) => byId.get(id));
  const clauseIds = decision.citations.filter((id) => /^C-\d+$/.test(id));
  const letterPath = join(/*turbopackIgnore: true*/ dir, "letters", `${claimId}.txt`);
  const letter = existsSync(/*turbopackIgnore: true*/ letterPath)
    ? readFileSync(/*turbopackIgnore: true*/ letterPath, "utf8")
    : null;
  return { decision, store, cited, clauseIds, letter };
}

/** Contract clauses from the markdown files: { "C-01": { title, text } }. */
export function loadClauses(dir = CONTRACTS_DIR) {
  const clauses = {};
  if (!existsSync(/*turbopackIgnore: true*/ dir)) return clauses;
  for (const file of readdirSync(/*turbopackIgnore: true*/ dir).filter((f) => f.endsWith(".md")).sort()) {
    let current = null;
    for (const line of readFileSync(join(/*turbopackIgnore: true*/ dir, file), "utf8").split(/\r?\n/)) {
      const heading = line.match(CLAUSE_HEADING);
      if (heading) {
        current = { id: heading[1], title: heading[2], lines: [] };
        clauses[current.id] = current;
      } else if (/^#+\s/.test(line)) {
        current = null;
      } else if (current) {
        current.lines.push(line);
      }
    }
  }
  for (const clause of Object.values(clauses)) {
    clause.text = clause.lines.join("\n").trim();
    delete clause.lines;
  }
  return clauses;
}
