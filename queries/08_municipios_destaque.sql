-- Pergunta: quais municípios têm os melhores resultados no ENEM 2023?
-- Recorte: municípios com pelo menos 1.000 participantes completos.
-- O piso evita que municípios pequenos apareçam por variação amostral.

WITH base AS (
    SELECT
        l.municipio,
        l.uf,
        l.regiao,
        count(*) AS participantes,
        avg((r.nota_cn + r.nota_ch + r.nota_lc + r.nota_mt + r.nota_redacao) / 5.0) AS media_geral
    FROM enem.fato_resultado r
    JOIN enem.dim_localidade l ON l.sk_localidade = r.sk_localidade
    WHERE r.ano = 2023
      AND r.presenca_cn = 1 AND r.presenca_ch = 1
      AND r.presenca_lc = 1 AND r.presenca_mt = 1
      AND r.nota_cn IS NOT NULL AND r.nota_ch IS NOT NULL
      AND r.nota_lc IS NOT NULL AND r.nota_mt IS NOT NULL
      AND r.nota_redacao IS NOT NULL
    GROUP BY l.municipio, l.uf, l.regiao
    HAVING count(*) >= 1000
)
SELECT
    rank() OVER (ORDER BY media_geral DESC) AS posicao,
    municipio,
    uf,
    regiao,
    participantes,
    round(media_geral, 1) AS media_geral,
    round(media_geral - avg(media_geral) OVER (), 1) AS diferenca_media_municipios
FROM base
ORDER BY media_geral DESC
LIMIT 20;
