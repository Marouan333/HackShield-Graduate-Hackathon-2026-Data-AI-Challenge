"use server";

import { redirect } from "next/navigation";

import { recordReview } from "@/lib/reviews.mjs";
import { ROUTE_ORDER } from "@/lib/results.mjs";

/** Appends one reviewer action. Next.js refuses the call when Origin and Host differ. */
export async function submitReview(formData: FormData) {
  const claimId = String(formData.get("claim_id") ?? "");
  const result = recordReview(undefined, {
    claimId,
    action: formData.get("action"),
    note: formData.get("note"),
  });
  const params = new URLSearchParams({ id: claimId });
  const route = String(formData.get("route_filter") ?? "");
  if (ROUTE_ORDER.includes(route)) params.set("route", route);
  if (result.ok) params.set("saved", "1");
  else params.set("error", result.code);
  redirect(`/?${params.toString()}`);
}
