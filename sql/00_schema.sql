-- enem-data-warehouse
-- Modelo dimensional para os microdados do ENEM (2015-2025).
--
-- Duas fatos compartilham as dimensoes (esquema galaxia):
--   fato_participante -> um registro por inscricao (perfil e questionario)
--   fato_resultado    -> um registro por resultado (presencas e notas)
--
-- De 2015 a 2023 o Inep publica um unico CSV por ano, com NU_INSCRICAO ligando
-- perfil e resultado. Em 2024 e 2025 os arquivos PARTICIPANTES e RESULTADOS
-- foram separados e, por decisao de protecao de dados (LGPD), nao possuem
-- chave de ligacao. Nesses anos as duas fatos nao podem ser relacionadas;
-- fato_resultado fica com sk_candidato e sk_socioeconomico nulos.
--
-- Executado por scripts/setup.py.

BEGIN;

CREATE SCHEMA IF NOT EXISTS enem;
CREATE SCHEMA IF NOT EXISTS stg;

SET search_path TO enem, public;

-- ---------------------------------------------------------------------------
-- Dimensoes
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS dim_tempo (
    ano             smallint PRIMARY KEY,
    decada          smallint NOT NULL,
    eh_ano_pandemia boolean  NOT NULL DEFAULT false,
    CONSTRAINT dim_tempo_ano_valido CHECK (ano BETWEEN 1998 AND 2100)
);

COMMENT ON TABLE dim_tempo IS 'Um registro por ano de aplicacao do ENEM.';

CREATE TABLE IF NOT EXISTS ref_uf (
    uf     char(2) PRIMARY KEY,
    regiao text    NOT NULL,
    CONSTRAINT ref_uf_sigla_valida CHECK (uf ~ '^[A-Z]{2}$')
);

COMMENT ON TABLE ref_uf IS 'Sigla da unidade da federacao e sua regiao geografica.';

CREATE TABLE IF NOT EXISTS dim_localidade (
    sk_localidade    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    codigo_municipio integer NOT NULL,
    municipio        text    NOT NULL,
    uf               char(2) NOT NULL,
    regiao           text    NOT NULL,
    CONSTRAINT dim_localidade_uf_valida CHECK (uf ~ '^[A-Z]{2}$'),
    CONSTRAINT dim_localidade_unica UNIQUE (codigo_municipio, uf)
);

COMMENT ON TABLE dim_localidade IS
    'Municipio de aplicacao da prova. O codigo e o do IBGE, presente em todas as edicoes.';

CREATE TABLE IF NOT EXISTS dim_escola (
    sk_escola              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ano_referencia         smallint NOT NULL REFERENCES dim_tempo (ano),
    codigo_escola          bigint,
    nome_escola            text,
    codigo_municipio       integer,
    municipio              text,
    uf                     char(2),
    dependencia            text,
    localizacao            text,
    situacao_funcionamento text,
    CONSTRAINT dim_escola_uf_valida CHECK (uf IS NULL OR uf ~ '^[A-Z]{2}$')
);

COMMENT ON TABLE dim_escola IS
    'Escola de conclusao do ensino medio. O codigo e escopado por ano porque, '
    'a partir de 2024, o Inep mascara o codigo real de escolas com menos de 10 participantes.';

CREATE UNIQUE INDEX IF NOT EXISTS dim_escola_ano_codigo_uidx
    ON dim_escola (ano_referencia, codigo_escola)
    WHERE codigo_escola IS NOT NULL;

CREATE TABLE IF NOT EXISTS dim_candidato (
    sk_candidato              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    chave                     text NOT NULL,
    sexo                      text,
    faixa_etaria              text,
    cor_raca                  text,
    estado_civil              text,
    nacionalidade             text,
    tipo_ensino               text,
    rede_escola               text,
    trajetoria_ensino_medio   text,
    situacao_conclusao        text,
    -- Codigo relativo TP_ANO_CONCLUIU (1 = ano anterior etc.); 0 vira NULL.
    -- O codigo maximo pode ser categoria aberta ("antes de AAAA") e varia por edicao.
    anos_desde_conclusao      smallint,
    treineiro                 boolean NOT NULL DEFAULT false,
    CONSTRAINT dim_candidato_chave_unica UNIQUE (chave)
);

COMMENT ON TABLE dim_candidato IS
    'Atributos demograficos e escolares do participante. '
    'rede_escola vem de TP_ESCOLA (2015-2023); trajetoria_ensino_medio vem '
    'de Q023 (2024-2025). Os conceitos sao diferentes e nao devem ser tratados '
    'como a mesma variavel. chave agrega os codigos originais e e usada para '
    'carga idempotente.';

CREATE TABLE IF NOT EXISTS dim_socioeconomico (
    sk_socioeconomico       bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    chave                   text NOT NULL,
    escolaridade_pai        text,
    escolaridade_mae        text,
    escolaridade_pai_ordinal smallint,
    escolaridade_mae_ordinal smallint,
    renda_faixa_codigo      char(1),
    renda_faixa_ordinal     smallint,
    qtd_moradores           smallint,
    tem_internet            boolean,
    tem_computador          boolean,
    CONSTRAINT dim_socioeconomico_chave_unica UNIQUE (chave),
    CONSTRAINT dim_socioeconomico_renda_valida
        CHECK (renda_faixa_ordinal IS NULL OR renda_faixa_ordinal BETWEEN 1 AND 17),
    CONSTRAINT dim_socioeconomico_escolaridade_valida
        CHECK (escolaridade_pai_ordinal IS NULL OR escolaridade_pai_ordinal BETWEEN 1 AND 7),
    CONSTRAINT dim_socioeconomico_escolaridade_mae_valida
        CHECK (escolaridade_mae_ordinal IS NULL OR escolaridade_mae_ordinal BETWEEN 1 AND 7),
    CONSTRAINT dim_socioeconomico_moradores_valido
        CHECK (qtd_moradores IS NULL OR qtd_moradores BETWEEN 1 AND 20)
);

COMMENT ON TABLE dim_socioeconomico IS
    'Respostas selecionadas do questionario socioeconomico. '
    'As faixas de renda mudam de valor a cada ano; renda_faixa_ordinal '
    'permite comparar a posicao relativa entre anos.';

-- ---------------------------------------------------------------------------
-- Fatos
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS fato_participante (
    ano               smallint NOT NULL REFERENCES dim_tempo (ano),
    nu_inscricao      bigint   NOT NULL,
    sk_candidato      bigint   NOT NULL REFERENCES dim_candidato (sk_candidato),
    sk_socioeconomico bigint   REFERENCES dim_socioeconomico (sk_socioeconomico),
    sk_localidade     bigint   REFERENCES dim_localidade (sk_localidade),
    PRIMARY KEY (ano, nu_inscricao)
);

COMMENT ON TABLE fato_participante IS
    'Uma linha por inscricao. Em 2024 e 2025 vem de PARTICIPANTES; '
    'nos demais anos, do arquivo unico.';

COMMENT ON COLUMN fato_participante.nu_inscricao IS
    'Identificador pseudonimo do Inep. Use para carga e join; nao exporte.';

CREATE TABLE IF NOT EXISTS fato_resultado (
    ano                smallint NOT NULL REFERENCES dim_tempo (ano),
    nu_registro        bigint   NOT NULL,
    sk_localidade      bigint   REFERENCES dim_localidade (sk_localidade),
    sk_escola          bigint   REFERENCES dim_escola (sk_escola),
    sk_candidato       bigint   REFERENCES dim_candidato (sk_candidato),
    sk_socioeconomico  bigint   REFERENCES dim_socioeconomico (sk_socioeconomico),

    -- 0 = faltou, 1 = presente, 2 = eliminado
    presenca_cn        smallint,
    presenca_ch        smallint,
    presenca_lc        smallint,
    presenca_mt        smallint,
    lingua_estrangeira text,
    status_redacao     smallint,

    nota_cn            numeric(6,2),
    nota_ch            numeric(6,2),
    nota_lc            numeric(6,2),
    nota_mt            numeric(6,2),
    nota_redacao       numeric(6,2),

    PRIMARY KEY (ano, nu_registro),
    CONSTRAINT fato_nota_cn_valida      CHECK (nota_cn      BETWEEN 0 AND 1000),
    CONSTRAINT fato_nota_ch_valida      CHECK (nota_ch      BETWEEN 0 AND 1000),
    CONSTRAINT fato_nota_lc_valida      CHECK (nota_lc      BETWEEN 0 AND 1000),
    CONSTRAINT fato_nota_mt_valida      CHECK (nota_mt      BETWEEN 0 AND 1000),
    CONSTRAINT fato_nota_redacao_valida CHECK (nota_redacao BETWEEN 0 AND 1000),
    CONSTRAINT fato_presenca_cn_valida  CHECK (presenca_cn   BETWEEN 0 AND 2),
    CONSTRAINT fato_presenca_ch_valida  CHECK (presenca_ch   BETWEEN 0 AND 2),
    CONSTRAINT fato_presenca_lc_valida  CHECK (presenca_lc   BETWEEN 0 AND 2),
    CONSTRAINT fato_presenca_mt_valida  CHECK (presenca_mt   BETWEEN 0 AND 2)
) PARTITION BY RANGE (ano);

COMMENT ON TABLE fato_resultado IS
    'Resultados por registro. Particionada por ano para permitir poda de particao. '
    'nu_registro e NU_INSCRICAO (2015-2023) ou NU_SEQUENCIAL (2024-2025).';

COMMENT ON COLUMN fato_resultado.nu_registro IS
    'NU_INSCRICAO (2015-2023) ou NU_SEQUENCIAL (2024-2025). Identificador '
    'pseudonimo do Inep; use para carga e join, nao exporte.';

DO $$
DECLARE
    v_ano smallint;
BEGIN
    FOR v_ano IN 2015..2025 LOOP
        EXECUTE format(
            'CREATE TABLE IF NOT EXISTS fato_resultado_%s '
            'PARTITION OF fato_resultado FOR VALUES FROM (%s) TO (%s)',
            v_ano, v_ano, v_ano + 1
        );
    END LOOP;
END
$$;

-- ---------------------------------------------------------------------------
-- Auditoria de carga
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS carga_log (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ano               smallint NOT NULL,
    fonte             text     NOT NULL,
    arquivo           text     NOT NULL,
    linhas_lidas      bigint,
    linhas_carregadas bigint,
    iniciado_em       timestamptz NOT NULL DEFAULT now(),
    concluido_em      timestamptz,
    status            text NOT NULL DEFAULT 'em_andamento',
    detalhe           text
);

COMMENT ON TABLE carga_log IS
    'Historico de execucoes de carga, uma linha por arquivo processado.';

COMMIT;
