import { afterEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";

import { getToken } from "next-auth/jwt";
import { GET } from "./[...path]/route";

vi.mock("next-auth/jwt", () => ({ getToken: vi.fn() }));

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

describe("web API proxy", () => {
  it("requires a signed-in session", async () => {
    vi.stubEnv("API_BASE_URL", "https://api.example.test");
    vi.stubEnv("AUTH_SECRET", "test-secret");
    vi.mocked(getToken).mockResolvedValue(null);

    const response = await GET(
      new NextRequest("https://web.example.test/api/proxy/v1/status"),
    );

    expect(response.status).toBe(401);
    expect(await response.json()).toEqual({ detail: "authentication required" });
  });

  it("forwards only the server-held bearer token to versioned API routes", async () => {
    vi.stubEnv("API_BASE_URL", "https://api.example.test/");
    vi.stubEnv("AUTH_SECRET", "test-secret");
    vi.mocked(getToken).mockResolvedValue({
      apiAccessToken: "access-token",
      apiAccessTokenExpiresAt: Math.floor(Date.now() / 1000) + 300,
    } as never);
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "content-type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const response = await GET(
      new NextRequest("https://web.example.test/api/proxy/v1/status?detail=1"),
    );

    expect(response.status).toBe(200);
    const [url, init] = fetchMock.mock.calls[0] as [URL, RequestInit];
    expect(url.toString()).toBe("https://api.example.test/v1/status?detail=1");
    const headers = new Headers(init.headers);
    expect(headers.get("Authorization")).toBe("Bearer access-token");
    expect(headers.has("X-Tenant-Id")).toBe(false);
    expect(headers.has("X-Role")).toBe(false);
  });

  it("rejects browser writes without a same-origin header", async () => {
    vi.stubEnv("API_BASE_URL", "https://api.example.test");
    const request = new NextRequest("https://web.example.test/api/proxy/v1/costs/ingest", {
      method: "POST",
      body: "{}",
    });

    const response = await (await import("./[...path]/route")).POST(request);

    expect(response.status).toBe(403);
    expect(getToken).not.toHaveBeenCalled();
  });
});
