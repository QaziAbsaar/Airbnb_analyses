import type { Inspection } from "./types";

export type Tone = "muted" | "ok" | "medium" | "high";

export const TONE_CLASS: Record<Tone, string> = {
  muted: "text-muted",
  ok: "text-ok",
  medium: "text-medium",
  high: "text-high",
};

/** One-line state of a room, from its newest inspection. */
export function roomStatus(inspections: Inspection[]): { label: string; tone: Tone } {
  if (inspections.length === 0) return { label: "Not inspected yet", tone: "muted" };
  const last = inspections.reduce((a, b) => (b.id > a.id ? b : a));
  const stage = last.stage;
  const Stage = stage === "before" ? "Before" : "After";
  switch (last.status) {
    case "queued":
    case "processing":
      return { label: `Processing ${stage} video`, tone: "muted" };
    case "failed":
      return { label: `${Stage} video failed`, tone: "high" };
    case "needs_recapture":
      return { label: `Re-record ${stage} video`, tone: "medium" };
    default:
      return stage === "before" ? { label: "Checked in", tone: "ok" } : { label: "Ready to compare", tone: "ok" };
  }
}

export const JOB_LABEL: Record<string, { label: string; tone: Tone }> = {
  queued: { label: "Waiting", tone: "muted" },
  processing: { label: "Processing", tone: "muted" },
  done: { label: "Ready", tone: "ok" },
  needs_recapture: { label: "Some views missing", tone: "medium" },
  failed: { label: "Failed", tone: "high" },
};

export const when = (iso: string) =>
  new Date(iso.endsWith("Z") || iso.includes("+") ? iso : `${iso}Z`).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
