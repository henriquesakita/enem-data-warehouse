-- Camada semantica: views que escondem os joins mais usados.
-- Executado por scripts/setup.py depois dos indices.
--
-- As views nao expoem NU_INSCRICAO/NU_SEQUENCIAL. Os identificadores ficam
-- nas tabelas fato, onde sao necessarios para a carga e para a ligacao de
-- 2015-2023, mas nao devem sair em exportacoes. Use as views para agregar
-- por ano, localidade, escola ou rede.

BEGIN;
SET search_path TO enem, public;

-- As views mudam de colunas ao longo do projeto; recriar evita o erro
-- "cannot drop columns from view" do CREATE OR REPLACE.
DROP VIEW IF EXISTS vw_participante_resultado;
DROP VIEW IF EXISTS vw_resultado_escola;
DROP VIEW IF EXISTS vw_resultado_rede;

-- Perfil + resultado no mesmo grao, apenas para os anos em que o Inep publica
-- a chave de ligacao (2015-2023). Em 2024 e 2025 esta view devolve zero linhas.
CREATE OR REPLACE VIEW vw_participante_resultado AS
SELECT
    r.ano,
    c.sexo,
    c.faixa_etaria,
    c.cor_raca,
    c.estado_civil,
    c.nacionalidade,
    c.tipo_ensino,
    c.rede_escola,
    c.trajetoria_ensino_medio,
    c.situacao_conclusao,
    c.anos_desde_conclusao,
    c.treineiro,
    s.escolaridade_pai,
    s.escolaridade_mae,
    s.escolaridade_pai_ordinal,
    s.escolaridade_mae_ordinal,
    s.renda_faixa_codigo,
    s.renda_faixa_ordinal,
    s.qtd_moradores,
    s.tem_internet,
    s.tem_computador,
    l.uf,
    l.regiao,
    l.municipio,
    e.dependencia            AS escola_dependencia,
    e.localizacao            AS escola_localizacao,
    r.presenca_cn,
    r.presenca_ch,
    r.presenca_lc,
    r.presenca_mt,
    r.status_redacao,
    r.nota_cn,
    r.nota_ch,
    r.nota_lc,
    r.nota_mt,
    r.nota_redacao
FROM fato_resultado r
JOIN dim_candidato c       ON c.sk_candidato = r.sk_candidato
LEFT JOIN dim_socioeconomico s ON s.sk_socioeconomico = r.sk_socioeconomico
LEFT JOIN dim_localidade l ON l.sk_localidade = r.sk_localidade
LEFT JOIN dim_escola e     ON e.sk_escola = r.sk_escola;

COMMENT ON VIEW vw_participante_resultado IS
    'Perfil socioeconomico e notas no mesmo grao, sem identificadores. '
    'Cobre somente 2015-2023, anos em que PARTICIPANTES e RESULTADOS '
    'compartilham NU_INSCRICAO.';

-- Resultado com localidade e escola, valido para todos os anos.
CREATE OR REPLACE VIEW vw_resultado_escola AS
SELECT
    r.ano,
    l.uf,
    l.regiao,
    l.municipio,
    e.codigo_escola,
    e.dependencia            AS escola_dependencia,
    e.localizacao            AS escola_localizacao,
    e.situacao_funcionamento AS escola_situacao,
    r.presenca_cn,
    r.presenca_ch,
    r.presenca_lc,
    r.presenca_mt,
    r.nota_cn,
    r.nota_ch,
    r.nota_lc,
    r.nota_mt,
    r.nota_redacao
FROM fato_resultado r
LEFT JOIN dim_localidade l ON l.sk_localidade = r.sk_localidade
LEFT JOIN dim_escola e     ON e.sk_escola = r.sk_escola;

COMMENT ON VIEW vw_resultado_escola IS
    'Resultado por local de prova e escola de conclusao, sem identificadores, '
    'para todos os anos carregados.';

-- Rede (publica/privada). A definicao muda entre layouts:
--   2015-2023 -> TP_ESCOLA, autodeclarada por concluintes do ensino medio
--   2024-2025 -> dependencia administrativa da escola em dim_escola, apenas
--                quando a escola e identificavel (CO_ESCOLA preenchido)
-- Os anos 2024-2025 nao sao comparaveis diretamente com 2015-2023: a fonte,
-- a populacao coberta e o vies de selecao sao diferentes.
CREATE OR REPLACE VIEW vw_resultado_rede AS
SELECT
    r.ano,
    l.uf,
    l.regiao,
    l.municipio,
    CASE
        WHEN c.rede_escola IN ('Pública', 'Privada') THEN c.rede_escola
        WHEN e.dependencia = 'Privada' THEN 'Privada'
        WHEN e.dependencia IN ('Federal', 'Estadual', 'Municipal') THEN 'Pública'
    END                      AS rede,
    CASE
        WHEN c.rede_escola IN ('Pública', 'Privada') THEN 'autodeclarada, TP_ESCOLA'
        WHEN e.dependencia IN ('Privada', 'Federal', 'Estadual', 'Municipal')
            THEN 'dependencia da escola identificavel'
    END                      AS definicao_rede,
    r.presenca_cn,
    r.presenca_ch,
    r.presenca_lc,
    r.presenca_mt,
    r.status_redacao,
    r.nota_cn,
    r.nota_ch,
    r.nota_lc,
    r.nota_mt,
    r.nota_redacao
FROM fato_resultado r
LEFT JOIN dim_candidato c  ON c.sk_candidato = r.sk_candidato
LEFT JOIN dim_escola e     ON e.sk_escola = r.sk_escola
LEFT JOIN dim_localidade l ON l.sk_localidade = r.sk_localidade;

COMMENT ON VIEW vw_resultado_rede IS
    'Notas por rede publica/privada, sem identificadores. Inclui definicao_rede: '
    'ate 2023 usa TP_ESCOLA (autodeclarada); em 2024-2025 usa dependencia '
    'administrativa da escola identificavel. As duas definicoes nao sao comparaveis.';

COMMIT;
