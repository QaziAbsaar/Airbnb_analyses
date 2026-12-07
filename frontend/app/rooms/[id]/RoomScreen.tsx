"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ErrorNote, errText, Loading, Section } from "@/components/ui";
import { api } from "@/lib/api";
import { isValidViewId, pickPair, toViewId } from "@/lib/room";
import { JOB_LABEL, TONE_CLASS, when } from "@/lib/rooms";
import type { Comparison, Inspection, Room } from "@/lib/types";

export function RoomScreen() {
  const { id } = useParams<{ id: string }>();
  const [room, setRoom] = useState<Room | null>(null);
  const [inspections, setInspections] = useState<Inspection[]>([]);
  const [comparisons, setComparisons] = useState<Comparison[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const router = useRouter();

  const load = useCallback(async () => {
    try {
      const [r, i, c] = await Promise.all([
        api<Room>(`/rooms/${id}`),
        api<Inspection[]>(`/rooms/${id}/inspections`),
        api<Comparison[]>(`/rooms/${id}/comparisons`),
      ]);
      setRoom(r);
      setInspections(i);
      setComparisons(c);
    } catch (e) {
      setError(errText(e));
    }
  }, [id]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- async fetch; state is set after the await
    load();
  }, [load]);

  async function uploadReference(viewId: string, file: File | undefined) {
    if (!file) return;
    setError(null);
    setBusy(viewId);
    const fd = new FormData();
    fd.append("image", file);
    try {
      await api(`/rooms/${id}/references/${viewId}`, { method: "PUT", body: fd });
      await load();
    } catch (e) {
      setError(errText(e));
    } finally {
      setBusy(null);
    }
  }

  async function addView(form: FormData) {
    const viewId = toViewId(String(form.get("name") ?? ""));
    if (!isValidViewId(viewId)) return setError("Name the view with letters or numbers, e.g. “bed” or “bathroom sink”.");
    if (room?.references.some((r) => r.view_id === viewId)) return setError(`A view called “${viewId}” already exists. Use Retake photo instead.`);
    await uploadReference(viewId, form.get("photo") as File);
  }

  async function compare(pair: { before: number; after: number }) {
    setError(null);
    setBusy("compare");
    try {
      const c = await api<{ id: number }>("/comparisons", { method: "POST", body: { before_id: pair.before, after_id: pair.after } });
      router.push(`/comparisons/${c.id}`);
    } catch (e) {
      setError(errText(e));
      setBusy(null);
    }
  }

  if (!room) return error ? <ErrorNote error={error} /> : <Loading what="Loading room" />;
  const pair = pickPair(inspections);
  const hasRefs = room.references.length > 0;

  return (
    <>
      <Link href="/" className="text-sm text-corridor underline-offset-4 hover:underline">
        All rooms
      </Link>
      <h1 className="mt-3">
        <span className="plaque text-3xl sm:text-4xl">{room.name}</span>
      </h1>
      <div className="mt-4">
        <ErrorNote error={error} />
      </div>

      <div className="mt-5 flex flex-wrap gap-2">
        {hasRefs ? (
          <>
            <Link className="btn" href={`/rooms/${id}/capture?stage=before`}>Record before video</Link>
            <Link className="btn" href={`/rooms/${id}/capture?stage=after`}>Record after video</Link>
            <button className="btn btn-quiet" disabled={"reason" in pair || busy === "compare"} onClick={() => "before" in pair && compare(pair)}>
              {busy === "compare" ? "Starting…" : "Compare before and after"}
            </button>
          </>
        ) : (
          <p className="text-muted">Add a photo of each viewpoint below before recording videos.</p>
        )}
      </div>
      {hasRefs && "reason" in pair && <p className="mt-2 text-sm text-muted">{pair.reason}</p>}

      <Section title="Viewpoints">
        <p className="mb-3 max-w-prose text-sm text-muted">
          One photo per spot you check, taken from where you stand when recording. The video is matched against these.
        </p>
        <ul className="grid grid-cols-2 gap-3 md:grid-cols-4">
          {room.references.map((r) => (
            <li key={r.view_id} className="overflow-hidden rounded-md border border-line bg-white">
              {/* eslint-disable-next-line @next/next/no-img-element -- private media behind the session cookie */}
              <img src={r.url} alt={`Reference photo: ${r.view_id}`} className="aspect-[4/3] w-full object-cover" />
              <div className="flex items-center justify-between gap-2 p-2">
                <span className="truncate font-semibold">{r.view_id}</span>
                <label className="cursor-pointer text-sm text-corridor underline-offset-4 hover:underline">
                  {busy === r.view_id ? "Saving…" : "Retake photo"}
                  <input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" className="sr-only"
                    onChange={(e) => uploadReference(r.view_id, e.target.files?.[0])} />
                </label>
              </div>
            </li>
          ))}
        </ul>
        <form action={addView} className="mt-4 flex max-w-xl flex-wrap items-end gap-2">
          <label className="min-w-40 flex-1">
            <span className="mb-1 block text-sm font-semibold">New viewpoint</span>
            <input name="name" required placeholder="e.g. bed, desk, bathroom" className="field" />
          </label>
          <label className="min-w-40 flex-1">
            <span className="mb-1 block text-sm font-semibold">Photo</span>
            <input name="photo" type="file" required accept="image/jpeg,image/png,image/webp" capture="environment" className="block w-full text-sm" />
          </label>
          <button className="btn" disabled={busy !== null}>Add viewpoint</button>
        </form>
      </Section>

      <Section title="Videos">
        {inspections.length === 0 ? (
          <p className="text-muted">No videos yet.</p>
        ) : (
          <ul className="divide-y divide-line rounded-md border border-line bg-white">
            {inspections.map((i) => (
              <li key={i.id}>
                <Link href={`/inspections/${i.id}`} className="flex justify-between gap-3 p-3 hover:bg-linen">
                  <span>
                    <span className="font-semibold capitalize">{i.stage}</span> <span className="text-muted">{when(i.created_at)}</span>
                  </span>
                  <span className={`font-semibold ${TONE_CLASS[JOB_LABEL[i.status].tone]}`}>{JOB_LABEL[i.status].label}</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section title="Comparisons">
        {comparisons.length === 0 ? (
          <p className="text-muted">No comparisons yet.</p>
        ) : (
          <ul className="divide-y divide-line rounded-md border border-line bg-white">
            {comparisons.map((c) => (
              <li key={c.id}>
                <Link href={`/comparisons/${c.id}`} className="flex justify-between gap-3 p-3 hover:bg-linen">
                  <span className="text-muted">{when(c.created_at)}</span>
                  <span className="text-right font-semibold">
                    {c.status !== "done" ? (
                      <span className={TONE_CLASS[JOB_LABEL[c.status].tone]}>{JOB_LABEL[c.status].label}</span>
                    ) : c.reported_at ? (
                      <span className="text-ok">Report issued</span>
                    ) : c.counts.pending ? (
                      <span className="text-medium">{c.counts.pending} to review</span>
                    ) : (
                      <span className="text-ok">Reviewed</span>
                    )}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </>
  );
}
