"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ErrorNote, errText, Loading, Section } from "@/components/ui";
import { api } from "@/lib/api";
import { JOB_LABEL, TONE_CLASS, when } from "@/lib/rooms";
import type { Inspection } from "@/lib/types";

const RUNNING = new Set(["queued", "processing"]);

export function InspectionScreen() {
  const { id } = useParams<{ id: string }>();
  const [insp, setInsp] = useState<Inspection | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => api<Inspection>(`/inspections/${id}`).then(setInsp, (e) => setError(errText(e))), [id]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (!insp || !RUNNING.has(insp.status)) return;
    const t = setTimeout(load, 2000);
    return () => clearTimeout(t);
  }, [insp, load]);

  async function retry() {
    setError(null);
    try {
      await api(`/inspections/${id}/retry`, { method: "POST" });
      await load();
    } catch (e) {
      setError(errText(e));
    }
  }

  if (!insp) return error ? <ErrorNote error={error} /> : <Loading what="Loading video" />;
  const s = JOB_LABEL[insp.status];
  const missing = insp.missing_views ?? [];

  return (
    <>
      <Link href={`/rooms/${insp.room_id}`} className="text-sm text-corridor underline-offset-4 hover:underline">
        Back to room
      </Link>
      <h1 className="mt-2 text-2xl font-bold capitalize">{insp.stage} video</h1>
      <p className="text-muted">{when(insp.created_at)}</p>
      <p className={`mt-3 text-lg font-semibold ${TONE_CLASS[s.tone]}`} aria-live="polite">
        {RUNNING.has(insp.status) ? "Finding the best frame for each viewpoint…" : s.label}
      </p>
      <div className="mt-3">
        <ErrorNote error={error} />
      </div>

      {insp.status === "failed" && (
        <div className="mt-3 space-y-3">
          <ErrorNote error={`Processing stopped: ${insp.error ?? "unknown error"}`} />
          <button className="btn" onClick={retry}>Try again</button>
        </div>
      )}

      {missing.length > 0 && (
        <div className="mt-4 rounded-md border-l-4 border-medium bg-white p-4">
          <p className="font-semibold">No clear frame for: {missing.join(", ")}</p>
          <p className="mt-1 text-sm text-muted">
            These spots will not be checked. Record the video again and hold still at each of them for two seconds.
          </p>
          <Link href={`/rooms/${insp.room_id}/capture?stage=${insp.stage}`} className="btn mt-3">
            Record {insp.stage} video again
          </Link>
        </div>
      )}

      {insp.keyframes.length > 0 && (
        <Section title="Frames picked from the video">
          <ul className="grid grid-cols-2 gap-3 md:grid-cols-3">
            {insp.keyframes.map((k) => (
              <li key={k.view_id} className="overflow-hidden rounded-md border border-line bg-white">
                {/* eslint-disable-next-line @next/next/no-img-element -- private media behind the session cookie */}
                <img src={k.url} alt={`Frame for ${k.view_id}`} className="aspect-[4/3] w-full object-cover" />
                <p className="p-2 font-semibold">{k.view_id}</p>
              </li>
            ))}
          </ul>
        </Section>
      )}
    </>
  );
}
