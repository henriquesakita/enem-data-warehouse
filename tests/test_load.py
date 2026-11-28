"""Testes das transformações do loader, sem depender do banco."""

from __future__ import annotations

import re
from pathlib import Path

import load

RAIZ = Path(__file__).resolve().parents[1]


def test_campos_socio_muda_o_codigo_da_renda_em_2024():
    antigo = load.campos_socio(2023)
    novo = load.campos_socio(2024)

    assert antigo["renda"] == "Q006"
    assert antigo["computador"] == "Q024"
    assert antigo["internet"] == "Q025"

    assert novo["renda"] == "Q007"
    assert novo["computador"] == "Q021"
    assert novo["internet"] == "Q020"


def test_nomes_staging_remove_acentos_e_deduplica():
    nomes, mapa = load.nomes_staging(["NU_INSCRICAO", "NU_INSCRICAO", "TP_SEXO", "ÇÃ"])

    assert nomes == ["nu_inscricao", "nu_inscricao_2", "tp_sexo", "coluna"]
    assert mapa["TP_SEXO"] == "tp_sexo"


def test_case_label_normaliza_codigo():
    sql = load.case_label('s."tp_sexo"', load.SEXO)

    assert 'upper(trim(s."tp_sexo"))' in sql
    assert "WHEN 'M' THEN 'Masculino'" in sql
    assert "WHEN 'F' THEN 'Feminino'" in sql


def test_safe_int_so_aceita_digitos():
    sql = load.safe_int('s."nu"')

    assert "~ '^[0-9]+$'" in sql
    assert "::int" in sql


def test_safe_smallint_limita_intervalo():
    sql = load.safe_smallint('s."presenca"', 0, 2)

    assert "BETWEEN 0 AND 2" in sql
    assert "::smallint" in sql


def test_safe_numeric_troca_virgula_por_ponto():
    sql = load.safe_numeric('s."nota"')

    assert "replace(trim(s.\"nota\"), ',', '.')" in sql
    assert "::numeric" in sql


def test_rede_escola_e_trajetoria_sao_colunas_separadas():
    staging = load.Staging(
        ano=2023,
        kind="single",
        tabela="stg.raw_2023_single",
        colmap={"TP_ESCOLA": "tp_escola", "Q023": "q023", "TP_ANO_CONCLUIU": "tp_ano_concluiu"},
        linhas=0,
    )

    antigo = load.sql_dim_candidato(staging, 2023)
    novo = load.sql_dim_candidato(staging, 2024)

    # 2015-2023: rede_escola vem de TP_ESCOLA; trajetoria_ensino_medio fica nula
    linhas_antigo = antigo.splitlines()
    idx_escola = next(
        i
        for i, line in enumerate(linhas_antigo)
        if 's."tp_escola"' in line and "concat_ws" not in line
    )
    idx_traj_nula = next(i for i, line in enumerate(linhas_antigo) if line.strip() == "NULL::text,")
    idx_conclusao = next(
        i for i, line in enumerate(linhas_antigo) if "Conclui no ano do exame" in line
    )
    assert idx_escola < idx_traj_nula < idx_conclusao
    assert 's."q023"' not in antigo

    # 2024-2025: trajetoria_ensino_medio vem de Q023; rede_escola fica nula
    linhas_novo = novo.splitlines()
    idx_rede_nula = next(i for i, line in enumerate(linhas_novo) if line.strip() == "NULL::text,")
    idx_q023 = next(
        i for i, line in enumerate(linhas_novo) if 's."q023"' in line and "concat_ws" not in line
    )
    idx_conclusao_novo = next(
        i for i, line in enumerate(linhas_novo) if "Conclui no ano do exame" in line
    )
    assert idx_rede_nula < idx_q023 < idx_conclusao_novo


def test_anos_desde_conclusao_guarda_codigo_relativo():
    staging = load.Staging(
        ano=2023,
        kind="single",
        tabela="stg.raw_2023_single",
        colmap={"TP_ANO_CONCLUIU": "tp_ano_concluiu", "TP_ESCOLA": "tp_escola"},
        linhas=0,
    )

    sql = load.sql_dim_candidato(staging, 2023)

    assert "anos_desde_conclusao" in sql
    assert "ano_conclusao_em" not in sql
    # guarda o codigo bruto (1-18), nao ano absoluto
    assert "::smallint" in sql
    assert "2023 -" not in sql


def test_fato_resultado_sem_chave_de_ligacao_em_2024():
    staging = load.Staging(
        ano=2024,
        kind="resultados",
        tabela="stg.raw_2024_resultados",
        colmap={
            "NU_SEQUENCIAL": "nu_sequencial",
            "CO_ESCOLA": "co_escola",
            "CO_MUNICIPIO_PROVA": "co_municipio_prova",
            "SG_UF_PROVA": "sg_uf_prova",
        },
        linhas=0,
    )

    sql = load.sql_fato_resultado(staging, 2024, ligado=False)

    assert "NULL::bigint" in sql
    assert "dim_candidato" not in sql
    assert 's."nu_sequencial"' in sql


def test_chave_do_candidato_inclui_o_tipo_de_escola():
    """Sem isso, perfis iguais com redes diferentes caem na mesma linha."""
    staging = load.Staging(
        ano=2023,
        kind="single",
        tabela="stg.raw_2023_single",
        colmap={"TP_ESCOLA": "tp_escola", "Q023": "q023"},
        linhas=0,
    )

    antiga = load.chave_candidato(staging, 2023)
    nova = load.chave_candidato(staging, 2024)

    assert 's."tp_escola"' in antiga
    assert 's."q023"' in nova
    assert len(load.campos_candidato(2023)) == len(load.CAMPOS_CANDIDATO) + 1


def test_sql_dim_socio_troca_a_coluna_de_renda_em_2024():
    staging = load.Staging(
        ano=2023,
        kind="single",
        tabela="stg.raw_2023_single",
        colmap={"Q006": "q006", "Q007": "q007"},
        linhas=0,
    )

    antigo = load.sql_dim_socio(staging, 2023)
    novo = load.sql_dim_socio(staging, 2024)

    assert 's."q006"' in antigo
    assert 's."q006"' not in novo
    assert 's."q007"' in novo
    assert "renda_faixa_ordinal" in antigo


def test_indices_removidos_na_carga_existem_no_sql():
    """A lista do loader precisa acompanhar sql/03_indexes.sql."""
    sql = (RAIZ / "sql" / "03_indexes.sql").read_text(encoding="utf-8")
    no_arquivo = set(re.findall(r"CREATE INDEX IF NOT EXISTS (\w+)", sql))

    assert set(load.INDICES_SECUNDARIOS) <= no_arquivo
    assert all(nome.startswith("fato_") for nome in load.INDICES_SECUNDARIOS)


def test_views_nao_expoem_identificadores():
    sql = (RAIZ / "sql" / "02_views.sql").read_text(encoding="utf-8")

    assert "nu_registro" not in sql
    assert "nu_inscricao" not in sql


def test_resumir_erro_nao_copia_valores_da_linha():
    exc = ValueError('COPY falhou na linha: "valor-sensivel"')
    resumo = load.resumir_erro(exc)

    assert "valor-sensivel" not in resumo
    assert "ValueError" in resumo


def test_detectar_encoding_distingue_utf8_e_latin1(tmp_path):
    utf8 = tmp_path / "utf8.csv"
    utf8.write_text("NO_MUNICIPIO\nBrasília\n", encoding="utf-8")
    latin1 = tmp_path / "latin1.csv"
    latin1.write_text("NO_MUNICIPIO\nBrasília\n", encoding="latin-1")

    fonte_utf8 = load.Fonte(ano=2019, kind="single", nome="utf8.csv", path=utf8)
    fonte_latin1 = load.Fonte(ano=2019, kind="single", nome="latin1.csv", path=latin1)

    assert load.detectar_encoding(fonte_utf8) == "UTF8"
    assert load.detectar_encoding(fonte_latin1) == "LATIN1"


def test_anos_tem_layout_definido():
    assert load.ANOS[2019]["layout"] == "single"
    assert load.ANOS[2023]["layout"] == "single"
    assert load.ANOS[2024]["layout"] == "split"
    assert load.ANOS[2025]["layout"] == "split"


def test_contar_nao_mapeados_usa_uma_passada_e_cobre_campos_criticos():
    class FakeCursor:
        def __init__(self):
            self.sql = ""
            self.params = None

        def execute(self, sql, params):
            self.sql = sql
            self.params = params

        def fetchone(self):
            # TP_SEXO ok, TP_DEPENDENCIA_ADM_ESC tem 1, Q001 tem 2
            return (0, 1, 2)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    class FakeConn:
        def __init__(self):
            self.cur = FakeCursor()

        def cursor(self):
            return self.cur

    st = load.Staging(
        ano=2024,
        kind="participantes",
        tabela="stg.raw_2024_participantes",
        colmap={
            "TP_SEXO": "tp_sexo",
            "Q001": "q001",
            "TP_DEPENDENCIA_ADM_ESC": "tp_dependencia_adm_esc",
        },
        linhas=10,
    )

    conn = FakeConn()
    achados = load.contar_nao_mapeados(conn, st, 2024)

    assert achados == {"Q001": 2, "TP_DEPENDENCIA_ADM_ESC": 1}
    assert conn.cur.sql.count("count(*) FILTER") == 3
    assert "FROM stg.raw_2024_participantes s" in conn.cur.sql
    assert conn.cur.sql.count("SELECT") == 1
