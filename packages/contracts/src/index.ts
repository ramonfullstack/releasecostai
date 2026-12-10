export * from "./mcp";

export type TenantId = string & { readonly __brand: "TenantId" };
export type CorrelationId = string & { readonly __brand: "CorrelationId" };

export interface DomainEvent<TType extends string, TPayload> {
  event_id: string;
  event_type: TType;
  event_version: number;
  occurred_at: string;
  tenant_id: string;
  correlation_id: string;
  causation_id?: string;
  payload: TPayload;
}

export type CloudCostIngested = DomainEvent<
  "CloudCostIngested",
  { source_account_id: string; billing_period: string; record_count: number }
>;

export type CostAnomalyDetected = DomainEvent<
  "CostAnomalyDetected",
  { account_id: string; billing_period: string; service: string; z_score: number }
>;

export type InvestigationRequested = DomainEvent<
  "InvestigationRequested",
  { investigation_id: string; trigger: string; objective: string }
>;

export type InvestigationCompleted = DomainEvent<
  "InvestigationCompleted",
  { investigation_id: string; confidence: number; causal_claim: string }
>;

export type AgentTaskStatus = "PENDING" | "RUNNING" | "SUCCEEDED" | "FAILED" | "CANCELLED" | "TIMED_OUT";

export interface AgentTaskContract {
  task_id: string;
  investigation_id: string;
  tenant_id: string;
  agent_type:
    | "SUPERVISOR"
    | "FINOPS"
    | "INFRASTRUCTURE"
    | "GITHUB"
    | "OBSERVABILITY"
    | "ANOMALY"
    | "RCA"
    | "OPTIMIZATION"
    | "SECURITY"
    | "REPORTING";
  objective: string;
  input_context: Record<string, unknown>;
  status: AgentTaskStatus;
  priority: "low" | "normal" | "high";
  created_at: string;
  completed_at: string | null;
}
