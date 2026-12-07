"use client";

import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { use, useEffect, useRef, useState } from "react";
import { browser } from "react-dom";
import { ErrorNote, errText, Loading } from "@/components/ui";
import { api } from "@/lib/api";
import { nextView, pickMimeType } from "@/lib/capture";
import type { Room } from "@/lib/types";

type Mode = "starting" | "live" | "fallback";

const canRecord = () =>
  !!navigator.mediaDevices?.getUserMedia &&
  typeof MediaRecorder !== "undefined" &&
  pickMimeType((t) => MediaRecorder.isTypeSupported(t)) !== null;

export function CaptureScreen() {
  use(browser("Camera access only exists in the browser."));
  const { id } = useParams<{ id: string }>();
  const stage = useSearchParams().get("stage") === "after" ? "after" : "before";
  const [room, setRoom] = useState<Room | null>(null);
  const [mode, setMode] = useState<Mode>(() => (canRecord() ? "starting" : "fallback"));
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [done, setDone] = useState<string[]>([]);
  const [showGuide, setShowGuide] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const pending = useRef<{ file: Blob; name: string } | null>(null); // kept until the upload succeeds
  const [canRetry, setCanRetry] = useState(false);
  const router = useRouter();

  useEffect(() => {
    api<Room>(`/rooms/${id}`).then(setRoom, (e) => setError(errText(e)));
  }, [id]);

  useEffect(() => {
    if (!canRecord()) return;
    let cancelled = false;
    navigator.mediaDevices
      .getUserMedia({ video: { facingMode: { ideal: "environment" }, width: { ideal: 1920 }, height: { ideal: 1080 } }, audio: false })
      .then((stream) => {
        if (cancelled) return stream.getTracks().forEach((t) => t.stop());
        streamRef.current = stream;
        if (videoRef.current) videoRef.current.srcObject = stream;
        setMode("live");
      })
      .catch(() => setMode("fallback"));
    return () => {
      cancelled = true;
      const rec = recorderRef.current;
      if (rec && rec.state !== "inactive") {
        rec.onstop = null; // leaving the page discards the take; never upload a partial video
        rec.ondataavailable = null;
        rec.stop();
      }
      streamRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  useEffect(() => {
    if (!recording && !uploading && !canRetry) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    addEventListener("beforeunload", warn);
    return () => removeEventListener("beforeunload", warn);
  }, [recording, uploading, canRetry]);

  useEffect(() => {
    if (!recording) return;
    const t = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [recording]);

  async function upload(file: Blob, name: string) {
    pending.current = { file, name };
    setUploading(true);
    setCanRetry(false);
    setError(null);
    const fd = new FormData();
    fd.append("stage", stage);
    fd.append("video", file, name);
    try {
      const r = await api<{ id: number }>(`/rooms/${id}/inspections`, { method: "POST", body: fd });
      router.push(`/inspections/${r.id}`);
    } catch (e) {
      setError(`${errText(e)} The recording is kept on this page.`);
      setUploading(false);
      setCanRetry(true);
    }
  }

  function start() {
    const mime = pickMimeType((t) => MediaRecorder.isTypeSupported(t))!;
    const rec = new MediaRecorder(streamRef.current!, { mimeType: mime, videoBitsPerSecond: 8_000_000 });
    chunks.current = [];
    rec.ondataavailable = (e) => e.data.size && chunks.current.push(e.data);
    rec.onstop = () => upload(new Blob(chunks.current, { type: mime }), mime.startsWith("video/mp4") ? "room.mp4" : "room.webm");
    rec.start(1000);
    recorderRef.current = rec;
    setDone([]);
    setSeconds(0);
    setRecording(true);
  }

  function stop() {
    setRecording(false);
    recorderRef.current?.stop();
  }

  if (!room) return error ? <ErrorNote error={error} /> : <Loading what="Loading room" />;
  const views = room.references.map((r) => r.view_id);
  const current = nextView(views, done);
  const guide = room.references.find((r) => r.view_id === current);

  return (
    <div className="mx-auto max-w-2xl">
      <Link href={`/rooms/${id}`} className="text-sm text-corridor underline-offset-4 hover:underline">
        Back to {room.name}
      </Link>
      <h1 className="mt-2 text-2xl font-bold">
        {stage === "before" ? "Before video" : "After video"} <span className="plaque ml-1 text-lg align-middle">{room.name}</span>
      </h1>
      <p className="mt-1 max-w-prose text-muted">
        Walk the room in one take. At each viewpoint, line the camera up with the guide photo and hold still for two seconds.
      </p>
      <div className="mt-3">
        <ErrorNote error={error} />
      </div>

      {mode !== "fallback" && (
        <>
          <div className="relative mt-4 overflow-hidden rounded-md bg-ink">
            <video ref={videoRef} autoPlay playsInline muted className="aspect-[4/3] w-full object-cover" />
            {showGuide && guide && (
              // eslint-disable-next-line @next/next/no-img-element -- private media behind the session cookie
              <img src={guide.url} alt="" aria-hidden className="pointer-events-none absolute inset-0 h-full w-full object-cover opacity-35" />
            )}
            {recording && (
              <span className="absolute left-3 top-3 rounded bg-high px-2 py-0.5 text-sm font-bold text-white">
                Recording {Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, "0")}
              </span>
            )}
            {mode === "starting" && <p className="absolute inset-0 grid place-items-center text-white">Opening camera…</p>}
          </div>

          <ol className="mt-3 flex flex-wrap gap-2" aria-label="Viewpoints to film">
            {views.map((v) => (
              <li key={v}
                className={`rounded-full px-3 py-1 text-sm ${done.includes(v) ? "bg-ok/15 text-ok line-through" : v === current ? "bg-brass text-[#2b1f08] font-bold" : "bg-white text-muted ring-1 ring-line"}`}>
                {v}
              </li>
            ))}
          </ol>

          <div className="mt-4 flex flex-wrap gap-2">
            {canRetry && (
              <button className="btn" onClick={() => upload(pending.current!.file, pending.current!.name)}>Retry upload</button>
            )}
            {!recording ? (
              <button className={canRetry ? "btn btn-quiet" : "btn"} onClick={start} disabled={mode !== "live" || uploading}>
                {uploading ? "Uploading video…" : canRetry ? "Record again" : "Start recording"}
              </button>
            ) : (
              <>
                {current && (
                  <button className="btn btn-quiet" onClick={() => setDone((d) => [...d, current])}>
                    Done with {current}
                  </button>
                )}
                <button className="btn" onClick={stop}>
                  {current ? "Stop and upload" : "All views filmed. Stop and upload"}
                </button>
              </>
            )}
            <button className="btn btn-quiet" onClick={() => setShowGuide((s) => !s)} aria-pressed={showGuide}>
              {showGuide ? "Hide guide photo" : "Show guide photo"}
            </button>
          </div>
        </>
      )}

      {mode === "fallback" && (
        <div className="mt-4 rounded-md border border-line bg-white p-4">
          <p className="font-semibold">Record with your phone&apos;s camera app instead</p>
          <p className="mt-1 text-sm text-muted">
            This browser cannot record here (the page needs HTTPS and camera permission). Film the viewpoints in this order, then choose the video:
            {" "}{views.join(", ")}.
          </p>
          <label className="btn mt-3 cursor-pointer">
            {uploading ? "Uploading video…" : "Choose or record video"}
            <input type="file" accept="video/*" capture="environment" className="sr-only" disabled={uploading}
              onChange={(e) => e.target.files?.[0] && upload(e.target.files[0], e.target.files[0].name)} />
          </label>
        </div>
      )}
    </div>
  );
}
