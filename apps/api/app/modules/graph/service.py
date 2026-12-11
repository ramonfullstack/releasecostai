from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import uuid4

from app.core.config import settings
from app.core.db import tenant_transaction


@dataclass
class GraphNode:
    id: str
    tenant_id: str
    node_type: str
    ref: str
    label: str


@dataclass
class GraphEdge:
    id: str
    tenant_id: str
    from_node: str
    to_node: str
    edge_type: str


class GraphRepository(Protocol):
    def add_node(self, *, tenant_id: str, node_type: str, ref: str, label: str) -> GraphNode: ...

    def add_edge(
        self, *, tenant_id: str, from_node: str, to_node: str, edge_type: str
    ) -> GraphEdge: ...

    def neighbors(self, *, tenant_id: str, node_id: str, max_depth: int = 2) -> dict: ...


class GraphStore:
    """In-memory adapter for unit tests and local dev."""

    def __init__(self) -> None:
        self.nodes: dict[str, GraphNode] = {}
        self.edges: dict[str, GraphEdge] = {}

    def add_node(self, *, tenant_id: str, node_type: str, ref: str, label: str) -> GraphNode:
        for existing in self.nodes.values():
            if (
                existing.tenant_id == tenant_id
                and existing.node_type == node_type
                and existing.ref == ref
            ):
                existing.label = label
                return existing
        node = GraphNode(
            id=str(uuid4()), tenant_id=tenant_id, node_type=node_type, ref=ref, label=label
        )
        self.nodes[node.id] = node
        return node

    def add_edge(
        self, *, tenant_id: str, from_node: str, to_node: str, edge_type: str
    ) -> GraphEdge:
        for nid in (from_node, to_node):
            n = self.nodes.get(nid)
            if not n or n.tenant_id != tenant_id:
                raise KeyError("node not found")
        for existing in self.edges.values():
            if (
                existing.tenant_id == tenant_id
                and existing.from_node == from_node
                and existing.to_node == to_node
                and existing.edge_type == edge_type
            ):
                return existing
        edge = GraphEdge(
            id=str(uuid4()),
            tenant_id=tenant_id,
            from_node=from_node,
            to_node=to_node,
            edge_type=edge_type,
        )
        self.edges[edge.id] = edge
        return edge

    def neighbors(self, *, tenant_id: str, node_id: str, max_depth: int = 2) -> dict:
        root = self.nodes.get(node_id)
        if not root or root.tenant_id != tenant_id:
            raise KeyError("node not found")
        visited = {node_id}
        frontier = {node_id}
        found_edges: list[GraphEdge] = []
        for _ in range(max_depth):
            next_frontier: set[str] = set()
            for e in self.edges.values():
                if e.tenant_id != tenant_id:
                    continue
                if e.from_node in frontier and e.to_node not in visited:
                    found_edges.append(e)
                    visited.add(e.to_node)
                    next_frontier.add(e.to_node)
                elif e.to_node in frontier and e.from_node not in visited:
                    found_edges.append(e)
                    visited.add(e.from_node)
                    next_frontier.add(e.from_node)
            frontier = next_frontier
            if not frontier:
                break
        return {
            "nodes": [self.nodes[n].__dict__ for n in visited],
            "edges": [e.__dict__ for e in found_edges],
        }


def _node(row: dict) -> dict:
    return {
        "id": row["id"],
        "tenant_id": row["tenant_id"],
        "node_type": row["node_type"],
        "ref": row["ref"],
        "label": row["label"],
    }


def _edge(row: dict) -> dict:
    return {
        "id": row["id"],
        "tenant_id": row["tenant_id"],
        "from_node": row["from_node"],
        "to_node": row["to_node"],
        "edge_type": row["edge_type"],
    }


class PostgresGraphStore:
    """Tenant-isolated graph with recursive traversal bounded by `max_depth`."""

    def add_node(self, *, tenant_id: str, node_type: str, ref: str, label: str) -> GraphNode:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                INSERT INTO app.graph_nodes (tenant_id, node_type, ref, label)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (tenant_id, node_type, ref)
                DO UPDATE SET label = EXCLUDED.label
                RETURNING id::text, tenant_id::text, node_type, ref, label
                """,
                (tenant_id, node_type, ref, label),
            )
            row = cur.fetchone()
        assert row is not None
        return GraphNode(
            id=row["id"],
            tenant_id=row["tenant_id"],
            node_type=row["node_type"],
            ref=row["ref"],
            label=row["label"],
        )

    def add_edge(
        self, *, tenant_id: str, from_node: str, to_node: str, edge_type: str
    ) -> GraphEdge:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                "SELECT count(*) AS n FROM app.graph_nodes WHERE id IN (%s,%s)",
                (from_node, to_node),
            )
            row = cur.fetchone()
            if row is None or row["n"] != 2:
                raise KeyError("node not found")
            cur.execute(
                """
                INSERT INTO app.graph_edges (tenant_id, from_node, to_node, edge_type)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (tenant_id, from_node, to_node, edge_type) DO NOTHING
                RETURNING id::text, tenant_id::text, from_node::text, to_node::text, edge_type
                """,
                (tenant_id, from_node, to_node, edge_type),
            )
            row = cur.fetchone()
            if row is None:
                cur.execute(
                    """
                    SELECT id::text, tenant_id::text, from_node::text, to_node::text, edge_type
                    FROM app.graph_edges
                    WHERE from_node = %s AND to_node = %s AND edge_type = %s
                    """,
                    (from_node, to_node, edge_type),
                )
                row = cur.fetchone()
        assert row is not None
        return GraphEdge(
            id=row["id"],
            tenant_id=row["tenant_id"],
            from_node=row["from_node"],
            to_node=row["to_node"],
            edge_type=row["edge_type"],
        )

    def neighbors(self, *, tenant_id: str, node_id: str, max_depth: int = 2) -> dict:
        depth = max(1, min(max_depth, 5))
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                WITH RECURSIVE walk(id, depth) AS (
                  SELECT id, 0 FROM app.graph_nodes WHERE id = %s
                  UNION
                  SELECT CASE WHEN e.from_node = w.id THEN e.to_node ELSE e.from_node END,
                         w.depth + 1
                  FROM walk w
                  JOIN app.graph_edges e ON e.from_node = w.id OR e.to_node = w.id
                  WHERE w.depth < %s
                )
                SELECT n.id::text, n.tenant_id::text, n.node_type, n.ref, n.label
                FROM app.graph_nodes n
                WHERE n.id IN (SELECT id FROM walk)
                """,
                (node_id, depth),
            )
            node_rows = cur.fetchall()
            if not node_rows:
                raise KeyError("node not found")
            ids = [r["id"] for r in node_rows]
            cur.execute(
                """
                SELECT DISTINCT id::text, tenant_id::text, from_node::text, to_node::text, edge_type
                FROM app.graph_edges
                WHERE from_node = ANY(%s::uuid[]) AND to_node = ANY(%s::uuid[])
                """,
                (ids, ids),
            )
            edge_rows = cur.fetchall()
        return {"nodes": [_node(r) for r in node_rows], "edges": [_edge(r) for r in edge_rows]}


def build_graph_store() -> GraphRepository:
    if settings.repository_mode == "postgres":
        return PostgresGraphStore()
    return GraphStore()


graph_store: GraphRepository = build_graph_store()
