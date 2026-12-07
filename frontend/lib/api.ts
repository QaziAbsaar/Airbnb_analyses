// Thin client for the FastAPI backend, proxied same-origin under /api (see next.config.ts).

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

type Init = { method?: string; body?: unknown };
type Detail = string | { msg: string; loc?: (string | number)[] }[] | undefined;

function detailText(detail: Detail, status: number): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((d) => `${d.loc?.at(-1) ?? "input"}: ${d.msg}`).join("; ");
  return `Request failed (${status}). Try again.`;
}

export function loginUrl(): string {
  return `/login?next=${encodeURIComponent(location.pathname + location.search)}`;
}

export async function api<T = unknown>(path: string, init: Init = {}): Promise<T> {
  const isForm = init.body instanceof FormData;
  const res = await fetch(`/api${path}`, {
    method: init.method ?? "GET",
    credentials: "include",
    headers: init.body === undefined || isForm ? {} : { "content-type": "application/json" },
    body: init.body === undefined ? undefined : isForm ? (init.body as FormData) : JSON.stringify(init.body),
  });
  const data = res.headers.get("content-type")?.includes("json") ? await res.json().catch(() => null) : null;
  if (res.status === 401 && !path.startsWith("/auth/")) location.assign(loginUrl());
  if (!res.ok) throw new ApiError(detailText(data?.detail, res.status), res.status);
  return data as T;
}
