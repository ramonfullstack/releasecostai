from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.core.outbox import outbox
from app.core.security import ActorContext, get_actor, require_role
from app.modules.analysis.service import CostSignal, summarize_cost_signals
from app.modules.audit.service import audit_log
from app.modules.investigations.service import investigation_store
from app.modules.knowledge.service import knowledge_service

router = APIRouter(prefix="/v1/investigations", tags=["investigations"])
ActorDep = Annotated[ActorContext, Depends(get_actor)]


class CreateInvestigationRequest(BaseModel):
    objective: str
    trigger: str = "manual"


class EvidenceRequest(BaseModel):
    source_type: str
    summary: str
    confidence: float = 0.5


class CompleteRequest(BaseModel):
    summary: str
    confidence: float = 0.5


class SignalIn(BaseModel):
    service: str
    baseline: float
    current: float


class RunInvestigationRequest(BaseModel):
    signals: list[SignalIn] = []
    deployments: list[dict] = []
    use_knowledge: bool = False
    knowledge_query: str | None = None


@router.post("")
def create_investigation(body: CreateInvestigationRequest, actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "FINOPS", "ENGINEER"})
    inv = investigation_store.create(tenant_id=actor.tenant_id, objective=body.objective, trigger=body.trigger)
    audit_log.record(
        tenant_id=actor.tenant_id,
        actor_id=actor.actor_id,
        action="investigation.create",
        target_type="investigation",
        target_id=inv.id,
    )
    outbox.add(
        tenant_id=actor.tenant_id,
        event_type="InvestigationRequested",
        payload={"investigation_id": inv.id, "trigger": inv.trigger, "objective": inv.objective},
    )
    return inv.__dict__


@router.get("")
def list_investigations(actor: ActorDep) -> dict:
    return {"items": [i.__dict__ for i in investigation_store.list_for_tenant(actor.tenant_id)]}


@router.get("/{investigation_id}")
def get_investigation(investigation_id: str, actor: ActorDep) -> dict:
    # Tenant-scoped lookup: cross-tenant ids are indistinguishable from missing
    # ones (404) so the API does not leak resource existence.
    inv = investigation_store.get(investigation_id, tenant_id=actor.tenant_id)
    if not inv or inv.tenant_id != actor.tenant_id:
        raise HTTPException(status_code=404, detail="investigation not found")
    return inv.__dict__


@router.post("/{investigation_id}/evidence")
def add_evidence(investigation_id: str, body: EvidenceRequest, actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "FINOPS", "ENGINEER"})
    try:
        inv = investigation_store.add_evidence(
            inv_id=investigation_id,
            tenant_id=actor.tenant_id,
            evidence={"source_type": body.source_type, "summary": body.summary, "confidence": body.confidence},
        )
    except KeyError:
        raise HTTPException(status_code=404, detail="investigation not found") from None
    audit_log.record(
        tenant_id=actor.tenant_id,
        actor_id=actor.actor_id,
        action="investigation.evidence.add",
        target_type="investigation",
        target_id=inv.id,
    )
    return inv.__dict__


@router.post("/{investigation_id}/complete")
def complete_investigation(investigation_id: str, body: CompleteRequest, actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "FINOPS", "ENGINEER"})
    conclusion = {
        "summary": body.summary,
        "confidence": body.confidence,
        "causal_claim": "correlated_or_suspected_not_proven",
    }
    try:
        inv = investigation_store.complete(inv_id=investigation_id, tenant_id=actor.tenant_id, conclusion=conclusion)
    except KeyError:
        raise HTTPException(status_code=404, detail="investigation not found") from None
    audit_log.record(
        tenant_id=actor.tenant_id,
        actor_id=actor.actor_id,
        action="investigation.complete",
        target_type="investigation",
        target_id=inv.id,
    )
    return inv.__dict__


@router.post("/{investigation_id}/run")
def run_investigation(investigation_id: str, body: RunInvestigationRequest, actor: ActorDep) -> dict:
    """Deterministic run skeleton (no LLM, no live cloud calls).

    Produces evidence + a conservative conclusion. Correlation is not causation.
    """
    require_role(actor, {"OWNER", "ADMIN", "FINOPS", "ENGINEER"})
    inv = investigation_store.get(investigation_id, tenant_id=actor.tenant_id)
    if not inv or inv.tenant_id != actor.tenant_id:
        raise HTTPException(status_code=404, detail="investigation not found")

    signals = [CostSignal(service=s.service, baseline=s.baseline, current=s.current) for s in body.signals]
    analysis = summarize_cost_signals(signals)
    top = analysis["top_driver"]
    evidence = {
        "source_type": "cost_analysis",
        "summary": f"Top driver: {top['service']} delta={top['delta']}" if top else "No cost signals provided",
        "confidence": 0.6 if top else 0.2,
        "details": analysis,
    }
    inv = investigation_store.add_evidence(inv_id=investigation_id, tenant_id=actor.tenant_id, evidence=evidence)

    if body.use_knowledge:
        hits = knowledge_service.search(
            tenant_id=actor.tenant_id,
            query=body.knowledge_query or inv.objective,
            limit=3,
        )
        if hits:
            inv = investigation_store.add_evidence(
                inv_id=investigation_id,
                tenant_id=actor.tenant_id,
                evidence={
                    "source_type": "knowledge_base",
                    "summary": "Retrieved: " + "; ".join(sorted({h.title for h in hits})),
                    "confidence": 0.4,
                    "details": {
                        "hits": [
                            {"title": h.title, "score": round(h.score, 4), "chunk_index": h.chunk_index}
                            for h in hits
                        ]
                    },
                },
            )

    dep_note = f"; deployments observed={len(body.deployments)}" if body.deployments else "; no deployment evidence"
    conclusion = {
        "summary": ((top["service"] + " cost increase is temporally correlated with the observed window") if top else "Insufficient evidence") + dep_note,
        "confidence": 0.55 if top and body.deployments else (0.35 if top else 0.2),
        "causal_claim": "correlated_or_suspected_not_proven",
        "top_driver": top,
    }
    inv = investigation_store.complete(inv_id=investigation_id, tenant_id=actor.tenant_id, conclusion=conclusion)
    audit_log.record(
        tenant_id=actor.tenant_id,
        actor_id=actor.actor_id,
        action="investigation.run",
        target_type="investigation",
        target_id=inv.id,
    )
    outbox.add(
        tenant_id=actor.tenant_id,
        event_type="InvestigationCompleted",
        payload={"investigation_id": inv.id, "confidence": conclusion["confidence"], "causal_claim": conclusion["causal_claim"]},
    )
    return inv.__dict__
