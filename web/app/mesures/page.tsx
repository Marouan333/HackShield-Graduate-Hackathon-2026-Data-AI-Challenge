import type { Metadata } from "next";
import Link from "next/link";

import { DECISION, MODE, PERTURBATION, ROUTE, SCENARIO, SPLIT, duration, label, pct1 } from "@/lib/labels";
import { MODES, SPLITS, compareModes, loadMetrics, loadPerturbations, pickRun, runKey } from "@/lib/metrics.mjs";

import { Rail } from "../rail";

export const metadata: Metadata = { title: "VeriClaim - Mesures" };

type Run = {
  claims: number;
  decision_accuracy: number;
  route_accuracy: number;
  human_review_rate: number;
  invalid_citation_rate: number;
  automatic_decisions: number;
  wrong_automatic_decisions?: string[];
  decision_confusion: Record<string, Record<string, number>>;
  route_confusion: Record<string, Record<string, number>>;
  fraud: { precision: number; recall: number; f1: number; tp: number; fp: number; fn: number; tn: number };
  latency_ms: { mean: number; p95: number };
  misses?: { claim_id: string; scenario: string; expected: string; got: string; signals: string[] }[];
};

type Perturbation = {
  name: string;
  claim_id?: string;
  what?: string;
  expected?: string;
  passed: boolean;
  crashed?: boolean;
  decision?: string;
  route?: string;
  error_state?: string | null;
};

function one(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

/** "undetermined / fraud_review" in French. */
function outcome(text: string): string {
  const [decision, route] = text.split(" / ");
  return `${label(DECISION, decision)} / ${label(ROUTE, route)}`;
}

export default async function Mesures({
  searchParams,
}: {
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>;
}) {
  const params = await searchParams;
  const pick = pickRun({ split: one(params.split), mode: one(params.mode) });
  const { runs, problems } = loadMetrics();
  const run = runs[pick.key] as Run | undefined;
  const rows = compareModes(runs, pick.split) as { mode: string; metrics: Run }[];
  const perturbations = loadPerturbations();
  const items = perturbations.items as Perturbation[];

  return (
    <div className="app">
      <Rail active="mesures" />
      <main className="measures">
        <div className="measures-inner">
        <h1>Mesures</h1>
        {problems.length > 0 && (
          <div className="alert" role="alert">
            Mesures ignorées car incomplètes :{" "}
            {problems.map((p: { run: string; reason: string }) => `${p.run} (${p.reason})`).join(" ; ")}
          </div>
        )}

        <div className="pickers">
          <div className="segments" role="group" aria-label="Jeu de données">
            {SPLITS.map((s: string) => (
              <Link
                key={s}
                href={{ pathname: "/mesures", query: { split: s, mode: pick.mode } }}
                className={s === pick.split ? "segment active" : "segment"}
                aria-current={s === pick.split ? "true" : undefined}
              >
                Jeu {label(SPLIT, s)}
              </Link>
            ))}
          </div>
          <div className="segments" role="group" aria-label="Mode">
            {MODES.map((m: { id: string }) =>
              runs[runKey(pick.split, m.id)] ? (
                <Link
                  key={m.id}
                  href={{ pathname: "/mesures", query: { split: pick.split, mode: m.id } }}
                  className={m.id === pick.mode ? "segment active" : "segment"}
                  aria-current={m.id === pick.mode ? "true" : undefined}
                >
                  {label(MODE, m.id)}
                </Link>
              ) : (
                <span key={m.id} className="segment disabled" title="Mode non mesuré sur ce jeu">
                  {label(MODE, m.id)}
                </span>
              ),
            )}
          </div>
        </div>

        <p className="banner">
          {pick.split === "holdout"
            ? "Jeu holdout : 30 dossiers générés avec une graine jamais utilisée, après la dernière correction des règles, et mesurés une seule fois. C'est le chiffre qui fait foi pour le code actuel."
            : pick.split === "test"
              ? "Jeu test v1 : 30 dossiers mesurés une seule fois à la fin de la couche 2, avec les règles de l'époque. Gardé tel quel pour l'historique : il n'a pas été re-mesuré après la correction des poids de fraude et des synonymes de zone."
              : "Jeu dev : 30 dossiers utilisés pour régler les seuils et les règles. Ses chiffres sont donc optimistes ; le jeu holdout fait foi."}
        </p>

        {!run ? (
          <p className="empty">Ce mode n&apos;a pas été mesuré sur ce jeu. Lancez eval/evaluate.py.</p>
        ) : (
          <>
            <h2>
              Jeu {label(SPLIT, pick.split)}, mode {label(MODE, pick.mode)} : {run.claims} dossiers étiquetés
            </h2>
            <dl className="tiles">
              <Tile name="Exactitude des décisions" value={pct1(run.decision_accuracy)} />
              <Tile name="Exactitude du routage" value={pct1(run.route_accuracy)} />
              <Tile
                name="Décisions automatiques / erronées"
                value={`${run.automatic_decisions} / ${run.wrong_automatic_decisions?.length ?? "-"}`}
                hint="Une décision automatique erronée paie ou refuse sans humain à tort."
              />
              <Tile name="Taux de revue humaine ou fraude" value={pct1(run.human_review_rate)} />
              <Tile
                name="Revue fraude : précision / rappel"
                value={`${pct1(run.fraud.precision)} / ${pct1(run.fraud.recall)}`}
                hint={`F1 ${pct1(run.fraud.f1)}. VP ${run.fraud.tp}, FP ${run.fraud.fp}, FN ${run.fraud.fn}, VN ${run.fraud.tn}. Un score n'est jamais une preuve.`}
              />
              <Tile name="Latence moyenne / p95" value={`${duration(run.latency_ms.mean)} / ${duration(run.latency_ms.p95)}`} />
            </dl>
            <p className="fine">Citations invalides : {pct1(run.invalid_citation_rate)} des decisions.</p>

            <div className="matrices">
              <Matrix title="Décision attendue et décision obtenue" data={run.decision_confusion} names={DECISION} />
              <Matrix title="Routage attendu et routage obtenu" data={run.route_confusion} names={ROUTE} />
            </div>
          </>
        )}

        {rows.length > 0 && (
          <section>
            <h3>Les modes comparés sur le jeu {label(SPLIT, pick.split)}</h3>
            <table>
              <thead>
                <tr>
                  <th scope="col">Mode</th>
                  <th scope="col" className="n">Décisions</th>
                  <th scope="col" className="n">Routage</th>
                  <th scope="col" className="n">Automatiques / erronées</th>
                  <th scope="col" className="n">Taux de revue</th>
                  <th scope="col" className="n">Fraude précision / rappel</th>
                  <th scope="col" className="n">Latence moyenne / p95</th>
                </tr>
              </thead>
              <tbody>
                {rows.map(({ mode, metrics: m }) => (
                  <tr key={mode} className={mode === pick.mode ? "current" : undefined}>
                    <th scope="row">{label(MODE, mode)}</th>
                    <td className="n">{pct1(m.decision_accuracy)}</td>
                    <td className="n">{pct1(m.route_accuracy)}</td>
                    <td className="n">
                      {m.automatic_decisions} / {m.wrong_automatic_decisions?.length ?? "-"}
                    </td>
                    <td className="n">{pct1(m.human_review_rate)}</td>
                    <td className="n">
                      {pct1(m.fraud.precision)} / {pct1(m.fraud.recall)}
                    </td>
                    <td className="n">
                      {duration(m.latency_ms.mean)} / {duration(m.latency_ms.p95)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        )}

        {run && (
          <section>
            <h3>Dossiers mal décidés ou mal routés ({run.misses?.length ?? 0})</h3>
            {!run.misses?.length ? (
              <p className="empty">Aucun.</p>
            ) : (
              <table>
                <thead>
                  <tr>
                    <th scope="col">Dossier</th>
                    <th scope="col">Scénario</th>
                    <th scope="col">Attendu</th>
                    <th scope="col">Obtenu</th>
                    <th scope="col">Signaux</th>
                  </tr>
                </thead>
                <tbody>
                  {run.misses.map((miss) => (
                    <tr key={miss.claim_id}>
                      <td>
                        <code>{miss.claim_id}</code>
                      </td>
                      <td>{label(SCENARIO, miss.scenario)}</td>
                      <td>{outcome(miss.expected)}</td>
                      <td>{outcome(miss.got)}</td>
                      <td>{miss.signals.length ? miss.signals.join(", ") : "-"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>
        )}

        <section>
          <h3>
            Perturbations : {perturbations.passed} sur {items.length} réussies
          </h3>
          {perturbations.problems.length > 0 && (
            <p className="alert">{perturbations.problems.length} entrée(s) de perturbation illisible(s).</p>
          )}
          <table>
            <thead>
              <tr>
                <th scope="col">Changement</th>
                <th scope="col">Attendu</th>
                <th scope="col">Obtenu</th>
                <th scope="col">Résultat</th>
              </tr>
            </thead>
            <tbody>
              {items.map((p) => (
                <tr key={p.name}>
                  <td>
                    {PERTURBATION[p.name]?.what ?? p.what ?? p.name}
                    {p.claim_id && <span className="ref">{p.claim_id}</span>}
                  </td>
                  <td>{PERTURBATION[p.name]?.expected ?? p.expected}</td>
                  <td>
                    {p.crashed
                      ? "Plantage"
                      : `${label(DECISION, p.decision)} / ${label(ROUTE, p.route)}${p.error_state ? ` (${p.error_state})` : ""}`}
                  </td>
                  <td className={p.passed ? "pass" : "fail"}>{p.passed ? "Réussi" : "Échec"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        </div>
      </main>
    </div>
  );
}

function Tile({ name, value, hint }: { name: string; value: string; hint?: string }) {
  return (
    <div className="tile">
      <dt>{name}</dt>
      <dd>{value}</dd>
      {hint && <dd className="hint">{hint}</dd>}
    </div>
  );
}

function Matrix({
  title,
  data,
  names,
}: {
  title: string;
  data: Record<string, Record<string, number>>;
  names: Record<string, string>;
}) {
  const labels = Object.keys(data);
  return (
    <figure className="matrix">
      <figcaption>
        {title}
        <span>Lignes : attendu. Colonnes : obtenu. Diagonale : correct.</span>
      </figcaption>
      <table>
        <thead>
          <tr>
            <td />
            {labels.map((col) => (
              <th key={col} scope="col">
                {label(names, col)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {labels.map((row) => (
            <tr key={row}>
              <th scope="row">{label(names, row)}</th>
              {labels.map((col) => {
                const n = data[row]?.[col] ?? 0;
                const kind = row === col ? "right" : n > 0 ? "wrong" : "zero";
                return (
                  <td key={col} className={`cell ${kind}`}>
                    {n}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}
