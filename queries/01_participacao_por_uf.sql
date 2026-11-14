-- Pergunta: a taxa de comparecimento varia quanto entre as UFs?
-- Recorte: todos os anos carregados.
-- Comparecimento = presente em pelo menos um dos quatro dias de prova.

WITH base AS (
    SELECT
        r.ano,
        l.uf,
        l.regiao,
        count(*) AS inscritos,
        count(*) FILTER (
            WHERE r.presenca_cn = 1 OR r.presenca_ch = 1
               OR r.presenca_lc = 1 OR r.presenca_mt = 1
        ) AS presentes,
        count(*) FILTER (
            WHERE r.presenca_cn = 1 AND r.presenca_ch = 1
              AND r.presenca_lc = 1 AND r.presenca_mt = 1
        ) AS quatro_dias
    FROM enem.fato_resultado r
    JOIN enem.dim_localidade l ON l.sk_localidade = r.sk_localidade
    GROUP BY r.ano, l.uf, l.regiao
)
SELECT
    ano,
    uf,
    regiao,
    inscritos,
    presentes,
    quatro_dias,
    round(100.0 * presentes / inscritos, 2)   AS pct_comparecimento,
    round(100.0 * quatro_dias / inscritos, 2) AS pct_quatro_dias,
    rank() OVER (
        PARTITION BY ano
        ORDER BY 1.0 * presentes / inscritos DESC
    ) AS posicao
FROM base
ORDER BY ano, posicao;
