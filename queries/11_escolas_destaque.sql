-- Pergunta: quais escolas tiveram os melhores resultados em 2024 e 2025?
-- Recorte: escolas com pelo menos 30 participantes completos.
-- O código da escola é mascarado pelo Inep quando há menos de 10 participantes,
-- por isso o piso de 30 e a apresentação por código e município.

WITH base AS (
    SELECT
        r.ano,
        e.codigo_escola,
        e.municipio,
        e.uf,
        e.dependencia,
        count(*) AS participantes,
        avg((r.nota_cn + r.nota_ch + r.nota_lc + r.nota_mt + r.nota_redacao) / 5.0) AS media_geral
    FROM enem.fato_resultado r
    JOIN enem.dim_escola e ON e.sk_escola = r.sk_escola
    WHERE r.ano IN (2024, 2025)
      AND r.presenca_cn = 1 AND r.presenca_ch = 1
      AND r.presenca_lc = 1 AND r.presenca_mt = 1
      AND r.nota_cn IS NOT NULL AND r.nota_ch IS NOT NULL
      AND r.nota_lc IS NOT NULL AND r.nota_mt IS NOT NULL
      AND r.nota_redacao IS NOT NULL
    GROUP BY r.ano, e.codigo_escola, e.municipio, e.uf, e.dependencia
    HAVING count(*) >= 30
)
SELECT
    ano,
    rank() OVER (PARTITION BY ano ORDER BY media_geral DESC) AS posicao,
    codigo_escola,
    municipio,
    uf,
    dependencia,
    participantes,
    round(media_geral, 1) AS media_geral
FROM base
ORDER BY ano, posicao
LIMIT 40;
