export interface MCPToolSpec<TInput, TOutput> {
  name: string;
  description: string;
  input_schema: Record<string, unknown>;
  output_schema: Record<string, unknown>;
  read_only: boolean;
}

export type CloudCostToolName =
  | "get_cloud_costs"
  | "compare_cost_periods"
  | "analyze_cost_anomalies"
  | "forecast_cloud_spending";

export type InvestigationToolName =
  | "create_investigation"
  | "retrieve_investigation"
  | "collect_evidence"
  | "generate_investigation_report";

export interface EvidenceRef {
  source_type: string;
  source_id: string;
  hash?: string;
}

export interface AgentFinding {
  summary: string;
  details?: Record<string, unknown>;
}

export interface AgentResultContract {
  task_id: string;
  agent_type: string;
  findings: AgentFinding[];
  evidence_references: EvidenceRef[];
  confidence: number; // 0..1
  limitations: string[];
  recommendations: Array<Record<string, unknown>>;
  execution_metadata?: Record<string, unknown>;
}
