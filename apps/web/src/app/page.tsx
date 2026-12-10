const modules = [
  ["Cost Intelligence", "Ingest CUR, detect anomalies, forecast spend."],
  ["Investigations", "Supervisor-led agents correlate cost, infra, deploys, and signals."],
  ["Evidence & Reports", "Every conclusion cites evidence and confidence."],
  ["Governance", "Multi-tenant RBAC, audit trail, approval gates."],
];

export default function Home() {
  return (
    <main>
      <span className="badge">FOUNDATION · VERCEL-FIRST</span>
      <h1>ReleaseCost AI</h1>
      <p>
        Evidence-based cloud cost and operational investigations. This is the Phase 0
        foundation scaffold — domain modules, agents, and integrations are implemented incrementally.
      </p>
      <div className="grid">
        {modules.map(([title, desc]) => (
          <div className="card" key={title}>
            <h3>{title}</h3>
            <p>{desc}</p>
          </div>
        ))}
      </div>
      <p style={{ marginTop: 32 }}>
        Health: <code>/api/health</code> · API meta: <code>/v1/meta</code> · MCP: <code>/v1/mcp/tools</code>
      </p>
    </main>
  );
}
