"use server";

import { redirect } from "next/navigation";

import { recordReview } from "@/lib/reviews.mjs";

const VIEWS = ["a_traiter", "auto", "tous"];

/** Appends one reviewer action. Next.js refuses the call when Origin and Host differ. */
export async function submitReview(formData: FormData) {
  const claimId = String(formData.get("claim_id") ?? "");
  const result = recordReview(undefined, {
    claimId,
    action: formData.get("action"),
    note: formData.get("note"),
  });
  const params = new URLSearchParams({ id: claimId });
  const view = String(formData.get("vue") ?? "");
  if (VIEWS.includes(view)) params.set("vue", view);
  if (result.ok) {
    params.set("saved", "1");
    params.set("onglet", "historique");
  } else {
    params.set("error", result.code);
  }
  redirect(`/?${params.toString()}#decision`);
}
