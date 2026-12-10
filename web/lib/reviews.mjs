// Reviewer actions: append-only log next to the results. The machine decision files are never written.
import { createHash } from "node:crypto";
import { appendFileSync, existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

import { loadClaim, RESULTS_DIR } from "./results.mjs";

export const ACTIONS = ["covered", "not_covered", "request_documents"];
export const REVIEWABLE_ROUTES = ["human_review", "fraud_review"];
export const LOG_FILE = "review-log.jsonl";
export const MAX_NOTE = 2000;
export const ERRORS = {
  not_found: "Dossier introuvable.",
  automatic: "Ce dossier a ete decide en automatique : aucune action de revue n'est possible.",
  action: "Action inconnue.",
  note_empty: "La note est obligatoire.",
  note_long: `La note depasse ${MAX_NOTE} caracteres.`,
};

/** @param {keyof typeof ERRORS} code */
const fail = (code) => /** @type {const} */ ({ ok: false, code, error: ERRORS[code] });

/**
 * Validates and appends one reviewer action. The log path is fixed here; callers only give a claim id.
 * @param {string} dir
 * @param {{ claimId?: unknown, action?: unknown, note?: unknown }} input
 * @param {() => Date} [now]
 * @returns {{ ok: true, entry: any } | { ok: false, code: string, error: string }}
 */
export function recordReview(dir = RESULTS_DIR, input, now = () => new Date()) {
  const claimId = typeof input?.claimId === "string" ? input.claimId : "";
  const claim = loadClaim(dir, claimId);
  if (!claim) return fail("not_found");
  if (!REVIEWABLE_ROUTES.includes(claim.decision.route)) {
    return fail("automatic");
  }
  if (typeof input.action !== "string" || !ACTIONS.includes(input.action)) {
    return fail("action");
  }
  const note = typeof input.note === "string" ? input.note.trim() : "";
  if (!note) return fail("note_empty");
  if (note.length > MAX_NOTE) return fail("note_long");

  const raw = readFileSync(/*turbopackIgnore: true*/ join(dir, `${claimId}.json`));
  const entry = {
    claim_id: claimId,
    action: input.action,
    note,
    timestamp: now().toISOString(),
    machine_decision: {
      decision: claim.decision.decision,
      route: claim.decision.route,
      sha256: createHash("sha256").update(raw).digest("hex"),
    },
  };
  appendFileSync(/*turbopackIgnore: true*/ join(dir, LOG_FILE), `${JSON.stringify(entry)}\n`, { flag: "a" });
  return { ok: true, entry };
}

/**
 * Reviewer actions in the order they were written, optionally for one claim. Damaged lines are skipped.
 * @param {string} [dir]
 * @param {string} [claimId]
 */
export function readReviews(dir = RESULTS_DIR, claimId = undefined) {
  const path = join(/*turbopackIgnore: true*/ dir, LOG_FILE);
  if (!existsSync(/*turbopackIgnore: true*/ path)) return [];
  const entries = [];
  for (const line of readFileSync(/*turbopackIgnore: true*/ path, "utf8").split("\n")) {
    if (!line.trim()) continue;
    try {
      const entry = JSON.parse(line);
      if (!claimId || entry.claim_id === claimId) entries.push(entry);
    } catch {
      // A damaged line is never shown as a review.
    }
  }
  return entries;
}
