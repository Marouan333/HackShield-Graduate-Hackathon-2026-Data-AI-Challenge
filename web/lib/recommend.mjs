// The one next step shown at the top of a claim. Derived from the machine decision only; it never decides.

const EUR = new Intl.NumberFormat("fr-FR", { style: "currency", currency: "EUR" });
const UNREADABLE = ["invalid_input", "low_quality", "extraction_failed"];

/**
 * @param {{ decision: string, route: string, fraud_signals?: string[], eligible_amount_eur?: number | null,
 *           citations?: string[], error_state?: string | null }} d
 * @returns {{ kind: "none" | "check" | "request" | "confirm" | "resend" | "manual", text: string }}
 */
export function recommend(d) {
  const signals = d.fraud_signals?.length ?? 0;
  if (d.error_state && UNREADABLE.includes(d.error_state)) {
    return { kind: "resend", text: "Demander à l'assuré de renvoyer la pièce manquante ou illisible." };
  }
  if (d.error_state === "citation_invalid") {
    return { kind: "manual", text: "Décider manuellement : la proposition de la machine citait une preuve inexistante." };
  }
  if (d.route === "fraud_review") {
    return {
      kind: "check",
      text: `Vérifier les ${signals} points signalés avant toute décision. Un score oriente, ce n'est pas une preuve.`,
    };
  }
  if (d.route === "human_review") {
    if (signals > 0) return { kind: "check", text: "Vérifier le point signalé avant toute décision." };
    if (d.decision === "undetermined" && d.citations?.includes("C-03")) {
      return { kind: "request", text: "Demander les pièces manquantes à l'assuré : le courrier est prêt." };
    }
    if (d.decision !== "undetermined") {
      return { kind: "confirm", text: "Confirmer la proposition : une preuve citée a été lue avec une confiance faible." };
    }
    return { kind: "manual", text: "Décider manuellement à partir des preuves." };
  }
  if (d.decision === "covered") {
    const amount = typeof d.eligible_amount_eur === "number" ? ` de ${EUR.format(d.eligible_amount_eur)}` : "";
    return { kind: "none", text: `Aucune action : prise en charge automatique${amount}, courrier prêt.` };
  }
  return { kind: "none", text: "Aucune action : refus automatique fondé sur le contrat, courrier prêt." };
}
