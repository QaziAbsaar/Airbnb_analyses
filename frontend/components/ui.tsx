"use client";

import type { ReactNode } from "react";

export function ErrorNote({ error }: { error: string | null }) {
  if (!error) return null;
  return (
    <p role="alert" className="rounded-md border-l-4 border-high bg-high/5 px-3 py-2 text-sm text-high">
      {error}
    </p>
  );
}

export function Loading({ what = "Loading" }: { what?: string }) {
  return <p className="text-muted">{what}…</p>;
}

export function Section({ title, action, children }: { title: string; action?: ReactNode; children: ReactNode }) {
  return (
    <section className="mt-8">
      <div className="mb-3 flex items-end justify-between gap-3 border-b border-line pb-2">
        <h2 className="text-lg font-bold">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}

export function errText(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}
