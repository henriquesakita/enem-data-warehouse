-- Pergunta: a diferenca entre rede publica e privada se mantem dentro de
-- faixas de renda semelhantes?
-- Recorte: 2019 e 2023, quando perfil e notas podem ser ligados. Apenas
-- participantes com rede declarada (TP_ESCOLA publica ou privada).
-- Leitura: associacao descritiva. Renda e rede se sobrepoem; o recorte ajuda
-- a evitar atribuir toda a diferenca a um unico fator.

WITH base AS (
    SELECT
        ano,
        renda_faixa_ordinal,
        renda_faixa_codigo,
        rede_escola AS rede,
        (nota_cn + nota_ch + nota_lc + nota_mt + nota_redacao) / 5.0 AS nota_geral
    FROM enem.vw_participante_resultado
    WHERE ano IN (2019, 2023)
      AND renda_faixa_ordinal IS NOT NULL
      AND rede_escola IN ('Pública', 'Privada')
      AND presenca_cn = 1 AND presenca_ch = 1
      AND presenca_lc = 1 AND presenca_mt = 1
      AND nota_cn IS NOT NULL AND nota_ch IS NOT NULL
      AND nota_lc IS NOT NULL AND nota_mt IS NOT NULL
      AND nota_redacao IS NOT NULL
)
SELECT
    ano,
    renda_faixa_ordinal,
    renda_faixa_codigo,
    count(*) FILTER (WHERE rede = 'Pública') AS participantes_publica,
    count(*) FILTER (WHERE rede = 'Privada') AS participantes_privada,
    round(avg(nota_geral) FILTER (WHERE rede = 'Pública')::numeric, 1) AS media_publica,
    round(avg(nota_geral) FILTER (WHERE rede = 'Privada')::numeric, 1) AS media_privada,
    round((
        avg(nota_geral) FILTER (WHERE rede = 'Privada')
        - avg(nota_geral) FILTER (WHERE rede = 'Pública')
    )::numeric, 1) AS diferenca_privada_publica
FROM base
GROUP BY ano, renda_faixa_ordinal, renda_faixa_codigo
HAVING count(*) FILTER (WHERE rede = 'Pública') >= 30
   AND count(*) FILTER (WHERE rede = 'Privada') >= 30
ORDER BY ano, renda_faixa_ordinal;
