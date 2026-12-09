-- Migration: 0004_create_provinces
-- Description: Create the canonical province reference table.

CREATE TABLE IF NOT EXISTS core.provinces (
    province_id SMALLINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    province_code VARCHAR(10) NOT NULL UNIQUE,
    province_name VARCHAR(100) NOT NULL UNIQUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT ck_province_code_not_blank
        CHECK (BTRIM(province_code) <> ''),

    CONSTRAINT ck_province_name_not_blank
        CHECK (BTRIM(province_name) <> '')
);

COMMENT ON TABLE core.provinces IS
    'Canonical reference catalog of Argentine provinces and jurisdictions.';

COMMENT ON COLUMN core.provinces.province_id IS
    'Internal surrogate identifier.';

COMMENT ON COLUMN core.provinces.province_code IS
    'Unique canonical jurisdiction code.';

COMMENT ON COLUMN core.provinces.province_name IS
    'Canonical jurisdiction name.';