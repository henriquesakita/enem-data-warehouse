-- Pergunta: qual é o efeito do status da redação na nota e quantas redações
-- tiram nota máxima?
-- Recorte: todos os anos carregados.
-- O status 1 indica redação sem problemas; os demais são motivos de anulação
-- ou de perda de pontos.

SELECT
    ano,
    status_redacao,
    CASE status_redacao
        WHEN 1 THEN 'Sem problemas'
        WHEN 2 THEN 'Anulada'
        WHEN 3 THEN 'Cópia do texto motivador'
        WHEN 4 THEN 'Em branco'
        WHEN 5 THEN 'Outro'
        WHEN 6 THEN 'Fuga ao tema'
        WHEN 7 THEN 'Não atendimento ao tipo textual'
        WHEN 8 THEN 'Texto insuficiente'
        WHEN 9 THEN 'Parte desconectada'
    END AS status,
    count(*) AS redacoes,
    round(100.0 * count(*) / sum(count(*)) OVER (PARTITION BY ano), 2) AS pct,
    round(avg(nota_redacao), 1) AS media_redacao,
    count(*) FILTER (WHERE nota_redacao = 1000) AS nota_1000
FROM enem.fato_resultado
WHERE status_redacao IS NOT NULL
GROUP BY ano, status_redacao
ORDER BY ano, status_redacao;
