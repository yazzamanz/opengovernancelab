-- Plain-table load schema for the law-graph benchmark.
-- Target: PostgreSQL 17 (recursive CTEs are used at query time, not here).
-- Also valid on PostgreSQL 16. SQLite uses the same logical tables in run_pg.py.

DROP TABLE IF EXISTS edges;
DROP TABLE IF EXISTS nodes;

CREATE TABLE nodes (
  id TEXT PRIMARY KEY,
  type TEXT NOT NULL,
  law_id TEXT,
  number TEXT,
  title TEXT,
  eli TEXT,
  valid_from DATE,
  valid_to DATE
);

CREATE TABLE edges (
  id TEXT PRIMARY KEY,
  type TEXT NOT NULL,
  from_id TEXT NOT NULL REFERENCES nodes (id),
  to_id TEXT NOT NULL REFERENCES nodes (id)
);

CREATE INDEX nodes_type_idx ON nodes (type);
CREATE INDEX nodes_law_number_idx ON nodes (law_id, number);
CREATE INDEX edges_type_from_idx ON edges (type, from_id);
CREATE INDEX edges_type_to_idx ON edges (type, to_id);
CREATE INDEX edges_from_idx ON edges (from_id);
CREATE INDEX edges_to_idx ON edges (to_id);
