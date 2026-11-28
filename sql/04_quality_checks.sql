-- Checagens de qualidade executadas depois da carga.
-- Cada linha traz o valor medido, o esperado e o status. A ordem coloca
-- primeiro o que falhou, para facilitar a leitura no terminal ou no README.
--
-- Uso:
--   python scripts/quality.py
-- ou cole este arquivo no cliente SQL de preferência.

WITH params AS (
    SELECT 1000000::bigint AS limiar_cobertura
),
checks AS (

    -- Estrutura ------------------------------------------------------------
    SELECT 'dim_tempo cobre 2015-2025' AS verificacao,
           (SELECT count(*) FROM enem.dim_tempo WHERE ano BETWEEN 2015 AND 2025)::text AS valor,
           '11' AS esperado,
           (SELECT count(*) FROM enem.dim_tempo WHERE ano BETWEEN 2015 AND 2025) = 11 AS ok

    UNION ALL
    SELECT 'ref_uf tem as 27 UFs',
           (SELECT count(*) FROM enem.ref_uf)::text,
           '27',
           (SELECT count(*) FROM enem.ref_uf) = 27

    UNION ALL
    SELECT 'anos com fato_participante',
           (SELECT count(DISTINCT ano) FROM enem.fato_participante)::text,
           '>= 4',
           (SELECT count(DISTINCT ano) FROM enem.fato_participante) >= 4

    -- Unicidade ------------------------------------------------------------
    UNION ALL
    SELECT 'chaves duplicadas em dim_candidato',
           (SELECT count(*) FROM (
                SELECT chave FROM enem.dim_candidato GROUP BY chave HAVING count(*) > 1
            ) d)::text,
           '0',
           (SELECT count(*) FROM (
                SELECT chave FROM enem.dim_candidato GROUP BY chave HAVING count(*) > 1
            ) d) = 0

    UNION ALL
    SELECT 'chaves duplicadas em dim_socioeconomico',
           (SELECT count(*) FROM (
                SELECT chave FROM enem.dim_socioeconomico GROUP BY chave HAVING count(*) > 1
            ) d)::text,
           '0',
           (SELECT count(*) FROM (
                SELECT chave FROM enem.dim_socioeconomico GROUP BY chave HAVING count(*) > 1
            ) d) = 0

    UNION ALL
    SELECT 'municipios duplicados em dim_localidade',
           (SELECT count(*) FROM (
                SELECT codigo_municipio, uf FROM enem.dim_localidade
                GROUP BY codigo_municipio, uf HAVING count(*) > 1
            ) d)::text,
           '0',
           (SELECT count(*) FROM (
                SELECT codigo_municipio, uf FROM enem.dim_localidade
                GROUP BY codigo_municipio, uf HAVING count(*) > 1
            ) d) = 0

    UNION ALL
    SELECT 'escolas duplicadas por ano',
           (SELECT count(*) FROM (
                SELECT ano_referencia, codigo_escola FROM enem.dim_escola
                WHERE codigo_escola IS NOT NULL
                GROUP BY ano_referencia, codigo_escola HAVING count(*) > 1
            ) d)::text,
           '0',
           (SELECT count(*) FROM (
                SELECT ano_referencia, codigo_escola FROM enem.dim_escola
                WHERE codigo_escola IS NOT NULL
                GROUP BY ano_referencia, codigo_escola HAVING count(*) > 1
            ) d) = 0

    UNION ALL
    SELECT 'registros duplicados em fato_resultado',
           (SELECT count(*) FROM (
                SELECT ano, nu_registro FROM enem.fato_resultado
                GROUP BY ano, nu_registro HAVING count(*) > 1
            ) d)::text,
           '0',
           (SELECT count(*) FROM (
                SELECT ano, nu_registro FROM enem.fato_resultado
                GROUP BY ano, nu_registro HAVING count(*) > 1
            ) d) = 0

    -- Dominios -------------------------------------------------------------
    UNION ALL
    SELECT 'notas fora de 0-1000',
           (SELECT count(*) FROM enem.fato_resultado
            WHERE nota_cn < 0 OR nota_cn > 1000
               OR nota_ch < 0 OR nota_ch > 1000
               OR nota_lc < 0 OR nota_lc > 1000
               OR nota_mt < 0 OR nota_mt > 1000
               OR nota_redacao < 0 OR nota_redacao > 1000)::text,
           '0',
           (SELECT count(*) FROM enem.fato_resultado
            WHERE nota_cn < 0 OR nota_cn > 1000
               OR nota_ch < 0 OR nota_ch > 1000
               OR nota_lc < 0 OR nota_lc > 1000
               OR nota_mt < 0 OR nota_mt > 1000
               OR nota_redacao < 0 OR nota_redacao > 1000) = 0

    UNION ALL
    SELECT 'presencas fora de 0-2',
           (SELECT count(*) FROM enem.fato_resultado
            WHERE presenca_cn NOT BETWEEN 0 AND 2
               OR presenca_ch NOT BETWEEN 0 AND 2
               OR presenca_lc NOT BETWEEN 0 AND 2
               OR presenca_mt NOT BETWEEN 0 AND 2)::text,
           '0',
           (SELECT count(*) FROM enem.fato_resultado
            WHERE presenca_cn NOT BETWEEN 0 AND 2
               OR presenca_ch NOT BETWEEN 0 AND 2
               OR presenca_lc NOT BETWEEN 0 AND 2
               OR presenca_mt NOT BETWEEN 0 AND 2) = 0

    UNION ALL
    SELECT 'ausente com nota lancada',
           (SELECT count(*) FROM enem.fato_resultado
            WHERE (presenca_cn = 0 AND nota_cn IS NOT NULL)
               OR (presenca_ch = 0 AND nota_ch IS NOT NULL)
               OR (presenca_lc = 0 AND nota_lc IS NOT NULL)
               OR (presenca_mt = 0 AND nota_mt IS NOT NULL))::text,
           '0',
           (SELECT count(*) FROM enem.fato_resultado
            WHERE (presenca_cn = 0 AND nota_cn IS NOT NULL)
               OR (presenca_ch = 0 AND nota_ch IS NOT NULL)
               OR (presenca_lc = 0 AND nota_lc IS NOT NULL)
               OR (presenca_mt = 0 AND nota_mt IS NOT NULL)) = 0

    UNION ALL
    SELECT 'presente sem nota (CN/CH/LC/MT)',
           (SELECT count(*) FROM enem.fato_resultado
            WHERE (presenca_cn = 1 AND nota_cn IS NULL)
               OR (presenca_ch = 1 AND nota_ch IS NULL)
               OR (presenca_lc = 1 AND nota_lc IS NULL)
               OR (presenca_mt = 1 AND nota_mt IS NULL))::text,
           '0',
           (SELECT count(*) FROM enem.fato_resultado
            WHERE (presenca_cn = 1 AND nota_cn IS NULL)
               OR (presenca_ch = 1 AND nota_ch IS NULL)
               OR (presenca_lc = 1 AND nota_lc IS NULL)
               OR (presenca_mt = 1 AND nota_mt IS NULL)) = 0

    UNION ALL
    SELECT 'renda ordinal fora de 1-17',
           (SELECT count(*) FROM enem.dim_socioeconomico
            WHERE renda_faixa_ordinal IS NOT NULL
              AND renda_faixa_ordinal NOT BETWEEN 1 AND 17)::text,
           '0',
           (SELECT count(*) FROM enem.dim_socioeconomico
            WHERE renda_faixa_ordinal IS NOT NULL
              AND renda_faixa_ordinal NOT BETWEEN 1 AND 17) = 0

    -- Integridade referencial ---------------------------------------------
    UNION ALL
    SELECT 'fato_resultado sem localidade',
           (SELECT count(*) FROM enem.fato_resultado r
            LEFT JOIN enem.dim_localidade l ON l.sk_localidade = r.sk_localidade
            WHERE r.sk_localidade IS NOT NULL AND l.sk_localidade IS NULL)::text,
           '0',
           (SELECT count(*) FROM enem.fato_resultado r
            LEFT JOIN enem.dim_localidade l ON l.sk_localidade = r.sk_localidade
            WHERE r.sk_localidade IS NOT NULL AND l.sk_localidade IS NULL) = 0

    UNION ALL
    SELECT 'fato_resultado sem escola referenciada',
           (SELECT count(*) FROM enem.fato_resultado r
            LEFT JOIN enem.dim_escola e ON e.sk_escola = r.sk_escola
            WHERE r.sk_escola IS NOT NULL AND e.sk_escola IS NULL)::text,
           '0',
           (SELECT count(*) FROM enem.fato_resultado r
            LEFT JOIN enem.dim_escola e ON e.sk_escola = r.sk_escola
            WHERE r.sk_escola IS NOT NULL AND e.sk_escola IS NULL) = 0

    UNION ALL
    SELECT 'fato_participante sem localidade',
           (SELECT count(*) FROM enem.fato_participante p
            LEFT JOIN enem.dim_localidade l ON l.sk_localidade = p.sk_localidade
            WHERE p.sk_localidade IS NOT NULL AND l.sk_localidade IS NULL)::text,
           '0',
           (SELECT count(*) FROM enem.fato_participante p
            LEFT JOIN enem.dim_localidade l ON l.sk_localidade = p.sk_localidade
            WHERE p.sk_localidade IS NOT NULL AND l.sk_localidade IS NULL) = 0

    UNION ALL
    SELECT 'localidades com UF fora de ref_uf',
           (SELECT count(*) FROM enem.dim_localidade l
            LEFT JOIN enem.ref_uf r ON r.uf = l.uf
            WHERE r.uf IS NULL)::text,
           '0',
           (SELECT count(*) FROM enem.dim_localidade l
            LEFT JOIN enem.ref_uf r ON r.uf = l.uf
            WHERE r.uf IS NULL) = 0

    UNION ALL
    SELECT 'anos com contagens diferentes entre as fatos',
           (SELECT count(*) FROM (
                SELECT coalesce(r.ano, p.ano) AS ano
                FROM (SELECT ano, count(*) AS n FROM enem.fato_resultado GROUP BY ano) r
                FULL JOIN (SELECT ano, count(*) AS n FROM enem.fato_participante GROUP BY ano) p
                       ON p.ano = r.ano
                WHERE coalesce(r.n, 0) <> coalesce(p.n, 0)
            ) d)::text,
           '0',
           (SELECT count(*) FROM (
                SELECT coalesce(r.ano, p.ano) AS ano
                FROM (SELECT ano, count(*) AS n FROM enem.fato_resultado GROUP BY ano) r
                FULL JOIN (SELECT ano, count(*) AS n FROM enem.fato_participante GROUP BY ano) p
                       ON p.ano = r.ano
                WHERE coalesce(r.n, 0) <> coalesce(p.n, 0)
            ) d) = 0

    -- Cobertura por ano ----------------------------------------------------
    UNION ALL
    SELECT 'fato_participante ' || ano,
           count(*)::text,
           '> ' || (SELECT limiar_cobertura::text FROM params),
           count(*) > (SELECT limiar_cobertura FROM params)
    FROM enem.fato_participante
    GROUP BY ano

    UNION ALL
    SELECT 'fato_resultado ' || ano,
           count(*)::text,
           '> ' || (SELECT limiar_cobertura::text FROM params),
           count(*) > (SELECT limiar_cobertura FROM params)
    FROM enem.fato_resultado
    GROUP BY ano

    -- Efeito da LGPD em 2024-2025 -----------------------------------------
    UNION ALL
    SELECT 'fato_resultado ' || ano || ' com sk_candidato',
           count(sk_candidato)::text,
           CASE WHEN ano >= 2024 THEN '0 (sem chave de ligacao)'
                ELSE '> ' || (SELECT limiar_cobertura::text FROM params) END,
           CASE WHEN ano >= 2024 THEN count(sk_candidato) = 0
                ELSE count(sk_candidato) > (SELECT limiar_cobertura FROM params) END
    FROM enem.fato_resultado
    GROUP BY ano
)
SELECT
    verificacao,
    valor,
    esperado,
    CASE WHEN ok THEN 'ok' ELSE 'FALHA' END AS status
FROM checks
ORDER BY ok, verificacao;
