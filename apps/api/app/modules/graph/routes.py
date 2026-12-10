from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.core.security import ActorContext, get_actor, require_role
from app.modules.graph.service import graph_store

router = APIRouter(prefix="/v1/graph", tags=["graph"])
ActorDep = Annotated[ActorContext, Depends(get_actor)]


class NodeIn(BaseModel):
    node_type: str
    ref: str
    label: str


class EdgeIn(BaseModel):
    from_node: str
    to_node: str
    edge_type: str


@router.post("/nodes")
def create_node(body: NodeIn, actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "ENGINEER", "FINOPS"})
    node = graph_store.add_node(tenant_id=actor.tenant_id, node_type=body.node_type, ref=body.ref, label=body.label)
    return node.__dict__


@router.post("/edges")
def create_edge(body: EdgeIn, actor: ActorDep) -> dict:
    require_role(actor, {"OWNER", "ADMIN", "ENGINEER", "FINOPS"})
    try:
        edge = graph_store.add_edge(
            tenant_id=actor.tenant_id, from_node=body.from_node, to_node=body.to_node, edge_type=body.edge_type
        )
    except KeyError:
        raise HTTPException(status_code=404, detail="node not found") from None
    return edge.__dict__


@router.get("/neighbors/{node_id}")
def neighbors(node_id: str, actor: ActorDep, max_depth: int = 2) -> dict:
    try:
        return graph_store.neighbors(tenant_id=actor.tenant_id, node_id=node_id, max_depth=max_depth)
    except KeyError:
        raise HTTPException(status_code=404, detail="node not found") from None
