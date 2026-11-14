-- Indices das dimensoes e das duas fatos.
-- Cada particao de fato_resultado herda os indices definidos na tabela pai.
-- A chave primaria (ano, chave_natural) ja cobre a poda por ano e a busca
-- pontual; os indices abaixo cobrem os joins e agrupamentos analiticos.

BEGIN;
SET search_path TO enem, public;

-- ---------------------------------------------------------------------------
-- Dimensoes
-- ---------------------------------------------------------------------------

CREATE INDEX IF NOT EXISTS dim_localidade_uf_idx
    ON dim_localidade (uf);

CREATE INDEX IF NOT EXISTS dim_localidade_regiao_idx
    ON dim_localidade (regiao);

CREATE INDEX IF NOT EXISTS dim_escola_ano_uf_idx
    ON dim_escola (ano_referencia, uf);

CREATE INDEX IF NOT EXISTS dim_candidato_cor_raca_idx
    ON dim_candidato (cor_raca);

CREATE INDEX IF NOT EXISTS dim_candidato_rede_idx
    ON dim_candidato (rede_escola);

CREATE INDEX IF NOT EXISTS dim_socioeconomico_renda_idx
    ON dim_socioeconomico (renda_faixa_ordinal);

-- ---------------------------------------------------------------------------
-- Fato participante
-- ---------------------------------------------------------------------------

CREATE INDEX IF NOT EXISTS fato_participante_candidato_idx
    ON fato_participante (ano, sk_candidato);

CREATE INDEX IF NOT EXISTS fato_participante_socio_idx
    ON fato_participante (ano, sk_socioeconomico)
    WHERE sk_socioeconomico IS NOT NULL;

CREATE INDEX IF NOT EXISTS fato_participante_localidade_idx
    ON fato_participante (ano, sk_localidade);

-- ---------------------------------------------------------------------------
-- Fato resultado
-- ---------------------------------------------------------------------------

CREATE INDEX IF NOT EXISTS fato_resultado_localidade_idx
    ON fato_resultado (ano, sk_localidade);

CREATE INDEX IF NOT EXISTS fato_resultado_escola_idx
    ON fato_resultado (ano, sk_escola)
    WHERE sk_escola IS NOT NULL;

-- Em 2024 e 2025 as colunas ficam nulas; o indice parcial evita peso morto.
CREATE INDEX IF NOT EXISTS fato_resultado_candidato_idx
    ON fato_resultado (ano, sk_candidato)
    WHERE sk_candidato IS NOT NULL;

CREATE INDEX IF NOT EXISTS fato_resultado_socio_idx
    ON fato_resultado (ano, sk_socioeconomico)
    WHERE sk_socioeconomico IS NOT NULL;

-- Recortes de redacao valida (nota > 0), usados nas analises de redacao.
CREATE INDEX IF NOT EXISTS fato_resultado_redacao_idx
    ON fato_resultado (ano, nota_redacao)
    WHERE nota_redacao > 0;

COMMIT;
