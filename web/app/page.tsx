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
  { id: "a_traiter", text: "A traiter", routes: ["fraud_review", "human_review"] },
  { id: "auto", text: "Automatiques", routes: ["automatic"] },
  { id: "tous", text: "Tous", routes: ["fraud_review", "human_review", "automatic"] },
];
const TABS = ["synthese", "preuves", "contrat", "courrier", "historique"] as const;
type Tab = (typeof TABS)[number];
const TAB_TEXT: Record<Tab, string> = {
  synthese: "Synthese",
  preuves: "Preuves",
  contrat: "Contrat",
  courrier: "Courrier",
  historique: "Historique",
};
const FRAUD_THRESHOLD = 0.6;

type State = { vue: string; q?: string; id?: string; onglet?: Tab };

function one(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

function href(state: State, hash?: string) {
  const query: Record<string, string> = {};
  if (state.vue !== "a_traiter") query.vue = state.vue;
  if (state.q) query.q = state.q;
  if (state.id) query.id = state.id;
  if (state.onglet && state.onglet !== "synthese") query.onglet = state.onglet;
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
            <input id="q" name="q" type="search" defaultValue={q} placeholder="Rechercher un numero de dossier" />
          </form>
        </div>

        {all.problems.length > 0 && (
          <p className="alert" role="alert">
            {all.problems.length} fichier(s) de resultat ignore(s) car invalide(s) :{" "}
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
                  className={selected ? "row selected" : "row"}
                  aria-current={selected ? "true" : undefined}
                >
                  <span className="row-id">{c.claim_id}</span>
                  <span className="row-risk">
                    <RiskBar score={c.fraud_score} small />
                  </span>
                  <span className="row-meta">
                    <span className={`badge ${c.route}`}>{label(ROUTE, c.route)}</span>
                    <span className={`outcome ${c.decision}`}>{label(DECISION, c.decision)}</span>
                    {c.eligible_amount_eur !== null && <span className="num">{euros(c.eligible_amount_eur)}</span>}
                  </span>
                  {reviewed && <span className="row-reviewed">Revu : {label(REVIEW_ACTION, reviewed.action)}</span>}
                </Link>
              </li>
            );
          })}
          {claims.length === 0 && (
            <li className="empty">
              {q ? `Aucun dossier ne correspond a "${q}".` : "Aucun dossier dans cette vue."}
            </li>
          )}
        </ul>
      </section>

      {!detail ? (
        <main className="detail empty-detail">
          <p>Choisissez un dossier dans la file pour voir sa decision et ses preuves.</p>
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

  return (
    <>
      <main className="detail" aria-label={`Dossier ${d.claim_id}`}>
        <header className="detail-head">
          <div className="title-line">
            <h2>{d.claim_id}</h2>
            <span className={`badge ${d.route}`}>{label(ROUTE, d.route)}</span>
          </div>
          <p className="subline">
            {policy && <span>Contrat {policy}</span>}
            {typeof incident === "string" && <span>Sinistre du {incident.split("-").reverse().join("/")}</span>}
            <span>{cited.length} preuves citees</span>
          </p>
        </header>

        <div className={`next next-${next.kind}`}>
          <div>
            <p className="next-label">Action recommandee</p>
            <p className="next-text">{next.text}</p>
          </div>
          <div className="next-actions">
            {reviewable && (
              <Link className="button" href={href(state, "decision")}>
                Prendre la decision
              </Link>
            )}
            <Link className="button ghost" href={href({ ...state, onglet: "courrier" })}>
              Voir le courrier
            </Link>
          </div>
        </div>

        <nav className="tabs" aria-label="Sections du dossier">
          {TABS.map((t) => (
            <Link
              key={t}
              href={href({ ...state, onglet: t })}
              className={t === state.onglet ? "tab active" : "tab"}
              aria-current={t === state.onglet ? "page" : undefined}
            >
              {TAB_TEXT[t]}
              {tabCount[t] !== undefined && <span className="count">{tabCount[t]}</span>}
            </Link>
          ))}
        </nav>

        <div className="tab-panel">
          {state.onglet === "synthese" && (
            <>
              <dl className="facts">
                <div>
                  <dt>Decision proposee</dt>
                  <dd className={`outcome ${d.decision}`}>{label(DECISION, d.decision)}</dd>
                </div>
                <div>
                  <dt>Montant eligible</dt>
                  <dd className="num">{euros(d.eligible_amount_eur)}</dd>
                </div>
                <div>
                  <dt>Confiance</dt>
                  <dd className="num">{d.decision === "undetermined" ? "Sans objet" : percent(d.confidence)}</dd>
                </div>
                <div>
                  <dt>Etat</dt>
                  <dd>{d.error_state ? label(ERROR_STATE, d.error_state) : "Aucune anomalie"}</dd>
                </div>
              </dl>
              <h3>Pourquoi cette proposition</h3>
              <p className="prose">{d.explanation}</p>
              {(d.fraud_signals.length > 0 || issues.length > 0) && (
                <div className="checks">
                  <h3>Points a verifier</h3>
                  <ul>
                    {issues.map((issue) => (
                      <li key={issue}>{issue}</li>
                    ))}
                  </ul>
                  <p className="fine">Ces points justifient une verification. Ils ne prouvent pas une fraude (clause C-04).</p>
                </div>
              )}
            </>
          )}

          {state.onglet === "preuves" && (
            <>
              {evidenceUnreadable && <p className="alert">Le fichier de preuves de ce dossier est illisible.</p>}
              {cited.length === 0 ? (
                <p className="empty">Cette decision ne cite aucune preuve.</p>
              ) : (
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">Preuve</th>
                      <th scope="col">Ce qu&apos;elle affirme</th>
                      <th scope="col">Lecture</th>
                      <th scope="col" className="right">
                        Confiance
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {cited.map((e) => (
                      <tr key={e.evidence_id}>
                        <td>
                          <span className="source">{label(SOURCE, e.source_type)}</span>
                          <code>{e.evidence_id}</code>
                        </td>
                        <td>
                          {e.claim}
                          {e.source_ref && <span className="ref">{e.source_ref}</span>}
                        </td>
                        <td className="muted">{method(e.attributes?.method)}</td>
                        <td className={e.confidence < 0.7 ? "right num low" : "right num"}>{percent(e.confidence)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
              <p className="fine">Une confiance inferieure a 70 %, en rouge, empeche toute decision automatique.</p>
            </>
          )}

          {state.onglet === "contrat" &&
            (clauseIds.length === 0 ? (
              <p className="empty">Cette decision ne cite aucune clause.</p>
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
              <p className="empty">Aucun projet de courrier pour ce dossier. Relancez la chaine pour le produire.</p>
            ))}

          {state.onglet === "historique" &&
            (reviews.length === 0 ? (
              <p className="empty">
                {reviewable ? "Aucune revue pour ce dossier pour l'instant." : "Dossier decide automatiquement, sans revue."}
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
      </main>

      <aside className="side" aria-label="Risque et decision">
        <section className="panel">
          <h3>Risque de fraude</h3>
          {d.fraud_risk === "unknown" ? (
            <p className="risk-value muted">Non evalue</p>
          ) : (
            <p className="risk-value num">
              {typeof d.fraud_score === "number" ? d.fraud_score.toFixed(2).replace(".", ",") : "-"}
              <span className={`risk-level ${d.fraud_risk}`}>{label(RISK, d.fraud_risk)}</span>
            </p>
          )}
          <RiskBar score={d.fraud_risk === "unknown" ? null : d.fraud_score} />
          <p className="fine">Repere : revue fraude a partir de 0,60.</p>
          {d.fraud_signals.length > 0 ? (
            <ul className="signals">
              {d.fraud_signals.map((s) => (
                <li key={s}>{label(SIGNAL, s)}</li>
              ))}
            </ul>
          ) : (
            <p className="fine">
              {d.fraud_risk === "unknown" ? "Pas de score : les pieces ne suffisent pas a le calculer." : "Aucun signal."}
            </p>
          )}
          <p className="fine">Un score oriente le dossier. Il ne prouve rien (clause C-04).</p>
        </section>

        <section className="panel" id="decision">
          <h3>Decision du relecteur</h3>
          {!reviewable ? (
            <p className="fine">
              Dossier decide automatiquement. Seuls les dossiers en revue humaine ou en revue fraude se decident ici.
            </p>
          ) : (
            <form action={submitReview} className="decide">
              {notice.saved && (
                <p className="saved" role="status">
                  Decision enregistree dans le journal.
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
                <legend>Votre decision</legend>
                {ACTIONS.map((a: string) => (
                  <label key={a} className="choice">
                    <input type="radio" name="action" value={a} required />
                    <span>{label(REVIEW_ACTION, a)}</span>
                  </label>
                ))}
              </fieldset>
              <label className="field">
                <span>Note (obligatoire)</span>
                <textarea name="note" required maxLength={MAX_NOTE} rows={4} placeholder="Ce que vous avez verifie et pourquoi." />
              </label>
              <button type="submit" className="button">
                Enregistrer la decision
              </button>
              <p className="fine">Ajoutee au journal de revue. La proposition de la machine reste inchangee.</p>
            </form>
          )}
        </section>
      </aside>
    </>
  );
}

function RiskBar({ score, small = false }: { score: number | null; small?: boolean }) {
  const known = typeof score === "number";
  const value = known ? Math.max(0, Math.min(1, score)) : 0;
  const level = !known ? "none" : value >= FRAUD_THRESHOLD ? "high" : value > 0 ? "mid" : "zero";
  return (
    <span
      className={small ? "meter small" : "meter"}
      role="img"
      aria-label={known ? `Score de fraude ${value.toFixed(2).replace(".", ",")} sur 1` : "Score de fraude non evalue"}
    >
      <span className="meter-track">
        <span className={`meter-fill ${level}`} style={{ width: `${value * 100}%` }} />
        <span className="meter-mark" style={{ left: `${FRAUD_THRESHOLD * 100}%` }} />
      </span>
      {small && <span className="meter-text num">{known ? `${Math.round(value * 100)} %` : "-"}</span>}
    </span>
  );
}
