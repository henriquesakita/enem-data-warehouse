-- Pergunta: a taxa de presença e a nota média mudam entre as quatro áreas?
-- Recorte: todos os anos carregados.
--
-- A agregação é feita uma vez por ano e só depois as quatro colunas viram
-- linhas, com LATERAL sobre quatro registros. Fazer o LATERAL antes do
-- GROUP BY quadruplicaria as linhas lidas (18 milhões virariam 72 milhões)
-- sem mudar o resultado.

WITH por_ano AS (
    SELECT
        ano,
        count(*) AS inscritos,
        count(*) FILTER (WHERE presenca_cn = 1) AS pres_cn,
        count(*) FILTER (WHERE presenca_ch = 1) AS pres_ch,
        count(*) FILTER (WHERE presenca_lc = 1) AS pres_lc,
        count(*) FILTER (WHERE presenca_mt = 1) AS pres_mt,
        avg(nota_cn) FILTER (WHERE presenca_cn = 1) AS media_cn,
        avg(nota_ch) FILTER (WHERE presenca_ch = 1) AS media_ch,
        avg(nota_lc) FILTER (WHERE presenca_lc = 1) AS media_lc,
        avg(nota_mt) FILTER (WHERE presenca_mt = 1) AS media_mt
    FROM enem.fato_resultado
    GROUP BY ano
)
SELECT
    p.ano,
    a.area,
    p.inscritos,
    a.presentes,
    round(100.0 * a.presentes / p.inscritos, 2) AS pct_presenca,
    round(a.media, 1) AS media_presentes
FROM por_ano p
CROSS JOIN LATERAL (
    VALUES
        ('Ciências da Natureza', p.pres_cn, p.media_cn),
        ('Ciências Humanas',     p.pres_ch, p.media_ch),
        ('Linguagens',           p.pres_lc, p.media_lc),
        ('Matemática',           p.pres_mt, p.media_mt)
) AS a (area, presentes, media)
ORDER BY p.ano, a.area;
