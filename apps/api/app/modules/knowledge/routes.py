from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.core.security import ActorContext, get_actor, require_role
from app.modules.audit.service import audit_log
from app.modules.knowledge.service import knowledge_service

router = APIRouter(prefix="/v1/knowledge", tags=["knowledge"])
ActorDep = Annotated[ActorContext, Depends(get_actor)]


class IngestDocumentRequest(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    content: str = Field(min_length=1)
    source: str = Field(default="manual", max_length=100)


@router.post("/documents")
def ingest_document(body: IngestDocumentRequest, actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "FINOPS", "ENGINEER"})
    try:
        doc = knowledge_service.ingest(
            tenant_id=actor.tenant_id,
            title=body.title,
            source=body.source,
            content=body.content,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    audit_log.record(
        tenant_id=actor.tenant_id,
        actor_id=actor.actor_id,
        action="knowledge.document.ingest",
        target_type="knowledge_document",
        target_id=doc.id,
    )
    return doc.__dict__


@router.get("/documents")
def list_documents(actor: ActorDep) -> dict:
    return {"items": [d.__dict__ for d in knowledge_service.list_documents(actor.tenant_id)]}


@router.get("/search")
def search(
    actor: ActorDep,
    q: str = Query(min_length=1, max_length=500),
    limit: int = Query(default=5, ge=1, le=20),
) -> dict:
    hits = knowledge_service.search(tenant_id=actor.tenant_id, query=q, limit=limit)
    return {"items": [h.__dict__ for h in hits], "query": q}
