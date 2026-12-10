export default function InvestigationsPage() {
  const steps = [
    "Request investigation (manual or anomaly trigger)",
    "Supervisor plans and delegates to specialized agents",
    "Agents collect evidence via MCP tools (read-only by default)",
    "Supervisor validates evidence and records a correlated-not-proven conclusion",
    "Human approval required before any mutating action",
  ];

  return (
    <main>
      <span className="badge">INVESTIGATIONS</span>
      <h1>Investigation workflow</h1>
      <p>
        Investigations are evidence-based. The system records confidence and limitations and never
        presents correlation as proven causation.
      </p>
      <div className="grid">
        {steps.map((s, i) => (
          <div className="card" key={s}>
            <h3>Step {i + 1}</h3>
            <p>{s}</p>
          </div>
        ))}
      </div>
      <p style={{ marginTop: 32 }}>
        API: <code>/v1/investigations</code> · Run: <code>/v1/investigations/:id/run</code>
      </p>
    </main>
  );
}
