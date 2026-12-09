-- Migration: 0003_seed_data_sources
-- Description: Register initial external data providers.

INSERT INTO metadata.data_sources (
    source_code,
    source_name,
    base_url
)
VALUES (
    'CAMMESA',
    'Compañía Administradora del Mercado Mayorista Eléctrico S.A.',
    'https://cammesaweb.cammesa.com/'
)
ON CONFLICT (source_code) DO NOTHING;