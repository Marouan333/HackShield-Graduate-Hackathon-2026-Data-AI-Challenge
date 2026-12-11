import Link from "next/link";

import {
  DECISION,
  ERROR_STATE,
  REVIEW_ACTION,
  RISK,
  ROUTE,
  SIGNAL,
  SOURCE,
  euros,
  label,
  method,
  percent,
  when,
} from "@/lib/labels";
import { recommend } from "@/lib/recommend.mjs";
import { loadClaim, loadClauses, loadQueue } from "@/lib/results.mjs";
import { ACTIONS, ERRORS, MAX_NOTE, REVIEWABLE_ROUTES, readReviews } from "@/lib/reviews.mjs";

import { submitReview } from "./actions";
import { Rail } from "./rail";

type Decision = {
  claim_id: string;
  decision: string;
  route: string;
  fraud_score: number | null;
  fraud_risk: string;
  fraud_signals: string[];
  eligible_amount_eur: number | null;
  citations: string[];
  confidence: number;
  needs_human_review: boolean;
  explanation: string;
  error_state: string | null;
};

type Evidence = {
  evidence_id: string;
  source_type: string;
  source_ref?: string;
  claim: string;
  confidence: number;
  attributes: Record<string, unknown>;
};

type Review = {
  claim_id: string;
  action: string;
  note: string;
  timestamp: string;
  machine_decision: { decision: string; route: string; sha256: string };
};

type Clauses = Record<string, { title: string; text: string }>;

const VIEWS = [
  { id: "a_traiter", text: "À traiter", routes: ["fraud_review", "human_review"] },
  { id: "auto", text: "Automatiques", routes: ["automatic"] },
  { id: "tous", text: "Tous", routes: ["fraud_review", "human_review", "automatic"] },
];
const TABS = ["synthese", "preuves", "contrat", "courrier", "historique"] as const;
type Tab = (typeof TABS)[number];
const TAB_TEXT: Record<Tab, string> = {
  synthese: "Synthèse",
  preuves: "Preuves",
  contrat: "Contrat",
  courrier: "Courrier",
  historique: "Historique",
};
const FRAUD_THRESHOLD = 0.6;

type State = { vue: string; q?: string; id?: string; onglet?: Tab; panneau?: boolean };

const SOURCE_ORDER = ["form", "contract", "image", "pdf"];

function one(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

function href(state: State, hash?: string) {
  const query: Record<string, string> = {};
  if (state.vue !== "a_traiter") query.vue = state.vue;
  if (state.q) query.q = state.q;
  if (state.id) query.id = state.id;
  if (state.onglet && state.onglet !== "synthese") query.onglet = state.onglet;
  if (state.panneau) query.panneau = "decision";
  return { pathname: "/", query, hash };
}

export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>;
}) {
  const params = await searchParams;
  const view = VIEWS.find((v) => v.id === one(params.vue)) ?? VIEWS[0];
  const q = (one(params.q) ?? "").trim().slice(0, 40);
  const tab = (TABS as readonly string[]).includes(one(params.onglet) ?? "") ? (one(params.onglet) as Tab) : "synthese";

  const all = loadQueue();
  const allClaims = all.claims as Decision[];
  const counts = Object.fromEntries(VIEWS.map((v) => [v.id, allClaims.filter((c) => v.routes.includes(c.route)).length]));
  const claims = allClaims
    .filter((c) => view.routes.includes(c.route))
    .filter((c) => !q || c.claim_id.toLowerCase().includes(q.toLowerCase()));
  const reviews = readReviews() as Review[];
  const latest = new Map(reviews.map((r) => [r.claim_id, r]));

  const selectedId = one(params.id) ?? claims[0]?.claim_id;
  const detail = selectedId ? loadClaim(undefined, selectedId) : null;
  const state: State = { vue: view.id, q: q || undefined, id: selectedId, onglet: tab };
  const errorCode = one(params.error);
  const notice = {
    saved: one(params.saved) === "1",
    error: errorCode && errorCode in ERRORS ? ERRORS[errorCode as keyof typeof ERRORS] : undefined,
  };

  const panelOpen = one(params.panneau) === "decision" || notice.saved || Boolean(notice.error);

  return (
    <div className="app">
      <Rail active="revue" />

      <section className="queue" aria-label="File des dossiers">
        <div className="queue-head">
          <h1>Dossiers</h1>
          <div className="segments" role="group" aria-label="Vue">
            {VIEWS.map((v) => (
              <Link
                key={v.id}
                href={href({ vue: v.id, q: q || undefined })}
                className={v.id === view.id ? "segment active" : "segment"}
                aria-current={v.id === view.id ? "true" : undefined}
              >
                {v.text}
                <span className="count">{counts[v.id]}</span>
              </Link>
            ))}
          </div>
          <form className="search" action="/" method="get" role="search">
            {view.id !== "a_traiter" && <input type="hidden" name="vue" value={view.id} />}
            <label className="sr-only" htmlFor="q">
              Rechercher un dossier
            </label>
            <svg viewBox="0 0 20 20" aria-hidden="true" className="search-icon">
              <circle cx="9" cy="9" r="5.5" />
              <path d="m13.2 13.2 3.3 3.3" />
            </svg>
            <input id="q" name="q" type="search" defaultValue={q} placeholder="Rechercher un numéro de dossier" />
          </form>
        </div>

        {all.problems.length > 0 && (
          <p className="alert" role="alert">
            {all.problems.length} fichier(s) de résultat ignoré(s) car invalide(s) :{" "}
            {all.problems.map((p: { file: string; reason: string }) => `${p.file} (${p.reason})`).join(" ; ")}
          </p>
        )}

        <ul className="queue-list">
          {claims.map((c) => {
            const selected = c.claim_id === selectedId;
            const reviewed = latest.get(c.claim_id);
            return (
              <li key={c.claim_id}>
                <Link
                  href={href({ ...state, id: c.claim_id, onglet: "synthese" })}
                  className={selected ? `row ${c.route} selected` : `row ${c.route}`}
                  aria-current={selected ? "true" : undefined}
                >
                  <span className="row-top">
                    <span className="row-id">{c.claim_id}</span>
                    <span className="row-amount num">
                      {c.eligible_amount_eur !== null ? euros(c.eligible_amount_eur) : ""}
                    </span>
                  </span>
                  <span className="row-meta">
                    <span className={`badge ${c.route}`}>{label(ROUTE, c.route)}</span>
                    <span className={`outcome ${c.decision}`}>{label(DECISION, c.decision)}</span>
                  </span>
                  <RiskBar score={c.fraud_risk === "unknown" ? null : c.fraud_score} small />
                  {reviewed && <span className="row-reviewed">Revu : {label(REVIEW_ACTION, reviewed.action)}</span>}
                </Link>
              </li>
            );
          })}
          {claims.length === 0 && (
            <li className="empty">
              {q ? `Aucun dossier ne correspond à « ${q} ».` : "Aucun dossier dans cette vue."}
            </li>
          )}
        </ul>
      </section>

      {!detail ? (
        <main className="detail empty-detail">
          <p>Choisissez un dossier dans la file pour voir sa décision et ses preuves.</p>
        </main>
      ) : (
        <Detail
          state={state}
          decision={detail.decision as Decision}
          evidences={(detail.store?.evidences as Evidence[]) ?? []}
          cited={detail.cited as Evidence[]}
          clauseIds={detail.clauseIds as string[]}
          issues={(detail.store?.consistency?.issues as string[]) ?? []}
          evidenceUnreadable={Boolean(detail.store?.unreadable)}
          clauses={loadClauses() as Clauses}
          letter={detail.letter as string | null}
          reviews={reviews.filter((r) => r.claim_id === detail.decision.claim_id)}
          notice={notice}
          panelOpen={panelOpen}
        />
      )}
    </div>
  );
}

function Detail({
  state,
  decision: d,
  evidences,
  cited,
  clauseIds,
  issues,
  evidenceUnreadable,
  clauses,
  letter,
  reviews,
  notice,
  panelOpen,
}: {
  state: State;
  decision: Decision;
  evidences: Evidence[];
  cited: Evidence[];
  clauseIds: string[];
  issues: string[];
  evidenceUnreadable: boolean;
  clauses: Clauses;
  letter: string | null;
  reviews: Review[];
  notice: { saved: boolean; error?: string };
  panelOpen: boolean;
}) {
  const reviewable = REVIEWABLE_ROUTES.includes(d.route);
  const next = recommend(d);
  const policy = evidences.find((e) => e.evidence_id === "ev-policy-terms")?.source_ref?.replace(/^policy:/, "");
  const incident = evidences.find((e) => e.evidence_id === "ev-form-incident-date")?.attributes?.value;
  const tabCount: Partial<Record<Tab, number>> = {
    preuves: cited.length,
    contrat: clauseIds.length,
    historique: reviews.length,
  };
  const groups = [...new Set([...SOURCE_ORDER, ...cited.map((e) => e.source_type)])]
    .map((source) => ({ source, items: cited.filter((e) => e.source_type === source) }))
    .filter((g) => g.items.length > 0);
  const scoreKnown = d.fraud_risk !== "unknown" && typeof d.fraud_score === "number";

  return (
    <main className="detail" aria-label={`Dossier ${d.claim_id}`}>
      <header className="detail-head">
        <div className="title-line">
          <h2>{d.claim_id}</h2>
          <span className={`badge ${d.route}`}>{label(ROUTE, d.route)}</span>
        </div>
        <p className="subline">
          {policy && <span>Contrat {policy}</span>}
          {typeof incident === "string" && <span>Sinistre du {incident.split("-").reverse().join("/")}</span>}
          <span>{cited.length} preuves citées</span>
        </p>
      </header>

      <section className={`verdict ${d.route}`} aria-label="Proposition de la machine">
        <div className="verdict-main">
          <p className="eyebrow">Décision proposée</p>
          <p className={`verdict-outcome ${d.decision}`}>{label(DECISION, d.decision)}</p>
          <dl className="verdict-facts">
            <div>
              <dt>Montant éligible</dt>
              <dd className="num">{d.eligible_amount_eur === null ? "Non calculé" : euros(d.eligible_amount_eur)}</dd>
            </div>
            <div>
              <dt>Confiance</dt>
              <dd className="num">{d.decision === "undetermined" ? "Sans objet" : percent(d.confidence)}</dd>
            </div>
            <div>
              <dt>État</dt>
              <dd>{d.error_state ? label(ERROR_STATE, d.error_state) : "Aucune anomalie"}</dd>
            </div>
          </dl>
        </div>

        <div className="verdict-risk">
          <p className="eyebrow">Risque de fraude</p>
          <p className="risk-value num">
            {scoreKnown ? (d.fraud_score as number).toFixed(2).replace(".", ",") : "Non évalué"}
            {scoreKnown && <span className={`risk-level ${d.fraud_risk}`}>{label(RISK, d.fraud_risk)}</span>}
          </p>
          <RiskBar score={scoreKnown ? d.fraud_score : null} />
          <p className="fine">Revue fraude à partir de 0,60. Un score oriente le dossier, il ne prouve rien (C-04).</p>
          {d.fraud_signals.length > 0 ? (
            <ul className="signals">
              {d.fraud_signals.map((s) => (
                <li key={s}>{label(SIGNAL, s)}</li>
              ))}
            </ul>
          ) : (
            <p className="fine">
              {d.fraud_risk === "unknown" ? "Pas de score : les pièces ne suffisent pas à le calculer." : "Aucun signal."}
            </p>
          )}
        </div>

        <div className={`verdict-next next-${next.kind}`}>
          <p className="eyebrow">Action recommandée</p>
          <p className="next-text">{next.text}</p>
          <div className="next-actions">
            {reviewable && (
              <Link className="button" href={href({ ...state, panneau: true })} scroll={false}>
                Prendre la décision
              </Link>
            )}
            <Link className={reviewable ? "button ghost" : "button"} href={href({ ...state, onglet: "courrier" })}>
              Voir le courrier
            </Link>
          </div>
        </div>
      </section>

      <nav className="tabs" aria-label="Sections du dossier">
        {TABS.map((t) => (
          <Link
            key={t}
            href={href({ ...state, onglet: t })}
            className={t === state.onglet ? "tab active" : "tab"}
            aria-current={t === state.onglet ? "page" : undefined}
            scroll={false}
          >
            {TAB_TEXT[t]}
            {tabCount[t] !== undefined && <span className="count">{tabCount[t]}</span>}
          </Link>
        ))}
      </nav>

      <div className="tab-panel">
        {state.onglet === "synthese" && (
          <>
            <h3>Pourquoi cette proposition</h3>
            <p className="prose">{d.explanation}</p>
            {(d.fraud_signals.length > 0 || issues.length > 0) && (
              <div className="checks">
                <h3>Points à vérifier</h3>
                <ul>
                  {issues.map((issue) => (
                    <li key={issue}>{issue}</li>
                  ))}
                </ul>
                <p className="fine">Ces points justifient une vérification. Ils ne prouvent pas une fraude (clause C-04).</p>
              </div>
            )}
          </>
        )}

        {state.onglet === "preuves" && (
          <>
            {evidenceUnreadable && <p className="alert">Le fichier de preuves de ce dossier est illisible.</p>}
            {cited.length === 0 ? (
              <p className="empty">Cette décision ne cite aucune preuve.</p>
            ) : (
              <div className="evidence-groups">
                {groups.map((g) => (
                  <section key={g.source} className="evidence-group" aria-label={label(SOURCE, g.source)}>
                    <h3>
                      {label(SOURCE, g.source)}
                      <span className="count">{g.items.length}</span>
                    </h3>
                    <ul>
                      {g.items.map((e) => {
                        const low = e.confidence < 0.7;
                        return (
                          <li key={e.evidence_id} className={low ? "evidence low" : "evidence"}>
                            <div className="evidence-text">
                              <p>{e.claim}</p>
                              <p className="evidence-meta">
                                <span>Lu par : {method(e.attributes?.method)}</span>
                                {fileName(e.source_ref) && <span>Fichier : {fileName(e.source_ref)}</span>}
                                <code className="evidence-id" title="Identifiant cité par la décision">
                                  {e.evidence_id}
                                </code>
                              </p>
                            </div>
                            <div className="confidence" aria-label={`Confiance ${percent(e.confidence)}`}>
                              <span className="num">{percent(e.confidence)}</span>
                              <span className="confidence-track">
                                <span style={{ width: `${Math.round(e.confidence * 100)}%` }} />
                              </span>
                            </div>
                          </li>
                        );
                      })}
                    </ul>
                  </section>
                ))}
              </div>
            )}
            <p className="fine">Une confiance inférieure à 70 %, en rouge, empêche toute décision automatique.</p>
          </>
        )}

        {state.onglet === "contrat" &&
          (clauseIds.length === 0 ? (
            <p className="empty">Cette décision ne cite aucune clause.</p>
          ) : (
            <div className="clauses">
              {clauseIds.map((id) => (
                <article className="clause" key={id}>
                  <h3>
                    <span className="clause-id">{id}</span> {clauses[id]?.title ?? "Clause introuvable"}
                  </h3>
                  <p>{clauses[id]?.text ?? "Le texte de cette clause est absent du contrat fourni."}</p>
                </article>
              ))}
            </div>
          ))}

        {state.onglet === "courrier" &&
          (letter ? (
            <div className="letter">{letter}</div>
          ) : (
            <p className="empty">Aucun projet de courrier pour ce dossier. Relancez la chaîne pour le produire.</p>
          ))}

        {state.onglet === "historique" &&
          (reviews.length === 0 ? (
            <p className="empty">
              {reviewable ? "Aucune revue pour ce dossier pour l'instant." : "Dossier décidé automatiquement, sans revue."}
            </p>
          ) : (
            <ol className="history">
              {reviews.map((r, i) => (
                <li key={`${r.timestamp}-${i}`}>
                  <p>
                    <strong>{label(REVIEW_ACTION, r.action)}</strong>
                    <span className="muted"> le {when(r.timestamp)}</span>
                  </p>
                  <p>{r.note}</p>
                  <p className="fine">
                    Proposition de la machine : {label(DECISION, r.machine_decision.decision)},{" "}
                    {label(ROUTE, r.machine_decision.route).toLowerCase()}. Empreinte{" "}
                    <code>{r.machine_decision.sha256.slice(0, 12)}</code>
                  </p>
                </li>
              ))}
            </ol>
          ))}
      </div>

      {reviewable && panelOpen && (
        <>
          <Link className="scrim" href={href(state)} scroll={false} aria-label="Fermer le panneau de décision" />
          <aside className="drawer" id="decision" aria-label="Décision du gestionnaire">
            <div className="drawer-head">
              <div>
                <p className="eyebrow">Décision du gestionnaire</p>
                <h3>{d.claim_id}</h3>
              </div>
              <Link className="close" href={href(state)} scroll={false} aria-label="Fermer">
                <svg viewBox="0 0 20 20" aria-hidden="true">
                  <path d="m5 5 10 10M15 5 5 15" />
                </svg>
              </Link>
            </div>
            <p className="drawer-context">
              Proposition de la machine : <strong>{label(DECISION, d.decision)}</strong>, {label(ROUTE, d.route).toLowerCase()}.
              Votre décision s&apos;ajoute au journal ; la proposition reste inchangée.
            </p>
            <form action={submitReview} className="decide">
              {notice.saved && (
                <p className="saved" role="status">
                  Décision enregistrée dans le journal.
                </p>
              )}
              {notice.error && (
                <p className="alert" role="alert">
                  {notice.error}
                </p>
              )}
              <input type="hidden" name="claim_id" value={d.claim_id} />
              <input type="hidden" name="vue" value={state.vue} />
              <fieldset>
                <legend>Votre décision</legend>
                {ACTIONS.map((a: string) => (
                  <label key={a} className="choice">
                    <input type="radio" name="action" value={a} required />
                    <span>{label(REVIEW_ACTION, a)}</span>
                  </label>
                ))}
              </fieldset>
              <label className="field">
                <span>Note (obligatoire)</span>
                <textarea name="note" required maxLength={MAX_NOTE} rows={5} placeholder="Ce que vous avez vérifié et pourquoi." />
              </label>
              <button type="submit" className="button">
                Enregistrer la décision
              </button>
            </form>
          </aside>
        </>
      )}
    </main>
  );
}

/** The attachment a piece of evidence was read from; none for the form or the contract. */
function fileName(ref?: string): string | null {
  if (!ref || ref.startsWith("claim:") || ref.startsWith("policy:")) return null;
  return ref.split("#")[0];
}

function RiskBar({ score, small = false }: { score: number | null; small?: boolean }) {
  const known = typeof score === "number";
  const value = known ? Math.max(0, Math.min(1, score)) : 0;
  const level = !known ? "none" : value >= FRAUD_THRESHOLD ? "high" : value > 0 ? "mid" : "zero";
  return (
    <span
      className={small ? "meter small" : "meter"}
      title={small ? "Risque de fraude ; revue fraude à partir de 60 %" : undefined}
      role="img"
      aria-label={known ? `Score de fraude ${value.toFixed(2).replace(".", ",")} sur 1` : "Score de fraude non évalué"}
    >
      {small && <span className="meter-label">Risque</span>}
      <span className="meter-track">
        <span className={`meter-fill ${level}`} style={{ width: `${value * 100}%` }} />
        <span className="meter-mark" style={{ left: `${FRAUD_THRESHOLD * 100}%` }} />
      </span>
      {small && <span className="meter-text num">{known ? `${Math.round(value * 100)} %` : "Non évalué"}</span>}
    </span>
  );
}
