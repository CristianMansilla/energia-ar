
-- Migration: 0006_register_georef_source
-- Description: Register the official Argentine geographic data provider.

INSERT INTO metadata.data_sources (
    source_code,
    source_name,
    base_url
)
VALUES (
    'GEOREF',
    'Servicio de Normalización de Datos Geográficos de Argentina',
    'https://apis.datos.gob.ar/georef/api/'
)
ON CONFLICT (source_code) DO NOTHING;
