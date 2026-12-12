
CREATE TABLE IF NOT EXISTS projects (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    root_path TEXT UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS analysis_runs (
    id SERIAL PRIMARY KEY,
    project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,
    generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    summary JSONB,
    raw_results JSONB
);

CREATE TABLE IF NOT EXISTS files (
    id SERIAL PRIMARY KEY,
    run_id INTEGER REFERENCES analysis_runs(id) ON DELETE CASCADE,
    path TEXT NOT NULL,
    file_type VARCHAR(50),
    size_bytes BIGINT,
    UNIQUE(run_id, path)
);

CREATE TABLE IF NOT EXISTS database_tables (
    id SERIAL PRIMARY KEY,
    run_id INTEGER REFERENCES analysis_runs(id) ON DELETE CASCADE,
    table_name VARCHAR(255) NOT NULL,
    UNIQUE(run_id, table_name)
);

CREATE TABLE IF NOT EXISTS database_columns (
    id SERIAL PRIMARY KEY,
    table_id INTEGER REFERENCES database_tables(id) ON DELETE CASCADE,
    column_name VARCHAR(255) NOT NULL,
    data_type VARCHAR(100),
    UNIQUE(table_id, column_name)
);

CREATE TABLE IF NOT EXISTS migrations (
    id SERIAL PRIMARY KEY,
    run_id INTEGER REFERENCES analysis_runs(id) ON DELETE CASCADE,
    version INTEGER,
    migration_name TEXT,
    file_path TEXT,
    file_size BIGINT
);

CREATE TABLE IF NOT EXISTS source_symbols (
    id SERIAL PRIMARY KEY,
    run_id INTEGER REFERENCES analysis_runs(id) ON DELETE CASCADE,
    file_id INTEGER REFERENCES files(id) ON DELETE SET NULL,
    symbol_name VARCHAR(255),
    symbol_type VARCHAR(50),
    graph_node_id TEXT
);

CREATE TABLE IF NOT EXISTS sql_queries (
    id SERIAL PRIMARY KEY,
    run_id INTEGER REFERENCES analysis_runs(id) ON DELETE CASCADE,
    file_id INTEGER REFERENCES files(id) ON DELETE SET NULL,
    query_type VARCHAR(50),
    table_name VARCHAR(255),
    columns_used JSONB,
    raw_data JSONB
);

-- CREATE TABLE IF NOT EXISTS api_endpoints (
--     id SERIAL PRIMARY KEY,
--     run_id INTEGER REFERENCES analysis_runs(id) ON DELETE CASCADE,
--     file_id INTEGER REFERENCES files(id) ON DELETE SET NULL,
--     http_method VARCHAR(20),
--     route_path TEXT,
--     graph_node_id TEXT
-- );
CREATE TABLE IF NOT EXISTS api_endpoints (
    id SERIAL PRIMARY KEY,
    run_id INTEGER REFERENCES analysis_runs(id) ON DELETE CASCADE,
    file_id INTEGER REFERENCES files(id) ON DELETE SET NULL,
    http_method VARCHAR(20),
    route_path TEXT,
    graph_node_id TEXT,
    severity VARCHAR(20) DEFAULT 'INFO',
    details JSONB
);

CREATE TABLE IF NOT EXISTS dependencies (
    id SERIAL PRIMARY KEY,
    run_id INTEGER REFERENCES analysis_runs(id) ON DELETE CASCADE,
    file_id INTEGER REFERENCES files(id) ON DELETE SET NULL,
    database_table_id INTEGER REFERENCES database_tables(id) ON DELETE SET NULL,
    status VARCHAR(100),
    used_columns JSONB,
    unknown_columns JSONB,
    raw_data JSONB
);


CREATE TABLE IF NOT EXISTS api_endpoints (
    id SERIAL PRIMARY KEY,
    run_id INTEGER REFERENCES analysis_runs(id) ON DELETE CASCADE,
    file_id INTEGER REFERENCES files(id) ON DELETE SET NULL,
    http_method VARCHAR(20),
    route_path TEXT,
    graph_node_id TEXT,
    severity VARCHAR(20) DEFAULT 'INFO',
    details JSONB
);

-- Safely upgrade databases created using the older schema.
ALTER TABLE api_endpoints
ADD COLUMN IF NOT EXISTS severity VARCHAR(20) DEFAULT 'INFO';

ALTER TABLE api_endpoints
ADD COLUMN IF NOT EXISTS details JSONB;


CREATE INDEX IF NOT EXISTS idx_analysis_runs_project
ON analysis_runs(project_id);

CREATE INDEX IF NOT EXISTS idx_files_run
ON files(run_id);

CREATE INDEX IF NOT EXISTS idx_migrations_run
ON migrations(run_id);

CREATE INDEX IF NOT EXISTS idx_dependencies_run
ON dependencies(run_id);

CREATE TABLE IF NOT EXISTS impact_relationships (
    id SERIAL PRIMARY KEY,
    run_id INTEGER REFERENCES analysis_runs(id) ON DELETE CASCADE,
    source_node_id TEXT NOT NULL,
    target_node_id TEXT NOT NULL,
    relationship_type VARCHAR(100),
    raw_data JSONB
);

CREATE INDEX IF NOT EXISTS idx_impact_relationships_run
ON impact_relationships(run_id);
