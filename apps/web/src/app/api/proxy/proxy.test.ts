import { afterEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";

import { createServerClient } from "@supabase/ssr";
import { cookies } from "next/headers";
import { GET, POST } from "./[...path]/route";

vi.mock("@supabase/ssr", () => ({ createServerClient: vi.fn() }));
vi.mock("next/headers", () => ({ cookies: vi.fn() }));

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

function mockAuth(accessToken?: string) {
  vi.mocked(cookies).mockResolvedValue({
    getAll: () => [],
    set: vi.fn(),
  } as never);
  vi.mocked(createServerClient).mockReturnValue({
    auth: {
      getClaims: vi.fn().mockResolvedValue({ data: { claims: accessToken ? { sub: "user" } : null } }),
      getSession: vi.fn().mockResolvedValue({ data: { session: accessToken ? { access_token: accessToken } : null } }),
    },
  } as never);
}

describe("web API proxy", () => {
  it("requires a verified Supabase session", async () => {
    vi.stubEnv("API_BASE_URL", "https://api.example.test");
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", "https://project.supabase.co");
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY", "publishable-key");
    mockAuth();

    const response = await GET(
      new NextRequest("https://web.example.test/api/proxy/v1/status"),
    );

    expect(response.status).toBe(401);
    expect(await response.json()).toEqual({ detail: "authentication required" });
  });

  it("forwards only the server-held bearer token to versioned API routes", async () => {
    vi.stubEnv("API_BASE_URL", "https://api.example.test/");
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", "https://project.supabase.co");
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY", "publishable-key");
    mockAuth("access-token");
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

    const response = await POST(request);

    expect(response.status).toBe(403);
    expect(createServerClient).not.toHaveBeenCalled();
  });
});
