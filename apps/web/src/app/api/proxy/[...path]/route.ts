import { createServerClient } from "@supabase/ssr";
import { cookies } from "next/headers";
import { NextRequest, NextResponse } from "next/server";

const allowedMethods = new Set(["GET", "POST", "PUT", "PATCH", "DELETE"]);

async function proxy(request: NextRequest) {
  if (!allowedMethods.has(request.method)) {
    return NextResponse.json({ detail: "method not allowed" }, { status: 405 });
  }

  const apiBase = process.env.API_BASE_URL;
  if (!apiBase) {
    return NextResponse.json({ detail: "API_BASE_URL is not configured" }, { status: 503 });
  }

  const expectedOrigin = new URL(request.url).origin;
  if (request.method !== "GET" && request.headers.get("origin") !== expectedOrigin) {
    return NextResponse.json({ detail: "invalid request origin" }, { status: 403 });
  }

  const cookieStore = await cookies();
  const supabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const publishableKey = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
  if (!supabaseUrl || !publishableKey) {
    return NextResponse.json({ detail: "Supabase Auth is not configured" }, { status: 503 });
  }

  const supabase = createServerClient(supabaseUrl, publishableKey, {
    cookies: {
      getAll: () => cookieStore.getAll(),
      setAll: (values) => {
        values.forEach(({ name, value, options }) => cookieStore.set(name, value, options));
      },
    },
  });
  const { data: claimsData } = await supabase.auth.getClaims();
  if (!claimsData?.claims) {
    return NextResponse.json({ detail: "authentication required" }, { status: 401 });
  }
  const { data: sessionData } = await supabase.auth.getSession();
  const accessToken = sessionData.session?.access_token;
  if (!accessToken) return NextResponse.json({ detail: "authentication required" }, { status: 401 });

  const path = request.nextUrl.pathname.replace(/^\/api\/proxy/, "");
  if (!path.startsWith("/v1/")) {
    return NextResponse.json({ detail: "only /v1 API paths are allowed" }, { status: 404 });
  }

  const target = new URL(`${apiBase.replace(/\/+$/, "")}${path}`);
  target.search = request.nextUrl.search;
  const headers = new Headers({
    Authorization: `Bearer ${accessToken}`,
    Accept: request.headers.get("accept") ?? "application/json",
  });
  const contentType = request.headers.get("content-type");
  if (contentType) headers.set("Content-Type", contentType);
  const correlationId = request.headers.get("x-correlation-id");
  if (correlationId) headers.set("X-Correlation-Id", correlationId);

  const response = await fetch(target, {
    method: request.method,
    headers,
    body: request.method === "GET" ? undefined : await request.arrayBuffer(),
    cache: "no-store",
  });
  const responseHeaders = new Headers();
  for (const name of ["content-type", "x-correlation-id"]) {
    const value = response.headers.get(name);
    if (value) responseHeaders.set(name, value);
  }
  return new NextResponse(response.body, {
    status: response.status,
    headers: responseHeaders,
  });
}

export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const PATCH = proxy;
export const DELETE = proxy;
