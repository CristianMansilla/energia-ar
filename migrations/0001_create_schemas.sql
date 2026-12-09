-- Migration: 0001_create_schemas
-- Description: Create the logical schemas for EnergiaAR.

CREATE SCHEMA IF NOT EXISTS metadata;

CREATE SCHEMA IF NOT EXISTS staging;

CREATE SCHEMA IF NOT EXISTS core;

CREATE SCHEMA IF NOT EXISTS analytics;

COMMENT ON SCHEMA metadata IS
    'Ingestion metadata, execution history and data lineage.';

COMMENT ON SCHEMA staging IS
    'Intermediate data used during ingestion and transformation.';

COMMENT ON SCHEMA core IS
    'Validated and normalized relational data.';

COMMENT ON SCHEMA analytics IS
    'Dimensional models and analytical data products.';