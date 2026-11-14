-- Pergunta: como evoluíram as médias por área entre as edições carregadas?
-- Recorte: participantes presentes nos quatro dias e com as cinco notas.
-- Cuidado: a composição de participantes muda a cada ano, então a série
-- descreve quem fez a prova, não uma coorte fixa.

SELECT
    ano,
    count(*) AS participantes,
    round(avg(nota_cn), 1)      AS media_cn,
    round(avg(nota_ch), 1)      AS media_ch,
    round(avg(nota_lc), 1)      AS media_lc,
    round(avg(nota_mt), 1)      AS media_mt,
    round(avg(nota_redacao), 1) AS media_redacao,
    round(avg((nota_cn + nota_ch + nota_lc + nota_mt + nota_redacao) / 5.0), 1) AS media_geral
FROM enem.fato_resultado
WHERE presenca_cn = 1 AND presenca_ch = 1
  AND presenca_lc = 1 AND presenca_mt = 1
  AND nota_cn IS NOT NULL AND nota_ch IS NOT NULL
  AND nota_lc IS NOT NULL AND nota_mt IS NOT NULL
  AND nota_redacao IS NOT NULL
GROUP BY ano
ORDER BY ano;
