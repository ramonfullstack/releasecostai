"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import {
  apiFetch,
  type CostSummary,
  type InvestigationSummary,
  type KnowledgeDocument,
} from "../../lib/api";
import { createClient } from "../../lib/supabase/client";

const ROLES = ["ADMIN", "OWNER", "FINOPS", "ENGINEER", "AUDITOR", "VIEWER"];

export default function DashboardPage() {
  const supabaseAuthEnabled = process.env.NEXT_PUBLIC_AUTH_MODE === "supabase";
  const [authStatus, setAuthStatus] = useState<"checking" | "signed-in" | "signed-out">(
    supabaseAuthEnabled ? "checking" : "signed-in",
  );
  const [tenantId, setTenantId] = useState("");
  const [role, setRole] = useState("VIEWER");
  const [apiBase, setApiBase] = useState("");
  const [summary, setSummary] = useState<CostSummary | null>(null);
  const [investigations, setInvestigations] = useState<InvestigationSummary[] | null>(null);
  const [documents, setDocuments] = useState<KnowledgeDocument[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!supabaseAuthEnabled) return;

    const supabase = createClient();
    let active = true;
    void supabase.auth.getSession().then(({ data }) => {
      if (active) setAuthStatus(data.session ? "signed-in" : "signed-out");
    });
    const { data } = supabase.auth.onAuthStateChange((_event, session) => {
      setAuthStatus(session ? "signed-in" : "signed-out");
    });

    return () => {
      active = false;
      data.subscription.unsubscribe();
    };
  }, [supabaseAuthEnabled]);

  const ctx = { tenantId, role, baseUrl: apiBase || undefined };

  async function run<T>(fn: () => Promise<T>, apply: (value: T) => void) {
    setBusy(true);
    setError(null);
    try {
      apply(await fn());
    } catch (e) {
      setError(e instanceof Error ? e.message : "request failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main>
      <span className="badge">DASHBOARD</span>
      <h1>Tenant dashboard</h1>
      <p>
        Organization and role are derived from your signed in Supabase identity. API requests
        are sent through the server side session proxy.
      </p>

      {process.env.NODE_ENV === "development" &&
      process.env.NEXT_PUBLIC_AUTH_MODE !== "oidc" ? (
        <div className="panel">
          <label>
            API base
            <input
              value={apiBase}
              onChange={(e) => setApiBase(e.target.value)}
              placeholder="http://localhost:8000"
            />
          </label>
          <label>
            Tenant id
            <input value={tenantId} onChange={(e) => setTenantId(e.target.value)} />
          </label>
          <label>
            Role
            <select value={role} onChange={(e) => setRole(e.target.value)}>
              {ROLES.map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
          </label>
        </div>
      ) : null}

      {authStatus === "checking" ? (
        <p role="status">Checking your Supabase session...</p>
      ) : authStatus === "signed-out" ? (
        <div className="panel">
          <p>Sign in to your workspace before loading costs, investigations, or knowledge.</p>
          <Link className="auth-link" href="/login">Sign in to continue</Link>
        </div>
      ) : (
      <div className="actions">
        <button
          disabled={busy}
          onClick={() =>
            run(
              () => apiFetch<CostSummary>("/v1/costs/summary", ctx),
              (value) => setSummary(value),
            )
          }
        >
          Load costs
        </button>
        <button
          disabled={busy}
          onClick={() =>
            run(
              () =>
                apiFetch<{ items: InvestigationSummary[] }>("/v1/investigations", ctx).then(
                  (r) => r.items,
                ),
              (items) => setInvestigations(items),
            )
          }
        >
          Load investigations
        </button>
        <button
          disabled={busy}
          onClick={() =>
            run(
              () =>
                apiFetch<{ items: KnowledgeDocument[] }>("/v1/knowledge/documents", ctx).then(
                  (r) => r.items,
                ),
              (items) => setDocuments(items),
            )
          }
        >
          Load knowledge
        </button>
      </div>
      )}

      {error ? <p className="error">Error: {error}</p> : null}

      {summary ? (
        <section className="card">
          <h3>Costs · {summary.billing_period ?? "all periods"}</h3>
          <p>
            Total <strong>{summary.total}</strong> {summary.currency} across{" "}
            {summary.record_count} records.
          </p>
          <ul>
            {Object.entries(summary.by_service).map(([service, amount]) => (
              <li key={service}>
                {service}: {amount}
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {investigations ? (
        <section className="card">
          <h3>Investigations ({investigations.length})</h3>
          <ul>
            {investigations.map((inv) => (
              <li key={inv.id}>
                {inv.objective} — <code>{inv.status}</code>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {documents ? (
        <section className="card">
          <h3>Knowledge documents ({documents.length})</h3>
          <ul>
            {documents.map((doc) => (
              <li key={doc.id}>
                {doc.title} — {doc.chunk_count} chunks · <code>{doc.source}</code>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </main>
  );
}
