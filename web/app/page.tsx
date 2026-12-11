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
import { ROUTE_ORDER, loadClaim, loadClauses, loadQueue } from "@/lib/results.mjs";
import { ACTIONS, ERRORS, MAX_NOTE, REVIEWABLE_ROUTES, readReviews } from "@/lib/reviews.mjs";

import { submitReview } from "./actions";
import { SiteHeader } from "./site-header";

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

type Search = { id?: string; route?: string };

function one(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

function href(search: Search) {
  const query: Record<string, string> = {};
  if (search.route) query.route = search.route;
  if (search.id) query.id = search.id;
  return { pathname: "/", query };
}

export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>;
}) {
  const params = await searchParams;
  const route = ROUTE_ORDER.includes(one(params.route) ?? "") ? one(params.route) : undefined;
  const all = loadQueue();
  const { claims } = loadQueue(undefined, route) as { claims: Decision[] };
  const counts = Object.fromEntries(
    ROUTE_ORDER.map((r: string) => [r, (all.claims as Decision[]).filter((c) => c.route === r).length]),
  );
  const selectedId = one(params.id) ?? claims[0]?.claim_id;
  const detail = selectedId ? loadClaim(undefined, selectedId) : null;
  const clauses = loadClauses() as Record<string, { title: string; text: string }>;
  const reviews = readReviews() as Review[];
  const latest = new Map(reviews.map((r) => [r.claim_id, r]));
  const errorCode = one(params.error);
  const notice = {
    saved: one(params.saved) === "1",
    error: errorCode && errorCode in ERRORS ? ERRORS[errorCode as keyof typeof ERRORS] : undefined,
  };

  return (
    <div className="shell">
      <SiteHeader active="revue" />

      {all.problems.length > 0 && (
        <div className="warning" role="alert">
          {all.problems.length} fichier(s) de resultat ignore(s) car invalide(s) :{" "}
          {all.problems.map((p: { file: string; reason: string }) => `${p.file} (${p.reason})`).join(" ; ")}
        </div>
      )}

      <div className="layout">
        <nav className="queue" aria-label="File des dossiers">
          <div className="filters">
            <Link className={!route ? "filter active" : "filter"} href={href({})}>
              Tous ({all.claims.length})
            </Link>
            {ROUTE_ORDER.map((r: string) => (
              <Link key={r} className={route === r ? "filter active" : "filter"} href={href({ route: r })}>
                {label(ROUTE, r)} ({counts[r]})
              </Link>
            ))}
          </div>
          <ul>
            {claims.map((c) => (
              <li key={c.claim_id}>
                <Link
                  href={href({ route, id: c.claim_id })}
                  className={c.claim_id === selectedId ? "item selected" : "item"}
                  aria-current={c.claim_id === selectedId ? "true" : undefined}
                >
                  <span className="item-id">{c.claim_id}</span>
                  <span className={`badge ${c.route}`}>{label(ROUTE, c.route)}</span>
                  <span className="item-meta">
                    {label(DECISION, c.decision)} · fraude {percent(c.fraud_score)}
                  </span>
                  {latest.has(c.claim_id) && (
                    <span className="item-review">Revu : {label(REVIEW_ACTION, latest.get(c.claim_id)!.action)}</span>
                  )}
                </Link>
              </li>
            ))}
            {claims.length === 0 && <li className="empty">Aucun dossier pour ce filtre.</li>}
          </ul>
        </nav>

        <main className="detail">
          {!detail ? (
            <p className="empty">Choisissez un dossier dans la file.</p>
          ) : (
            <Detail
              decision={detail.decision as Decision}
              cited={detail.cited as Evidence[]}
              clauseIds={detail.clauseIds as string[]}
              issues={(detail.store?.consistency?.issues as string[]) ?? []}
              evidenceUnreadable={Boolean(detail.store?.unreadable)}
              clauses={clauses}
              letter={detail.letter as string | null}
              reviews={reviews.filter((r) => r.claim_id === detail.decision.claim_id)}
              routeFilter={route}
              notice={notice}
            />
          )}
        </main>
      </div>
    </div>
  );
}

function Detail({
  decision: d,
  cited,
  clauseIds,
  issues,
  evidenceUnreadable,
  clauses,
  letter,
  reviews,
  routeFilter,
  notice,
}: {
  decision: Decision;
  cited: Evidence[];
  clauseIds: string[];
  issues: string[];
  evidenceUnreadable: boolean;
  clauses: Record<string, { title: string; text: string }>;
  letter: string | null;
  reviews: Review[];
  routeFilter?: string;
  notice: { saved: boolean; error?: string };
}) {
  const reviewable = REVIEWABLE_ROUTES.includes(d.route);
  return (
    <article>
      <div className="detail-head">
        <h2>{d.claim_id}</h2>
        <span className={`badge ${d.route}`}>{label(ROUTE, d.route)}</span>
      </div>

      <dl className="facts">
        <div>
          <dt>Decision proposee</dt>
          <dd>{label(DECISION, d.decision)}</dd>
        </div>
        <div>
          <dt>Montant eligible</dt>
          <dd>{euros(d.eligible_amount_eur)}</dd>
        </div>
        <div>
          <dt>Confiance de la decision</dt>
          <dd>{d.decision === "undetermined" ? "Sans objet" : percent(d.confidence)}</dd>
        </div>
        <div>
          <dt>Risque de fraude</dt>
          <dd>
            {label(RISK, d.fraud_risk)}
            {typeof d.fraud_score === "number" ? ` (${d.fraud_score.toFixed(2).replace(".", ",")})` : ""}
          </dd>
        </div>
        <div>
          <dt>Etat</dt>
          <dd>{d.error_state ? label(ERROR_STATE, d.error_state) : "Aucune anomalie"}</dd>
        </div>
      </dl>

      <section>
        <h3>Explication</h3>
        <p className="explanation">{d.explanation}</p>
      </section>

      {(d.fraud_signals.length > 0 || issues.length > 0) && (
        <section className="checks">
          <h3>Points a verifier</h3>
          <p className="note">
            Ces signaux justifient une verification. Ils ne sont pas une preuve de fraude (clause C-04).
          </p>
          <ul>
            {d.fraud_signals.map((s) => (
              <li key={s}>{label(SIGNAL, s)}</li>
            ))}
          </ul>
          {issues.length > 0 && (
            <ul className="issues">
              {issues.map((issue) => (
                <li key={issue}>{issue}</li>
              ))}
            </ul>
          )}
        </section>
      )}

      <section>
        <h3>Preuves citees</h3>
        {evidenceUnreadable && <p className="warning">Le fichier de preuves de ce dossier est illisible.</p>}
        {cited.length === 0 ? (
          <p className="empty">Aucune preuve citee.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th scope="col">Identifiant</th>
                <th scope="col">Source</th>
                <th scope="col">Ce que la preuve affirme</th>
                <th scope="col">Confiance</th>
                <th scope="col">Lecture</th>
              </tr>
            </thead>
            <tbody>
              {cited.map((e) => (
                <tr key={e.evidence_id}>
                  <td>
                    <code>{e.evidence_id}</code>
                  </td>
                  <td>
                    {label(SOURCE, e.source_type)}
                    {e.source_ref ? <span className="ref">{e.source_ref}</span> : null}
                  </td>
                  <td>{e.claim}</td>
                  <td className={e.confidence < 0.7 ? "low" : undefined}>{percent(e.confidence)}</td>
                  <td>{method(e.attributes?.method)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <section>
        <h3>Clauses du contrat citees</h3>
        {clauseIds.length === 0 ? (
          <p className="empty">Aucune clause citee.</p>
        ) : (
          clauseIds.map((id) => (
            <div className="clause" key={id}>
              <h4>
                {id}
                {clauses[id] ? ` - ${clauses[id].title}` : ""}
              </h4>
              <p>{clauses[id]?.text ?? "Texte de la clause introuvable."}</p>
            </div>
          ))
        )}
      </section>
      <section>
        <h3>Projet de courrier a l&apos;assure</h3>
        {letter ? (
          <div className="letter">{letter}</div>
        ) : (
          <p className="empty">Aucun projet de courrier pour ce dossier. Relancez la chaine pour le produire.</p>
        )}
      </section>

      <section className="review">
        <h3>Decision du relecteur</h3>
        {!reviewable ? (
          <p className="note">
            Dossier decide automatiquement : aucune action de revue. Seuls les dossiers en revue humaine ou en revue
            fraude se decident ici.
          </p>
        ) : (
          <form action={submitReview}>
            <p className="note">
              Votre decision est ajoutee au journal de revue. La decision proposee par la machine reste inchangee.
            </p>
            {notice.saved && (
              <p className="saved" role="status">
                Decision enregistree dans le journal.
              </p>
            )}
            {notice.error && (
              <p className="warning" role="alert">
                {notice.error}
              </p>
            )}
            <input type="hidden" name="claim_id" value={d.claim_id} />
            {routeFilter && <input type="hidden" name="route_filter" value={routeFilter} />}
            <fieldset>
              <legend>Decision</legend>
              {ACTIONS.map((a: string) => (
                <label key={a} className="choice">
                  <input type="radio" name="action" value={a} required />
                  {label(REVIEW_ACTION, a)}
                </label>
              ))}
            </fieldset>
            <label className="field">
              Note (obligatoire)
              <textarea name="note" required maxLength={MAX_NOTE} rows={3} placeholder="Ce que vous avez verifie et pourquoi." />
            </label>
            <button type="submit">Enregistrer la decision</button>
          </form>
        )}

        {reviews.length > 0 && (
          <div className="history">
            <h4>Historique des revues</h4>
            <ol>
              {reviews.map((r, i) => (
                <li key={`${r.timestamp}-${i}`}>
                  <strong>{label(REVIEW_ACTION, r.action)}</strong> · {when(r.timestamp)}
                  <p>{r.note}</p>
                </li>
              ))}
            </ol>
          </div>
        )}
      </section>
    </article>
  );
}
