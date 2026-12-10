// French labels for the values the pipeline writes. Unknown values are shown as they are.

export const DECISION: Record<string, string> = {
  covered: "Couvert",
  not_covered: "Non couvert",
  undetermined: "A determiner",
};

export const ROUTE: Record<string, string> = {
  automatic: "Automatique",
  human_review: "Revue humaine",
  fraud_review: "Revue fraude",
};

export const REVIEW_ACTION: Record<string, string> = {
  covered: "Couvert",
  not_covered: "Non couvert",
  request_documents: "Demande de pieces",
};

export const RISK: Record<string, string> = {
  low: "faible",
  medium: "moyen",
  high: "eleve",
  unknown: "inconnu",
};

export const ERROR_STATE: Record<string, string> = {
  invalid_input: "Piece invalide ou manquante",
  low_quality: "Piece illisible",
  extraction_failed: "Extraction rejetee par le schema",
  citation_invalid: "Citation invalide, decision rejetee",
  needs_human_review: "Decision humaine requise",
};

export const SIGNAL: Record<string, string> = {
  amount_far_above_estimate: "Montant declare tres superieur au devis",
  estimate_dated_before_incident: "Devis date avant le sinistre",
  damage_zone_mismatch: "Zone abimee absente du devis",
};

export const SOURCE: Record<string, string> = {
  form: "Formulaire",
  image: "Photo",
  pdf: "Devis",
  contract: "Contrat",
  audio: "Audio",
};

export function method(value: unknown): string {
  if (typeof value !== "string") return "Regles";
  if (value === "svg_caption") return "Legende du fichier";
  if (value.startsWith("vision:")) return `Modele de vision (${value.slice(7)})`;
  if (value.startsWith("llm:")) return `Modele de langage (${value.slice(4)})`;
  return value;
}

export function label(map: Record<string, string>, value: string | null | undefined): string {
  if (!value) return "-";
  return map[value] ?? value;
}

const EUR = new Intl.NumberFormat("fr-FR", { style: "currency", currency: "EUR" });

export function euros(value: number | null | undefined): string {
  return typeof value === "number" ? EUR.format(value) : "-";
}

export function percent(value: number | null | undefined): string {
  return typeof value === "number" ? `${Math.round(value * 100)} %` : "-";
}

const WHEN = new Intl.DateTimeFormat("fr-FR", { dateStyle: "short", timeStyle: "short" });

export function when(iso: string): string {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? iso : WHEN.format(date);
}
