-- Pergunta: qual e a diferenca de desempenho entre rede publica e privada?
-- Recorte: anos carregados, participantes presentes nos quatro dias e com as
-- cinco notas.
--
-- A definicao de rede muda entre layouts e os periodos nao sao comparaveis:
--   2015-2023: TP_ESCOLA, autodeclarado por concluintes do ensino medio.
--   2024-2025: dependencia administrativa da escola em dim_escola, disponivel
--              apenas quando CO_ESCOLA e identificavel (~36% dos participantes).
--
-- A coluna definicao_rede explicita o criterio usado em cada linha. Linhas com
-- rede "Sem rede identificada" ficam fora da comparacao direta entre redes.
-- A coluna pct_do_total mostra a cobertura do recorte em cada ano. A coluna
-- diferenca_vs_publica mede a distancia para a rede publica do mesmo ano (a
-- publica fica em 0); compare esse valor apenas dentro do mesmo periodo
-- metodologico.

WITH completo AS (
    SELECT
        ano,
        rede,
        definicao_rede,
        nota_cn, nota_ch, nota_lc, nota_mt, nota_redacao
    FROM enem.vw_resultado_rede
    WHERE presenca_cn = 1 AND presenca_ch = 1
      AND presenca_lc = 1 AND presenca_mt = 1
      AND nota_cn IS NOT NULL AND nota_ch IS NOT NULL
      AND nota_lc IS NOT NULL AND nota_mt IS NOT NULL
      AND nota_redacao IS NOT NULL
),
total AS (
    SELECT ano, count(*) AS participantes_ano
    FROM completo
    GROUP BY ano
),
por_rede AS (
    SELECT
        ano,
        coalesce(rede, 'Sem rede identificada') AS rede,
        definicao_rede,
        count(*) AS participantes,
        avg((nota_cn + nota_ch + nota_lc + nota_mt + nota_redacao) / 5.0) AS media_geral,
        avg(nota_cn)      AS media_cn,
        avg(nota_ch)      AS media_ch,
        avg(nota_lc)      AS media_lc,
        avg(nota_mt)      AS media_mt,
        avg(nota_redacao) AS media_redacao
    FROM completo
    GROUP BY ano, coalesce(rede, 'Sem rede identificada'), definicao_rede
)
SELECT
    p.ano,
    p.rede,
    p.definicao_rede,
    p.participantes,
    round(100.0 * p.participantes / t.participantes_ano, 1) AS pct_do_total,
    round(p.media_geral, 1)    AS media_geral,
    round(p.media_cn, 1)       AS media_cn,
    round(p.media_ch, 1)       AS media_ch,
    round(p.media_lc, 1)       AS media_lc,
    round(p.media_mt, 1)       AS media_mt,
    round(p.media_redacao, 1)  AS media_redacao,
    CASE
        WHEN p.rede IN ('Pública', 'Privada') THEN
            round(p.media_geral - max(CASE WHEN p.rede = 'Pública' THEN p.media_geral END)
                  OVER (PARTITION BY p.ano), 1)
    END AS diferenca_vs_publica
FROM por_rede p
JOIN total t ON t.ano = p.ano
ORDER BY p.ano, CASE p.rede WHEN 'Privada' THEN 1 WHEN 'Pública' THEN 2 ELSE 3 END;
