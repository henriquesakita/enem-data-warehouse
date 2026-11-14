-- Dados de referencia: calendario e unidades da federacao.
-- Executado por scripts/setup.py depois de 00_schema.sql.

BEGIN;
SET search_path TO enem, public;

INSERT INTO dim_tempo (ano, decada, eh_ano_pandemia)
SELECT
    ano,
    (ano / 10) * 10,
    ano IN (2020, 2021)
FROM generate_series(2015, 2025) AS ano
ON CONFLICT (ano) DO NOTHING;

INSERT INTO ref_uf (uf, regiao) VALUES
    ('AC', 'Norte'),
    ('AL', 'Nordeste'),
    ('AP', 'Norte'),
    ('AM', 'Norte'),
    ('BA', 'Nordeste'),
    ('CE', 'Nordeste'),
    ('DF', 'Centro-Oeste'),
    ('ES', 'Sudeste'),
    ('GO', 'Centro-Oeste'),
    ('MA', 'Nordeste'),
    ('MT', 'Centro-Oeste'),
    ('MS', 'Centro-Oeste'),
    ('MG', 'Sudeste'),
    ('PA', 'Norte'),
    ('PB', 'Nordeste'),
    ('PR', 'Sul'),
    ('PE', 'Nordeste'),
    ('PI', 'Nordeste'),
    ('RJ', 'Sudeste'),
    ('RN', 'Nordeste'),
    ('RS', 'Sul'),
    ('RO', 'Norte'),
    ('RR', 'Norte'),
    ('SC', 'Sul'),
    ('SP', 'Sudeste'),
    ('SE', 'Nordeste'),
    ('TO', 'Norte')
ON CONFLICT (uf) DO NOTHING;

COMMIT;
