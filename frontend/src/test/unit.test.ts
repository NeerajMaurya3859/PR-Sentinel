import { describe, expect, it, vi } from "vitest";
import { api, ApiError, describeError } from "@/api/client";
import { bytes, duration, shortSha, timeAgo } from "@/lib/format";

describe("format", () => {
  const now = new Date("2026-12-21T12:00:00Z").getTime();
  it("describes relative time", () => {
    expect(timeAgo("2026-12-21T11:59:50Z", now)).toBe("just now");
    expect(timeAgo("2026-12-21T11:00:00Z", now)).toBe("1 hour ago");
    expect(timeAgo("2026-12-19T12:00:00Z", now)).toBe("2 days ago");
    expect(timeAgo(null, now)).toBe("—");
  });
  it("formats durations, sizes and shas", () => {
    expect(duration("2026-12-21T12:00:00Z", "2026-12-21T12:02:05Z")).toBe("2m 5s");
    expect(duration("2026-12-21T12:00:00Z", null)).toBe("—");
    expect(bytes(500_000)).toBe("500 KB");
    expect(bytes(5_000_000)).toBe("5 MB");
    expect(shortSha("abcdef0123456789")).toBe("abcdef0");
  });
});

describe("api client", () => {
  const respond = (status: number, body: unknown) =>
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(body), { status })));

  it("sends the session cookie and returns JSON", async () => {
    respond(200, { ok: 1 });
    expect(await api("/x")).toEqual({ ok: 1 });
    expect((fetch as any).mock.calls[0][1].credentials).toBe("include");
  });
  it("turns the backend error shape into ApiError", async () => {
    respond(401, { error: { code: "not_authenticated", message: "Sign in to continue" } });
    const error: any = await api("/x").catch((e) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect([error.status, error.code]).toEqual([401, "not_authenticated"]);
  });
  it("handles validation errors, server errors and an unreachable API", async () => {
    respond(422, { detail: [{ msg: "bad" }] });
    expect(((await api("/x").catch((e) => e)) as any).code).toBe("invalid_request");
    respond(503, { error: { code: "unavailable", message: "Could not queue the analysis" } });
    expect(describeError(await api("/x").catch((e) => e))).toMatch(/server hit a problem/);
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("failed"); }));
    expect(describeError(await api("/x").catch((e) => e))).toMatch(/Can't reach/);
  });
});
