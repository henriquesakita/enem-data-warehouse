-- Pergunta: quais UFs tiveram as maiores médias no ENEM 2023?
-- Recorte: participantes presentes nos quatro dias e com as cinco notas.
-- A diferença é calculada contra a média nacional ponderada por participante.

WITH base AS (
    SELECT
        l.uf,
        l.regiao,
        count(*) AS participantes,
        avg((r.nota_cn + r.nota_ch + r.nota_lc + r.nota_mt + r.nota_redacao) / 5.0) AS media_geral,
        avg(r.nota_cn)      AS media_cn,
        avg(r.nota_ch)      AS media_ch,
        avg(r.nota_lc)      AS media_lc,
        avg(r.nota_mt)      AS media_mt,
        avg(r.nota_redacao) AS media_redacao
    FROM enem.fato_resultado r
    JOIN enem.dim_localidade l ON l.sk_localidade = r.sk_localidade
    WHERE r.ano = 2023
      AND r.presenca_cn = 1 AND r.presenca_ch = 1
      AND r.presenca_lc = 1 AND r.presenca_mt = 1
      AND r.nota_cn IS NOT NULL AND r.nota_ch IS NOT NULL
      AND r.nota_lc IS NOT NULL AND r.nota_mt IS NOT NULL
      AND r.nota_redacao IS NOT NULL
    GROUP BY l.uf, l.regiao
),
nacional AS (
    SELECT sum(media_geral * participantes) / sum(participantes) AS media
    FROM base
)
SELECT
    b.uf,
    b.regiao,
    b.participantes,
    round(b.media_geral, 1)   AS media_geral,
    round(b.media_cn, 1)      AS media_cn,
    round(b.media_ch, 1)      AS media_ch,
    round(b.media_lc, 1)      AS media_lc,
    round(b.media_mt, 1)      AS media_mt,
    round(b.media_redacao, 1) AS media_redacao,
    round(b.media_geral - n.media, 1) AS diferenca_media_nacional,
    rank() OVER (ORDER BY b.media_geral DESC) AS posicao
FROM base b
CROSS JOIN nacional n
ORDER BY posicao;
