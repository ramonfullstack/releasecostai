export type ApiContext = {
  tenantId: string;
  role: string;
  actorId?: string;
  baseUrl?: string;
};

export function resolveBaseUrl(explicit?: string): string {
  const raw =
    explicit ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
  return raw.replace(/\/+$/, "");
}

export async function apiFetch<T>(
  path: string,
  ctx: ApiContext,
  init?: RequestInit,
): Promise<T> {
  const headers = new Headers(init?.headers);
  if (init?.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const isLocalHeaderMode =
    process.env.NODE_ENV === "development" &&
    process.env.NEXT_PUBLIC_AUTH_MODE !== "oidc" &&
    process.env.NEXT_PUBLIC_AUTH_MODE !== "supabase";
  const url = isLocalHeaderMode
    ? `${resolveBaseUrl(ctx.baseUrl)}${path}`
    : `/api/proxy${path}`;
  if (isLocalHeaderMode) {
    headers.set("X-Tenant-Id", ctx.tenantId);
    headers.set("X-Role", ctx.role);
    headers.set("X-Actor-Id", ctx.actorId ?? "web-ui");
  }

  const res = await fetch(url, {
    ...init,
    headers,
    cache: "no-store",
  });

  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = (await res.json()) as { detail?: unknown };
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      // Non-JSON error body: keep the status text.
    }
    throw new Error(`${res.status} ${detail}`);
  }

  return (await res.json()) as T;
}

export type CostSummary = {
  tenant_id: string;
  billing_period: string | null;
  total: string;
  currency: string;
  by_service: Record<string, string>;
  record_count: number;
};

export type InvestigationSummary = {
  id: string;
  objective: string;
  status: string;
  created_at: string;
};

export type KnowledgeDocument = {
  id: string;
  title: string;
  source: string;
  chunk_count: number;
  created_at: string;
};
