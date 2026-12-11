import { afterEach, describe, expect, it, vi } from "vitest";

import { apiFetch, resolveBaseUrl } from "./api";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("resolveBaseUrl", () => {
  it("trims trailing slashes", () => {
    expect(resolveBaseUrl("http://api.local/")).toBe("http://api.local");
  });
});

describe("apiFetch", () => {
  it("sends dev-auth headers and no-store", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "content-type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const result = await apiFetch<{ ok: boolean }>("/v1/costs/summary", {
      tenantId: "t1",
      role: "VIEWER",
      actorId: "web-test",
      baseUrl: "http://api.local/",
    });

    expect(result).toEqual({ ok: true });
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("http://api.local/v1/costs/summary");
    const headers = new Headers(init.headers);
    expect(headers.get("X-Tenant-Id")).toBe("t1");
    expect(headers.get("X-Role")).toBe("VIEWER");
    expect(headers.get("X-Actor-Id")).toBe("web-test");
    expect(init.cache).toBe("no-store");
  });

  it("adds a JSON content type for bodies", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ items: [] }), { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await apiFetch("/v1/investigations", { tenantId: "t1", role: "ADMIN" }, {
      method: "POST",
      body: JSON.stringify({ objective: "x" }),
    });

    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(new Headers(init.headers).get("Content-Type")).toBe("application/json");
  });

  it("surfaces API error details", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: "insufficient role" }), { status: 403 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      apiFetch("/v1/costs/summary", { tenantId: "t1", role: "VIEWER" }),
    ).rejects.toThrow("403 insufficient role");
  });
});
