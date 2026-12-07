import type { Inspection } from "./types";

// Same rule as the backend's storage.VIEW_ID.
export const isValidViewId = (v: string) => /^[a-z0-9_-]{1,40}$/.test(v);

export function toViewId(name: string): string {
  return name
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9_-]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 40);
}

const READY = new Set(["done", "needs_recapture"]);

/** Newest processed before video, and a processed after video recorded later. */
export function pickPair(inspections: Inspection[]): { before: number; after: number } | { reason: string } {
  const ready = inspections.filter((i) => READY.has(i.status)).sort((a, b) => b.id - a.id);
  const before = ready.find((i) => i.stage === "before");
  if (!before) return { reason: "Record a before video first." };
  const after = ready.find((i) => i.stage === "after" && i.id > before.id);
  if (!after) return { reason: "Record the after video for this stay." };
  return { before: before.id, after: after.id };
}
