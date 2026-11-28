-- Pergunta: como o desempenho medio varia por cor/raca declarada?
-- Recorte: 2019 e 2023, quando o perfil do participante pode ser ligado as notas.
-- O gap e medido contra a media ponderada do proprio ano.
-- Leitura: associacao descritiva, nao causal. As diferencas refletem
-- desigualdades historicas e nao devem ser lidas isoladamente.

WITH base AS (
    SELECT
        ano,
        cor_raca,
        (nota_cn + nota_ch + nota_lc + nota_mt + nota_redacao) / 5.0 AS nota_geral
    FROM enem.vw_participante_resultado
    WHERE ano IN (2019, 2023)
      AND cor_raca IS NOT NULL
      AND presenca_cn = 1 AND presenca_ch = 1
      AND presenca_lc = 1 AND presenca_mt = 1
      AND nota_cn IS NOT NULL AND nota_ch IS NOT NULL
      AND nota_lc IS NOT NULL AND nota_mt IS NOT NULL
      AND nota_redacao IS NOT NULL
),
agregado AS (
    SELECT
        ano,
        cor_raca,
        count(*) AS participantes,
        avg(nota_geral) AS media_geral,
        percentile_cont(0.5) WITHIN GROUP (ORDER BY nota_geral) AS mediana_geral
    FROM base
    GROUP BY ano, cor_raca
),
media_ano AS (
    SELECT ano, sum(media_geral * participantes) / sum(participantes) AS media
    FROM agregado
    GROUP BY ano
)
SELECT
    a.ano,
    a.cor_raca,
    a.participantes,
    round(a.media_geral::numeric, 1) AS media_geral,
    round(a.mediana_geral::numeric, 1) AS mediana_geral,
    round((a.media_geral - m.media)::numeric, 1) AS gap_vs_media_ano,
    rank() OVER (PARTITION BY a.ano ORDER BY a.media_geral DESC) AS posicao
FROM agregado a
JOIN media_ano m USING (ano)
ORDER BY a.ano, posicao;
