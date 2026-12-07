"use client";

import { useState } from "react";
import { cropStyle } from "@/lib/review";
import type { Box } from "@/lib/types";

/** Shows the part of a keyframe around a finding, with the box outlined; the whole frame when there is no box. */
export function Evidence({ url, box, label, tone }: { url: string | null; box: Box | null; label: string; tone: string }) {
  const [size, setSize] = useState<{ w: number; h: number } | null>(null);
  if (!url) return <div className="grid aspect-[4/3] place-items-center rounded-md bg-line/50 text-sm text-muted">No frame for this view</div>;
  const s = size ? cropStyle(box, size.w, size.h) : null;
  return (
    <figure>
      <div className="relative overflow-hidden rounded-md bg-ink" style={{ aspectRatio: s ? `${s.crop.w} / ${s.crop.h}` : "4 / 3", maxHeight: "22rem" }}>
        {/* eslint-disable-next-line @next/next/no-img-element -- private media behind the session cookie */}
        <img
          src={url}
          alt={label}
          onLoad={(e) => setSize({ w: e.currentTarget.naturalWidth, h: e.currentTarget.naturalHeight })}
          className="absolute max-w-none"
          style={s ? {
            width: `${(size!.w / s.crop.w) * 100}%`,
            left: `${(-s.crop.x / s.crop.w) * 100}%`,
            top: `${(-s.crop.y / s.crop.h) * 100}%`,
          } : { width: "100%", opacity: 0 }}
        />
        {s?.box && (
          <span className="absolute rounded-sm border-[3px]" aria-hidden
            style={{ borderColor: tone, left: `${s.box.left}%`, top: `${s.box.top}%`, width: `${s.box.width}%`, height: `${s.box.height}%` }} />
        )}
      </div>
      <figcaption className="mt-1 text-sm text-muted">{label}</figcaption>
    </figure>
  );
}
