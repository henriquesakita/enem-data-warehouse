-- Pergunta: quanto a renda familiar se associa ao desempenho?
-- Recorte: 2019 e 2023, anos em que o questionário socioeconômico pode ser
-- ligado às notas. A faixa ordinal (1 a 17) permite comparar a posição
-- relativa mesmo com os valores em reais mudando a cada ano.

WITH base AS (
    SELECT
        ano,
        renda_faixa_ordinal,
        renda_faixa_codigo,
        count(*) AS participantes,
        avg((nota_cn + nota_ch + nota_lc + nota_mt + nota_redacao) / 5.0) AS media_geral,
        avg(nota_redacao) AS media_redacao
    FROM enem.vw_participante_resultado
    WHERE ano IN (2019, 2023)
      AND renda_faixa_ordinal IS NOT NULL
      AND presenca_cn = 1 AND presenca_ch = 1
      AND presenca_lc = 1 AND presenca_mt = 1
      AND nota_cn IS NOT NULL AND nota_ch IS NOT NULL
      AND nota_lc IS NOT NULL AND nota_mt IS NOT NULL
      AND nota_redacao IS NOT NULL
    GROUP BY ano, renda_faixa_ordinal, renda_faixa_codigo
)
SELECT
    ano,
    renda_faixa_ordinal,
    renda_faixa_codigo,
    participantes,
    round(media_geral, 1) AS media_geral,
    round(media_redacao, 1) AS media_redacao,
    round(
        media_geral - first_value(media_geral) OVER (
            PARTITION BY ano ORDER BY renda_faixa_ordinal
        ), 1
    ) AS gap_vs_menor_renda
FROM base
ORDER BY ano, renda_faixa_ordinal;
