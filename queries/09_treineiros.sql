-- Pergunta: treineiros e concluintes têm desempenhos diferentes?
-- Recorte: 2019 e 2023, anos com ligação entre perfil e notas.
-- Treineiro é quem faz a prova para treinar, sem concluir o ensino médio no ano.

SELECT
    ano,
    CASE WHEN treineiro THEN 'Treineiro' ELSE 'Concluinte ou egresso' END AS perfil,
    count(*) AS participantes,
    round(avg((nota_cn + nota_ch + nota_lc + nota_mt + nota_redacao) / 5.0), 1) AS media_geral,
    round(avg(nota_redacao), 1) AS media_redacao,
    round(100.0 * count(*) FILTER (WHERE nota_redacao = 1000) / count(*), 3) AS pct_nota_1000
FROM enem.vw_participante_resultado
WHERE ano IN (2019, 2023)
  AND presenca_cn = 1 AND presenca_ch = 1
  AND presenca_lc = 1 AND presenca_mt = 1
  AND nota_cn IS NOT NULL AND nota_ch IS NOT NULL
  AND nota_lc IS NOT NULL AND nota_mt IS NOT NULL
  AND nota_redacao IS NOT NULL
GROUP BY ano, treineiro
ORDER BY ano, perfil;
