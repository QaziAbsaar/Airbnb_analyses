import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiError } from "./api";

function respond(status: number, body: unknown) {
  const fetchMock = vi.fn(async () => new Response(body === null ? null : JSON.stringify(body), {
    status, headers: { "content-type": "application/json" },
  }));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

afterEach(() => vi.unstubAllGlobals());

describe("api", () => {
  it("sends JSON with credentials under /api", async () => {
    const f = respond(200, { id: 1 });
    expect(await api("/rooms", { method: "POST", body: { name: "101" } })).toEqual({ id: 1 });
    const [url, init] = f.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/rooms");
    expect(init.credentials).toBe("include");
    expect((init.headers as Record<string, string>)["content-type"]).toBe("application/json");
    expect(init.body).toBe('{"name":"101"}');
  });

  it("passes FormData through without a content-type", async () => {
    const f = respond(202, { id: 2 });
    const fd = new FormData();
    await api("/rooms/1/inspections", { method: "POST", body: fd });
    const init = (f.mock.calls[0] as unknown as [string, RequestInit])[1];
    expect(init.body).toBe(fd);
    expect(init.headers).toEqual({});
  });

  it("surfaces the backend detail text", async () => {
    respond(409, { detail: "review every finding before generating the report" });
    const err = (await api("/x").catch((e: unknown) => e)) as ApiError;
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(409);
    expect(err.message).toBe("review every finding before generating the report");
  });

  it("joins validation error messages", async () => {
    respond(422, { detail: [{ msg: "Field required", loc: ["body", "name"] }, { msg: "too long", loc: ["body", "x"] }] });
    const err = (await api("/x").catch((e: unknown) => e)) as ApiError;
    expect(err.message).toBe("name: Field required; x: too long");
  });

  it("sends the user to login on 401 and comes back afterwards", async () => {
    respond(401, { detail: "login required" });
    const assign = vi.fn();
    vi.stubGlobal("location", { pathname: "/rooms/3", search: "?tab=1", assign });
    await api("/rooms/3").catch(() => undefined);
    expect(assign).toHaveBeenCalledWith("/login?next=%2Frooms%2F3%3Ftab%3D1");
  });

  it("does not redirect when the login call itself fails", async () => {
    respond(401, { detail: "wrong password" });
    const assign = vi.fn();
    vi.stubGlobal("location", { pathname: "/login", search: "", assign });
    const err = (await api("/auth/login", { method: "POST", body: { password: "x" } }).catch((e: unknown) => e)) as ApiError;
    expect(assign).not.toHaveBeenCalled();
    expect(err.message).toBe("wrong password");
  });
});

import { safeNext } from "./api";

describe("safeNext", () => {
  const origin = "http://hotel.local";
  it("keeps same-site paths", () => {
    expect(safeNext("/rooms/3?x=1#f", origin)).toBe("/rooms/3?x=1#f");
  });
  it("refuses anything that leaves the site", () => {
    for (const bad of ["//evil.com", "/\\evil.com", "/\t/evil.com", "https://evil.com", "javascript:alert(1)", null, ""]) {
      expect(safeNext(bad, origin)).toBe("/");
    }
  });
});
