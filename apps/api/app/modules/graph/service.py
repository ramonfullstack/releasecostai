from __future__ import annotations

from dataclasses import dataclass, field
from uuid import uuid4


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


@dataclass
class GraphStore:
    nodes: dict[str, GraphNode] = field(default_factory=dict)
    edges: dict[str, GraphEdge] = field(default_factory=dict)

    def add_node(self, *, tenant_id: str, node_type: str, ref: str, label: str) -> GraphNode:
        node = GraphNode(id=str(uuid4()), tenant_id=tenant_id, node_type=node_type, ref=ref, label=label)
        self.nodes[node.id] = node
        return node

    def add_edge(self, *, tenant_id: str, from_node: str, to_node: str, edge_type: str) -> GraphEdge:
        for nid in (from_node, to_node):
            n = self.nodes.get(nid)
            if not n or n.tenant_id != tenant_id:
                raise KeyError("node not found")
        edge = GraphEdge(id=str(uuid4()), tenant_id=tenant_id, from_node=from_node, to_node=to_node, edge_type=edge_type)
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


graph_store = GraphStore()
