-- Migration: 0002_create_ingestion_metadata
-- Description: Create ingestion metadata and audit tables.

CREATE TABLE IF NOT EXISTS metadata.data_sources (
    source_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_code VARCHAR(50) NOT NULL UNIQUE,
    source_name VARCHAR(150) NOT NULL,
    base_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS metadata.source_files (
    file_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_id BIGINT NOT NULL
        REFERENCES metadata.data_sources(source_id),
    file_name TEXT NOT NULL,
    file_path TEXT NOT NULL,
    sha256 VARCHAR(64) NOT NULL,
    size_bytes BIGINT NOT NULL CHECK (size_bytes >= 0),
    registered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_source_file_version
        UNIQUE (source_id, file_name, sha256),

    CONSTRAINT ck_source_file_sha256
        CHECK (sha256 ~ '^[a-f0-9]{64}$')
);

CREATE TABLE IF NOT EXISTS metadata.ingestion_runs (
    run_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    file_id BIGINT NOT NULL
        REFERENCES metadata.source_files(file_id),
    pipeline_name VARCHAR(100) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'RUNNING',
    started_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at TIMESTAMPTZ,
    rows_read BIGINT NOT NULL DEFAULT 0 CHECK (rows_read >= 0),
    rows_loaded BIGINT NOT NULL DEFAULT 0 CHECK (rows_loaded >= 0),
    rows_rejected BIGINT NOT NULL DEFAULT 0 CHECK (rows_rejected >= 0),
    error_message TEXT,

    CONSTRAINT ck_ingestion_run_status
        CHECK (status IN ('RUNNING', 'SUCCESS', 'FAILED', 'SKIPPED')),

    CONSTRAINT ck_ingestion_run_finished_at
        CHECK (
            finished_at IS NULL
            OR finished_at >= started_at
        ),

    CONSTRAINT ck_ingestion_run_lifecycle
        CHECK (
            (status = 'RUNNING' AND finished_at IS NULL)
            OR
            (status <> 'RUNNING' AND finished_at IS NOT NULL)
        )
);

CREATE INDEX IF NOT EXISTS idx_ingestion_runs_file_id
    ON metadata.ingestion_runs(file_id);

COMMENT ON TABLE metadata.data_sources IS
    'Catalog of external data providers.';

COMMENT ON TABLE metadata.source_files IS
    'Versioned registry of source files identified by SHA-256.';

COMMENT ON TABLE metadata.ingestion_runs IS
    'Execution history and audit metrics for ingestion pipelines.';