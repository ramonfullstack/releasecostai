# Domain Model (DDD)

Notation: **Aggregate** (root), Entity, VO = Value Object. All IDs are typed UUIDs. All monetary amounts use `Money(amount_decimal, currency)`; no floats.

## 1. Identity & Access Management
- **User** (aggregate): UserId, email(VO), name, status, authProviderId, createdAt.
- **RoleAssignment** (entity): role, scope (org/project), grantedBy.
- VOs: Email, Role{OWNER,ADMIN,FINOPS,ENGINEER,VIEWER,AUDITOR}, Permission, Scope.
- Invariants: email unique; least-privilege; cannot remove last owner.
- Events: UserInvited, UserRoleChanged, UserDeactivated.

## 2. Organization Management
- **Organization** (aggregate): OrgId, name, planRef, settings, status.
  - **Project** (entity): ProjectId, name, env.
  - **Membership** (entity): UserId, Role.
- VOs: OrgSlug, TenantId(=OrgId), Environment{dev,staging,prod}.
- Invariants: slug unique; at least one owner; tenant boundary = org.
- Events: OrganizationCreated, ProjectCreated, MemberAdded/Removed.

## 3. Cloud Cost Management
- **CloudAccount** (aggregate): CloudAccountId, OrgId, provider{AWS}, externalAccountId, status.
- **CostRecord** (entity, analytical/write model): CostRecordId, accountId, service, resourceId?, usageType, period(VO), amount(Money), tags(map), sourceManifest.
- **CostSnapshot** (aggregate/read-model anchor): period, totals, breakdown dims.
- VOs: BillingPeriod(start,end), CostDimension, TagKey/Value, Money.
- Invariants: ingestion idempotent by (account, period, manifest, line-hash); currency explicit; tenant-scoped.
- Events: CloudCostIngested, CostSnapshotCreated.

## 4. Financial Intelligence
- **Budget** (aggregate): BudgetId, OrgId, scope, amount(Money), period, thresholds[].
- **Forecast** (entity): ForecastId, scope, horizon, predicted(Money), confidence, modelVersion.
- VOs: Threshold(percent), ConfidenceScore(0-1), SavingsEstimate(Money, confidence, basis).
- Invariants: threshold 0< x <= 200%; forecast records model+inputs.
- Events: BudgetThresholdBreached, ForecastGenerated.

## 5. Infrastructure Intelligence
- **ManagedResource** (aggregate): ResourceId, OrgId, provider, resourceType, externalId, configHash, tags, state.
- **InfraChangeSet** (aggregate): ChangeSetId, source{terraform,cloudtrail}, changes[], riskScore, costImpactEstimate.
  - **ResourceChange** (entity): resourceRef, action{create,update,delete}, before/after diff, risk.
- VOs: ResourceRef, RiskLevel, ConfigFingerprint.
- Invariants: change must reference known tenant; diff captured immutably.
- Events: InfrastructureChanged, SecurityRiskDetected.

## 6. Engineering Intelligence
- **Repository** (aggregate): RepoId, OrgId, provider{GitHub}, externalId, defaultBranch.
- **Deployment** (aggregate): DeploymentId, repoId, commitSha, prId?, env, status, occurredAt.
  - **CommitRef** / **PullRequestRef** (entities).
- VOs: CommitSha, PRNumber, DeploymentStatus.
- Invariants: deployment linked to tenant repo; commit SHA immutable.
- Events: DeploymentCompleted, PullRequestMerged.

## 7. Observability
- **Service** (aggregate): ServiceId, OrgId, name, repoRef?, resourceRefs[].
- **Incident** (aggregate): IncidentId, serviceId, severity, startedAt, endedAt?, signals[].
- **MetricSeriesRef** (entity): metricName, labels, source.
- VOs: Severity, TimeWindow, MetricPoint, SLO.
- Invariants: signals time-bounded; tenant-scoped.
- Events: PerformanceDegraded, IncidentOpened/Resolved.

## 8. AI Investigation
- **Investigation** (aggregate root): InvestigationId, OrgId, trigger(VO), objective, status, plan, hypothesis[], conclusion?, requestedBy, budgets.
  - **Evidence** (entity): EvidenceId, sourceType, sourceRef, summary, dataHash, collectedAt, confidenceContribution.
  - **Hypothesis** (entity): description, supportingEvidence[], contradictingEvidence[], confidence, affectedResources[], verificationSteps[].
  - **InvestigationStep** (entity): stepId, agentType, status, started/ended.
- VOs: InvestigationStatus{REQUESTED,PLANNING,RUNNING,AWAITING_APPROVAL,COMPLETED,FAILED,CANCELLED}, Trigger{anomaly,manual,incident}, ConfidenceScore.
- Invariants: conclusion requires >=1 evidence ref; correlation != causation (must be labeled); status transitions valid; budgets enforced.
- Events: InvestigationRequested, InvestigationCompleted, InvestigationFailed.

## 9. AI Agent Management
- **AgentDefinition** (aggregate): AgentType, version, capabilities, allowedTools[], budgets, modelPolicy.
- **AgentTask** (aggregate): TaskId, InvestigationId, OrgId, agentType, objective, inputContextRef, status, priority, attempts, maxAttempts.
- **AgentRun** (entity): runId, model, tokensIn/out, cost, started/ended, toolCalls[].
- **AgentResult** (entity/record): findings, evidenceRefs[], confidence, limitations, recommendations[], metadata.
- VOs: AgentType{SUPERVISOR,FINOPS,INFRA,GITHUB,OBSERVABILITY,ANOMALY,RCA,OPTIMIZATION,SECURITY,REPORTING}, TaskStatus, Budget{maxTokens,maxToolCalls,maxDuration,maxDepth}.
- Invariants: tool call must be allowlisted; depth/budget cannot exceed policy; idempotent task execution key.
- Events: AgentTaskStarted, AgentTaskCompleted, AgentTaskFailed.

## 10. Recommendations
- **Recommendation** (aggregate): RecommendationId, OrgId, investigationId?, type{COST,PERF,SECURITY,RELIABILITY}, action, expectedImpact(Money/metric), effort, risk, status.
- VOs: ImpactEstimate, Effort{S,M,L}, RiskLevel, RecommendationStatus{PROPOSED,APPROVED,REJECTED,EXECUTED,DISMISSED}.
- Invariants: no auto-execution of destructive actions; requires evidence refs.
- Events: OptimizationRecommended, RecommendationApproved/Rejected.

## 11. Reporting
- **Report** (aggregate): ReportId, OrgId, investigationId?, type{TECHNICAL,EXECUTIVE,TIMELINE,FINANCIAL}, sections[], artifactRef, generatedAt.
- VOs: ReportFormat{md,html,pdf}, ArtifactRef(S3).
- Invariants: report cites evidence/investigation; tenant-scoped artifact.
- Events: ReportGenerated.

## 12. Billing & Subscription
- **Subscription** (aggregate): SubscriptionId, OrgId, plan, status, limits, providerRef.
- **UsageRecord** (entity): meter, quantity, period, idempotencyKey.
- VOs: PlanCode, Entitlement, UsageMeter{investigations,tokens,ingested_gb}.
- Invariants: usage idempotent; entitlements enforced before expensive ops.
- Events: SubscriptionChanged, UsageRecorded.

## 13. Integration Management
- **Integration** (aggregate): IntegrationId, OrgId, type{AWS,GITHUB,OTEL}, config, credentialRef(secret), status, lastSync.
- **SyncJob** (entity): jobId, window, status, cursor.
- VOs: CredentialRef, SyncStatus, Cursor.
- Invariants: credentials never stored plaintext; least-privilege scopes; read-only AWS default.
- Events: IntegrationConnected, IntegrationSyncFailed.

## 14. Audit & Compliance
- **AuditEntry** (aggregate/append-only): AuditId, OrgId, actor, action, target, outcome, correlationId, occurredAt, metadata(redacted).
- **ApprovalRequest** (aggregate): ApprovalId, OrgId, actionType, payloadRef, status, requestedBy, decidedBy?, reason, expiresAt.
- VOs: Actor{user,agent,system}, ApprovalStatus{PENDING,APPROVED,REJECTED,EXPIRED}.
- Invariants: append-only; no secret/PII in metadata; mutating actions require approved request.
- Events: AuditRecorded, ApprovalRequested/Decided/Expired.

## Cross-Context Relationships (by ID only)
- Investigation -> Org, trigger refs (CostAnomaly/Incident/Deployment), Evidence -> source refs.
- Recommendation -> Investigation/Resource.
- Deployment/InfraChange/CostRecord/Incident linked via ResourceRef/Service/Repo/time window in knowledge graph.

## Domain Services (examples)
- `CostAnomalyDetector` (statistical, not LLM) 
- `RootCauseCorrelator` (evidence graph traversal + scoring)
- `BudgetEvaluator`, `SavingsEstimator`, `TenantAccessPolicy`.
