-- Pergunta: como evoluiram as medias por area entre as edicoes carregadas?
-- Recorte: participantes presentes nos quatro dias e com as cinco notas.
-- Cuidado: a composicao de participantes muda a cada ano, entao a serie
-- descreve quem fez a prova, nao uma coorte fixa.

SELECT
    ano,
    count(*) AS participantes,
    round(avg(nota_cn)::numeric, 1)      AS media_cn,
    round(avg(nota_ch)::numeric, 1)      AS media_ch,
    round(avg(nota_lc)::numeric, 1)      AS media_lc,
    round(avg(nota_mt)::numeric, 1)      AS media_mt,
    round(avg(nota_redacao)::numeric, 1) AS media_redacao,
    round(avg((nota_cn + nota_ch + nota_lc + nota_mt + nota_redacao) / 5.0)::numeric, 1) AS media_geral,
    round(percentile_cont(0.5) WITHIN GROUP (
        ORDER BY (nota_cn + nota_ch + nota_lc + nota_mt + nota_redacao) / 5.0
    )::numeric, 1) AS mediana_geral,
    count(*) FILTER (WHERE nota_redacao = 0) AS redacoes_nota_zero
FROM enem.fato_resultado
WHERE presenca_cn = 1 AND presenca_ch = 1
  AND presenca_lc = 1 AND presenca_mt = 1
  AND nota_cn IS NOT NULL AND nota_ch IS NOT NULL
  AND nota_lc IS NOT NULL AND nota_mt IS NOT NULL
  AND nota_redacao IS NOT NULL
GROUP BY ano
ORDER BY ano;
