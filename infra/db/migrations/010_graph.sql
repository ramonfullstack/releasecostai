-- 010: GraphRAG entity/relationship storage with tenant isolation.
CREATE TABLE IF NOT EXISTS app.graph_nodes (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES app.organizations(id),
  node_type TEXT NOT NULL,
  ref TEXT NOT NULL,
  label TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, node_type, ref)
);

CREATE TABLE IF NOT EXISTS app.graph_edges (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES app.organizations(id),
  from_node UUID NOT NULL REFERENCES app.graph_nodes(id) ON DELETE CASCADE,
  to_node UUID NOT NULL REFERENCES app.graph_nodes(id) ON DELETE CASCADE,
  edge_type TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, from_node, to_node, edge_type)
);

CREATE INDEX IF NOT EXISTS graph_edges_from_idx ON app.graph_edges (tenant_id, from_node);
CREATE INDEX IF NOT EXISTS graph_edges_to_idx ON app.graph_edges (tenant_id, to_node);

ALTER TABLE app.graph_nodes ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.graph_nodes FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_graph_nodes ON app.graph_nodes;
CREATE POLICY tenant_isolation_graph_nodes ON app.graph_nodes
  USING (tenant_id = current_setting('app.tenant_id', true)::uuid)
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true)::uuid);

ALTER TABLE app.graph_edges ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.graph_edges FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_graph_edges ON app.graph_edges;
CREATE POLICY tenant_isolation_graph_edges ON app.graph_edges
  USING (tenant_id = current_setting('app.tenant_id', true)::uuid)
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true)::uuid);
