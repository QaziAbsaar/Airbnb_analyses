"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { Evidence } from "@/components/Evidence";
import { ErrorNote, errText, Loading, Section } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { reportState } from "@/lib/review";
import { when } from "@/lib/rooms";
import type { Comparison, Finding } from "@/lib/types";

const KIND: Record<Finding["type"], string> = {
  missing: "Missing",
  moved: "Moved",
  new_item: "New item",
  damage: "Damage",
  unchanged: "Unchanged",
  not_verifiable: "Could not check",
};
const SEV_COLOR = { high: "var(--color-high)", medium: "var(--color-medium)", low: "var(--color-low)" } as const;

export function ReviewScreen() {
  const { id } = useParams<{ id: string }>();
  const [c, setC] = useState<Comparison | null>(null);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);

  const load = useCallback(async () => {
    try {
      const comp = await api<Comparison>(`/comparisons/${id}`);
      setC(comp);
      if (comp.status === "done") setFindings(await api<Finding[]>(`/comparisons/${id}/findings`));
    } catch (e) {
      setError(errText(e));
    }
  }, [id]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- async fetch; state is set after the await
    load();
  }, [load]);

  useEffect(() => {
    if (!c || (c.status !== "queued" && c.status !== "processing")) return;
    const t = setTimeout(load, 2000);
    return () => clearTimeout(t);
  }, [c, load]);

  async function decide(f: Finding, review_status: "confirmed" | "rejected", note: string) {
    setError(null);
    try {
      await api(`/findings/${f.id}`, { method: "PATCH", body: { review_status, note: note.trim() || null } });
      await load();
    } catch (e) {
      setError(errText(e));
    }
  }

  async function download() {
    setDownloading(true);
    setError(null);
    try {
      const res = await fetch(`/api/comparisons/${id}/report.pdf`, { credentials: "include" });
      if (!res.ok) throw new ApiError((await res.json().catch(() => null))?.detail ?? `Report failed (${res.status}).`, res.status);
      const a = document.createElement("a");
      a.href = URL.createObjectURL(await res.blob());
      a.download = `inspection-${id}.pdf`;
      a.click();
      URL.revokeObjectURL(a.href);
      await load();
    } catch (e) {
      setError(errText(e));
    } finally {
      setDownloading(false);
    }
  }

  async function retry() {
    try {
      await api(`/comparisons/${id}/retry`, { method: "POST" });
      await load();
    } catch (e) {
      setError(errText(e));
    }
  }

  if (!c) return error ? <ErrorNote error={error} /> : <Loading what="Loading findings" />;
  const report = reportState(c);
  const locked = c.reported_at !== null;
  const toReview = findings.filter((f) => f.type !== "unchanged");
  const unchanged = findings.filter((f) => f.type === "unchanged");

  return (
    <>
      <Link href={`/rooms/${c.room_id}`} className="text-sm text-corridor underline-offset-4 hover:underline">
        Back to room
      </Link>
      <h1 className="mt-2 text-2xl font-bold">Before and after</h1>
      <p className="text-muted">Compared {when(c.created_at)}</p>

      <div className="sticky top-0 z-10 -mx-4 mt-4 flex flex-wrap items-center justify-between gap-3 border-b border-line bg-linen/95 px-4 py-3 backdrop-blur">
        <p className="text-sm">
          <span className="wide text-2xl font-extrabold">{c.counts.pending}</span> <span className="text-muted">to review</span>
          <span className="ml-4 font-semibold text-ok">{c.counts.confirmed} confirmed</span>
          <span className="ml-3 text-muted">{c.counts.rejected} rejected</span>
        </p>
        <div className="text-right">
          <button className="btn" onClick={download} disabled={!report.enabled || downloading}>
            {downloading ? "Preparing report…" : "Download report"}
          </button>
          <p className="mt-1 text-xs text-muted">{report.reason}</p>
        </div>
      </div>

      <div className="mt-4">
        <ErrorNote error={error} />
      </div>

      {(c.status === "queued" || c.status === "processing") && (
        <p className="mt-6 text-lg text-muted" aria-live="polite">Comparing the two videos. This can take a few minutes…</p>
      )}
      {c.status === "failed" && (
        <div className="mt-6 space-y-3">
          <ErrorNote error={`The comparison stopped: ${c.error ?? "unknown error"}`} />
          <button className="btn" onClick={retry}>Try again</button>
        </div>
      )}

      {c.missing_views.length > 0 && (
        <p className="mt-4 rounded-md border-l-4 border-medium bg-white p-3 text-sm">
          <span className="font-semibold">Not checked:</span> {c.missing_views.join(", ")}. These viewpoints had no clear frame in one of the videos.
        </p>
      )}

      {c.status === "done" && toReview.length === 0 && (
        <p className="mt-6 text-lg">No differences found. Download the report to record a clean check-out.</p>
      )}

      <ol className="mt-4 space-y-5">
        {toReview.map((f) => (
          <FindingCard key={f.id} f={f} locked={locked || downloading} onDecide={decide} />
        ))}
      </ol>

      {unchanged.length > 0 && (
        <Section title="Items that did not change">
          <details>
            <summary className="cursor-pointer text-corridor">Show {unchanged.length} unchanged {unchanged.length === 1 ? "item" : "items"}</summary>
            <ul className="mt-2 columns-2 text-sm text-muted sm:columns-3">
              {unchanged.map((f) => (
                <li key={f.id}>{f.label} <span className="text-xs">({f.view_id})</span></li>
              ))}
            </ul>
          </details>
        </Section>
      )}
    </>
  );
}

function FindingCard({ f, locked, onDecide }: {
  f: Finding; locked: boolean; onDecide: (f: Finding, s: "confirmed" | "rejected", note: string) => Promise<void>;
}) {
  const [note, setNote] = useState(f.reviewer_note ?? "");
  const [busy, setBusy] = useState(false);
  const sev = f.severity ?? "low";
  const color = SEV_COLOR[sev];
  const title = f.type === "damage" ? `Damage: ${f.damage_type && f.damage_type !== "unknown" ? f.damage_type : "unclassified"}` : `${KIND[f.type]}: ${f.label}`;

  async function act(s: "confirmed" | "rejected") {
    setBusy(true);
    await onDecide(f, s, note);
    setBusy(false);
  }

  return (
    <li className="rounded-md border border-line bg-white p-4" style={{ boxShadow: `inset 6px 0 0 ${color}` }}>
      <div className="flex flex-wrap items-baseline justify-between gap-2 pl-2">
        <h3 className="text-lg font-bold">{title}</h3>
        <p className="text-sm">
          <span className="font-semibold" style={{ color }}>{f.severity ? `${f.severity[0].toUpperCase()}${f.severity.slice(1)} severity` : "No severity"}</span>
          <span className="ml-3 text-muted">AI confidence {Math.round(f.confidence * 100)}%</span>
          <span className="ml-3 text-muted">View {f.view_id}</span>
        </p>
      </div>
      <div className="mt-3 grid grid-cols-2 gap-3 pl-2">
        <Evidence url={f.before_url} box={f.box_before} label="Before (check-in)" tone="var(--color-ok)" />
        <Evidence url={f.after_url} box={f.box_after} label="After (check-out)" tone={color} />
      </div>
      <div className="mt-3 pl-2">
        {f.review_status !== "pending" && (
          <p className={`mb-2 font-semibold ${f.review_status === "confirmed" ? "text-ok" : "text-muted"}`}>
            {f.review_status === "confirmed" ? "Confirmed" : "Rejected"}
            {f.reviewer_note && <span className="font-normal text-muted">: {f.reviewer_note}</span>}
          </p>
        )}
        {!locked && (
          <div className="flex flex-wrap items-end gap-2">
            <label className="w-full sm:w-auto sm:min-w-48 sm:flex-1">
              <span className="sr-only">Note for {title}</span>
              <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={2000} placeholder="Note (optional), e.g. checked on site" className="field" />
            </label>
            <button className="btn" disabled={busy} onClick={() => act("confirmed")}>Confirm</button>
            <button className="btn btn-quiet" disabled={busy} onClick={() => act("rejected")}>Reject</button>
          </div>
        )}
      </div>
    </li>
  );
}
