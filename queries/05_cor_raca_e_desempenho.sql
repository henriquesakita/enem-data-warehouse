-- Pergunta: como o desempenho médio varia por cor/raça declarada?
-- Recorte: 2019 e 2023, quando o perfil do participante pode ser ligado às notas.
-- O gap é medido contra a média ponderada do próprio ano.

WITH base AS (
    SELECT
        ano,
        cor_raca,
        count(*) AS participantes,
        avg((nota_cn + nota_ch + nota_lc + nota_mt + nota_redacao) / 5.0) AS media_geral
    FROM enem.vw_participante_resultado
    WHERE ano IN (2019, 2023)
      AND cor_raca IS NOT NULL
      AND presenca_cn = 1 AND presenca_ch = 1
      AND presenca_lc = 1 AND presenca_mt = 1
      AND nota_cn IS NOT NULL AND nota_ch IS NOT NULL
      AND nota_lc IS NOT NULL AND nota_mt IS NOT NULL
      AND nota_redacao IS NOT NULL
    GROUP BY ano, cor_raca
),
media_ano AS (
    SELECT ano, sum(media_geral * participantes) / sum(participantes) AS media
    FROM base
    GROUP BY ano
)
SELECT
    b.ano,
    b.cor_raca,
    b.participantes,
    round(b.media_geral, 1) AS media_geral,
    round(b.media_geral - m.media, 1) AS gap_vs_media_ano,
    rank() OVER (PARTITION BY b.ano ORDER BY b.media_geral DESC) AS posicao
FROM base b
JOIN media_ano m USING (ano)
ORDER BY b.ano, posicao;
