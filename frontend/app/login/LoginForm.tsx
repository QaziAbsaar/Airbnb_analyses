"use client";

import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { ErrorNote, errText } from "@/components/ui";
import { api } from "@/lib/api";

export function LoginForm() {
  const next = useSearchParams().get("next");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(form: FormData) {
    setBusy(true);
    setError(null);
    try {
      await api("/auth/login", { method: "POST", body: { password: form.get("password") } });
      // only same-site paths, never an absolute URL from the query string
      location.assign(next?.startsWith("/") && !next.startsWith("//") ? next : "/");
    } catch (e) {
      setError(errText(e) === "wrong password" ? "That password is not right. Ask your manager for the staff password." : errText(e));
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto mt-10 max-w-sm">
      <p className="plaque text-2xl">Staff</p>
      <h1 className="mt-6 text-2xl font-bold">Sign in to RoomCheck</h1>
      <p className="mt-1 text-muted">Use the shared staff password.</p>
      <form action={submit} className="mt-6 space-y-3">
        <label className="block">
          <span className="mb-1 block text-sm font-semibold">Staff password</span>
          <input name="password" type="password" required autoComplete="current-password" className="field" autoFocus />
        </label>
        <ErrorNote error={error} />
        <button className="btn w-full" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </div>
  );
}
