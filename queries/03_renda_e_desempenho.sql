-- Pergunta: quanto a renda familiar se associa ao desempenho?
-- Recorte: 2019 e 2023, anos em que o questionario socioeconomico pode ser
-- ligado as notas. A faixa ordinal (1 a 17) permite comparar a posicao
-- relativa mesmo com os valores em reais mudando a cada ano.
-- Leitura: associacao descritiva, nao causal. Renda, escola, territorio e
-- raca se sobrepoem; veja tambem a consulta 12.

WITH base AS (
    SELECT
        ano,
        renda_faixa_ordinal,
        renda_faixa_codigo,
        (nota_cn + nota_ch + nota_lc + nota_mt + nota_redacao) / 5.0 AS nota_geral,
        nota_redacao
    FROM enem.vw_participante_resultado
    WHERE ano IN (2019, 2023)
      AND renda_faixa_ordinal IS NOT NULL
      AND presenca_cn = 1 AND presenca_ch = 1
      AND presenca_lc = 1 AND presenca_mt = 1
      AND nota_cn IS NOT NULL AND nota_ch IS NOT NULL
      AND nota_lc IS NOT NULL AND nota_mt IS NOT NULL
      AND nota_redacao IS NOT NULL
),
agregado AS (
    SELECT
        ano,
        renda_faixa_ordinal,
        renda_faixa_codigo,
        count(*) AS participantes,
        avg(nota_geral) AS media_geral,
        percentile_cont(0.5) WITHIN GROUP (ORDER BY nota_geral) AS mediana_geral,
        percentile_cont(0.25) WITHIN GROUP (ORDER BY nota_geral) AS p25_geral,
        percentile_cont(0.75) WITHIN GROUP (ORDER BY nota_geral) AS p75_geral,
        avg(nota_redacao) AS media_redacao
    FROM base
    GROUP BY ano, renda_faixa_ordinal, renda_faixa_codigo
)
SELECT
    ano,
    renda_faixa_ordinal,
    renda_faixa_codigo,
    participantes,
    round(media_geral::numeric, 1) AS media_geral,
    round(mediana_geral::numeric, 1) AS mediana_geral,
    round(p25_geral::numeric, 1) AS p25_geral,
    round(p75_geral::numeric, 1) AS p75_geral,
    round(media_redacao::numeric, 1) AS media_redacao,
    round(
        (media_geral - first_value(media_geral) OVER (
            PARTITION BY ano ORDER BY renda_faixa_ordinal
        ))::numeric, 1
    ) AS gap_vs_menor_renda
FROM agregado
ORDER BY ano, renda_faixa_ordinal;
