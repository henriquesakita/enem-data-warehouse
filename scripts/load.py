"""Carrega os microdados do ENEM no modelo dimensional.

O loader le o CSV diretamente do zip oficial (ou de uma copia extraida),
cria uma tabela de staging com todas as colunas como texto e transforma os
dados para as dimensoes e fatos. A carga e idempotente: rodar de novo o mesmo
ano nao duplica linhas.

Uso:
    python scripts/load.py --ano 2019
    python scripts/load.py --ano 2024 --keep-staging
    python scripts/load.py --ano 2025 --limit 100000
    python scripts/load.py --todos

Layouts:
    2015-2023  um CSV unico (MICRODADOS_ENEM_YYYY.csv)
    2024-2025  PARTICIPANTES_YYYY.csv + RESULTADOS_YYYY.csv (sem chave de ligacao)
"""

from __future__ import annotations

import argparse
import re
import sys
import time
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from db import connect, data_dir, run_sql_file, sql_files

# ---------------------------------------------------------------------------
# Configuracao por ano
# ---------------------------------------------------------------------------

ANOS = {
    2015: {"layout": "single", "arquivos": [("single", r"MICRODADOS_ENEM_2015\.csv$")]},
    2016: {"layout": "single", "arquivos": [("single", r"MICRODADOS_ENEM_2016\.csv$")]},
    2017: {"layout": "single", "arquivos": [("single", r"MICRODADOS_ENEM_2017\.csv$")]},
    2018: {"layout": "single", "arquivos": [("single", r"MICRODADOS_ENEM_2018\.csv$")]},
    2019: {"layout": "single", "arquivos": [("single", r"MICRODADOS_ENEM_2019\.csv$")]},
    2020: {"layout": "single", "arquivos": [("single", r"MICRODADOS_ENEM_2020\.csv$")]},
    2021: {"layout": "single", "arquivos": [("single", r"MICRODADOS_ENEM_2021\.csv$")]},
    2022: {"layout": "single", "arquivos": [("single", r"MICRODADOS_ENEM_2022\.csv$")]},
    2023: {"layout": "single", "arquivos": [("single", r"MICRODADOS_ENEM_2023\.csv$")]},
    2024: {
        "layout": "split",
        "arquivos": [
            ("participantes", r"PARTICIPANTES_2024\.csv$"),
            ("resultados", r"RESULTADOS_2024\.csv$"),
        ],
    },
    2025: {
        "layout": "split",
        "arquivos": [
            ("participantes", r"PARTICIPANTES_2025\.csv$"),
            ("resultados", r"RESULTADOS_2025\.csv$"),
        ],
    },
}

# ---------------------------------------------------------------------------
# Rotulos canonicos
# ---------------------------------------------------------------------------

SEXO = {"M": "Masculino", "F": "Feminino"}

COR_RACA = {
    "0": "Não declarado",
    "1": "Branca",
    "2": "Preta",
    "3": "Parda",
    "4": "Amarela",
    "5": "Indígena",
    "6": "Não dispõe da informação",
}

FAIXA_ETARIA = {
    "1": "Menor de 17 anos",
    "2": "17 anos",
    "3": "18 anos",
    "4": "19 anos",
    "5": "20 anos",
    "6": "21 anos",
    "7": "22 anos",
    "8": "23 anos",
    "9": "24 anos",
    "10": "25 anos",
    "11": "Entre 26 e 30 anos",
    "12": "Entre 31 e 35 anos",
    "13": "Entre 36 e 40 anos",
    "14": "Entre 41 e 45 anos",
    "15": "Entre 46 e 50 anos",
    "16": "Entre 51 e 55 anos",
    "17": "Entre 56 e 60 anos",
    "18": "Entre 61 e 65 anos",
    "19": "Entre 66 e 70 anos",
    "20": "Maior de 70 anos",
}

ESTADO_CIVIL = {
    "0": "Não informado",
    "1": "Solteiro(a)",
    "2": "Casado(a)/mora com companheiro(a)",
    "3": "Divorciado(a)/separado(a)",
    "4": "Viúvo(a)",
}

NACIONALIDADE = {
    "0": "Não informado",
    "1": "Brasileiro(a)",
    "2": "Brasileiro(a) naturalizado(a)",
    "3": "Estrangeiro(a)",
    "4": "Brasileiro(a) nato(a) no exterior",
}

TIPO_ENSINO = {
    "1": "Ensino regular",
    "2": "Educação especial",
}

SITUACAO_CONCLUSAO = {
    "1": "Já concluiu o Ensino Médio",
    "2": "Conclui no ano do exame",
    "3": "Conclui após o ano do exame",
    "4": "Não concluiu e não está cursando",
}

# 2015-2023: TP_ESCOLA (tipo de escola do ensino medio).
TIPO_ESCOLA = {
    "1": "Não respondeu",
    "2": "Pública",
    "3": "Privada",
}

# 2024-2025: Q023 (tipo de escola frequentada no ensino medio). Conceito
# diferente de TP_ESCOLA (tipo de escola do concluinte, 2015-2023).
# Codigos conforme dicionario oficial do Inep (Microdados Enem 2024).
TRAJETORIA_ENSINO_MEDIO = {
    "A": "Somente em escola pública",
    "B": "Parte em escola pública e parte em privada sem bolsa integral",
    "C": "Parte em escola pública e parte em privada com bolsa integral",
    "D": "Somente em escola privada sem bolsa integral",
    "E": "Somente em escola privada com bolsa integral",
    "F": "Não frequentou escola de ensino médio",
}

ESCOLARIDADE = {
    "A": "Nunca estudou",
    "B": "Fundamental I incompleto",
    "C": "Fundamental I completo",
    "D": "Fundamental II completo",
    "E": "Médio completo",
    "F": "Superior completo",
    "G": "Pós-graduação",
    "H": "Não sei",
}

ESCOLARIDADE_ORDINAL = {c: i for i, c in enumerate("ABCDEFG", start=1)}

RENDA_ORDINAL = {c: i for i, c in enumerate("ABCDEFGHIJKLMNOPQ", start=1)}

LINGUA = {"0": "Inglês", "1": "Espanhol"}

DEPENDENCIA = {
    "1": "Federal",
    "2": "Estadual",
    "3": "Municipal",
    "4": "Privada",
}

LOCALIZACAO = {"1": "Urbana", "2": "Rural"}

SITUACAO_FUNCIONAMENTO = {
    "1": "Em atividade",
    "2": "Paralisada",
    "3": "Extinta",
    "4": "Extinta em anos anteriores",
}

CAMPOS_CANDIDATO = [
    "TP_SEXO",
    "TP_FAIXA_ETARIA",
    "TP_COR_RACA",
    "TP_ESTADO_CIVIL",
    "TP_NACIONALIDADE",
    "TP_ENSINO",
    "TP_ST_CONCLUSAO",
    "TP_ANO_CONCLUIU",
    "IN_TREINEIRO",
]


def campos_socio(ano: int) -> dict[str, str]:
    if ano >= 2024:
        return {
            "pai": "Q001",
            "mae": "Q002",
            "moradores": "Q005",
            "renda": "Q007",
            "internet": "Q020",
            "computador": "Q021",
        }
    return {
        "pai": "Q001",
        "mae": "Q002",
        "moradores": "Q005",
        "renda": "Q006",
        "internet": "Q025",
        "computador": "Q024",
    }


# ---------------------------------------------------------------------------
# Leitura das fontes
# ---------------------------------------------------------------------------


@dataclass
class Fonte:
    ano: int
    kind: str
    nome: str
    path: Path | None = None
    zip_path: Path | None = None
    member: str | None = None
    encoding: str = "LATIN1"

    @contextmanager
    def open_binary(self) -> Iterator:
        if self.path is not None:
            with self.path.open("rb") as f:
                yield f
            return
        assert self.zip_path is not None and self.member is not None
        with zipfile.ZipFile(self.zip_path) as zf, zf.open(self.member) as f:
            yield f


def detectar_encoding(fonte: Fonte) -> str:
    """UTF-8 quando o arquivo abre assim; senao o latin-1 padrao do Inep."""
    with fonte.open_binary() as f:
        amostra = f.read(64 * 1024)
    try:
        amostra.decode("utf-8")
        return "UTF8"
    except UnicodeDecodeError:
        return "LATIN1"


def localizar_fonte(ano: int, kind: str, pattern: str) -> Fonte:
    base = data_dir() / "raw" / str(ano)
    if not base.exists():
        raise FileNotFoundError(f"{base} nao existe. Rode: python scripts/download.py --ano {ano}")

    regex = re.compile(pattern, re.IGNORECASE)

    # Prefere arquivos ja extraidos (necessario para 2025, que usa Deflate64).
    for path in base.rglob("*.csv"):
        if regex.search(path.name):
            fonte = Fonte(ano=ano, kind=kind, nome=path.name, path=path)
            fonte.encoding = detectar_encoding(fonte)
            return fonte

    for zip_path in base.glob("*.zip"):
        try:
            with zipfile.ZipFile(zip_path) as zf:
                for member in zf.namelist():
                    if regex.search(member.replace("\\", "/").split("/")[-1]):
                        fonte = Fonte(
                            ano=ano,
                            kind=kind,
                            nome=member.split("/")[-1],
                            zip_path=zip_path,
                            member=member,
                        )
                        fonte.encoding = detectar_encoding(fonte)
                        return fonte
        except zipfile.BadZipFile:
            continue

    raise FileNotFoundError(
        f"nenhum CSV que case com {pattern!r} em {base}. O download pode estar incompleto."
    )


def ler_cabecalho(fonte: Fonte) -> list[str]:
    with fonte.open_binary() as f:
        raw = f.readline()
    texto = raw.decode(fonte.encoding).lstrip("\ufeff").strip()
    return [c.strip() for c in texto.split(";")]


def nomes_staging(cabecalho: list[str]) -> tuple[list[str], dict[str, str]]:
    """Gera nomes de coluna seguros e o mapa cabecalho original -> staging."""
    nomes: list[str] = []
    usados: set[str] = set()
    for original in cabecalho:
        base = re.sub(r"[^0-9A-Za-z_]+", "_", original).strip("_").lower() or "coluna"
        nome = base
        i = 2
        while nome in usados:
            nome = f"{base}_{i}"
            i += 1
        usados.add(nome)
        nomes.append(nome)
    mapa = {original.upper(): nome for original, nome in zip(cabecalho, nomes, strict=False)}
    return nomes, mapa


# ---------------------------------------------------------------------------
# Staging
# ---------------------------------------------------------------------------


@dataclass
class Staging:
    ano: int
    kind: str
    tabela: str
    colmap: dict[str, str]
    linhas: int


def criar_staging(conn, fonte: Fonte, cabecalho: list[str], nomes: list[str]) -> str:
    tabela = f"stg.raw_{fonte.ano}_{fonte.kind}"
    colunas = ", ".join(f'"{n}" text' for n in nomes)
    with conn.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS {tabela}")
        # UNLOGGED evita WAL para uma tabela que existe só durante a carga.
        cur.execute(f"CREATE UNLOGGED TABLE {tabela} ({colunas}) WITH (autovacuum_enabled = false)")
    return tabela


def copiar_staging(
    conn,
    fonte: Fonte,
    tabela: str,
    nomes: list[str],
    limite: int | None = None,
) -> int:
    colunas = ", ".join(f'"{n}"' for n in nomes)
    sql = (
        f"COPY {tabela} ({colunas}) FROM STDIN WITH "
        f"(FORMAT csv, DELIMITER ';', HEADER true, ENCODING '{fonte.encoding}', NULL '')"
    )
    total = 0
    inicio = time.monotonic()

    with fonte.open_binary() as f, conn.cursor() as cur:
        with cur.copy(sql) as copy:
            if limite is not None:
                f.readline()  # cabecalho
                for total, linha in enumerate(f, start=1):
                    if total > limite:
                        total = limite
                        break
                    copy.write(linha)
            else:
                while True:
                    bloco = f.read(4 * 1024 * 1024)
                    if not bloco:
                        break
                    copy.write(bloco)
                    total += bloco.count(b"\n")
                    if time.monotonic() - inicio > 15:
                        print(f"    {fonte.nome}: {total:,} linhas enviadas")
                        inicio = time.monotonic()

    with conn.cursor() as cur:
        cur.execute(f"SELECT count(*) FROM {tabela}")
        total = cur.fetchone()[0]
    return total


# ---------------------------------------------------------------------------
# Geracao de SQL
# ---------------------------------------------------------------------------


def lit(valor: str) -> str:
    return "'" + str(valor).replace("'", "''") + "'"


def case_label(expr: str, mapa: dict[str, str]) -> str:
    whens = " ".join(f"WHEN {lit(k)} THEN {lit(v)}" for k, v in mapa.items())
    return f"(CASE upper(trim({expr})) {whens} END)"


def case_int(expr: str, mapa: dict[str, int]) -> str:
    whens = " ".join(f"WHEN {lit(k)} THEN {v}" for k, v in mapa.items())
    return f"(CASE upper(trim({expr})) {whens} END)"


def C(st: Staging, campo: str) -> str:
    coluna = st.colmap.get(campo.upper())
    return f's."{coluna}"' if coluna else "NULL::text"


def safe_int(expr: str) -> str:
    e = f"trim({expr})"
    return f"(CASE WHEN {e} ~ '^[0-9]+$' THEN {e}::int END)"


def safe_bigint(expr: str) -> str:
    e = f"trim({expr})"
    return f"(CASE WHEN {e} ~ '^[0-9]+$' THEN {e}::bigint END)"


def safe_smallint(expr: str, minimo: int, maximo: int) -> str:
    e = f"trim({expr})"
    return (
        f"(CASE WHEN {e} ~ '^[0-9]+$' AND {e}::int BETWEEN {minimo} AND {maximo} "
        f"THEN {e}::smallint END)"
    )


def safe_numeric(expr: str) -> str:
    e = f"replace(trim({expr}), ',', '.')"
    return f"(CASE WHEN {e} ~ '^[0-9]+(\\.[0-9]+)?$' THEN {e}::numeric END)"


def campos_candidato(ano: int) -> list[str]:
    """Campos que formam a mini-dimensao de perfil.

    A chave precisa conter todo atributo armazenado em dim_candidato. Se um
    campo fica de fora, dois perfis diferentes caem na mesma linha e o valor
    do atributo perdido vira o primeiro que chegou. Foi o que aconteceu com
    rede_escola enquanto TP_ESCOLA/Q023 nao estavam na chave.
    """
    return [*CAMPOS_CANDIDATO, "TP_ESCOLA" if ano <= 2023 else "Q023"]


def chave_candidato(st: Staging, ano: int) -> str:
    partes = ", ".join(f"upper(trim(coalesce({C(st, c)}, '')))" for c in campos_candidato(ano))
    return f"concat_ws('|', {partes})"


def chave_socio(st: Staging, ano: int) -> str:
    c = campos_socio(ano)
    partes = ", ".join(
        f"upper(trim(coalesce({C(st, c[chave])}, '')))"
        for chave in ("pai", "mae", "moradores", "renda", "internet", "computador")
    )
    return f"concat_ws('|', {partes})"


def sql_dim_candidato(st: Staging, ano: int) -> str:
    ano_concluiu = f"trim({C(st, 'TP_ANO_CONCLUIU')})"
    if ano <= 2023:
        rede = case_label(C(st, "TP_ESCOLA"), TIPO_ESCOLA)
        trajetoria = "NULL::text"
    else:
        rede = "NULL::text"
        trajetoria = case_label(C(st, "Q023"), TRAJETORIA_ENSINO_MEDIO)
    return f"""
INSERT INTO enem.dim_candidato
    (chave, sexo, faixa_etaria, cor_raca, estado_civil, nacionalidade,
     tipo_ensino, rede_escola, trajetoria_ensino_medio, situacao_conclusao,
     anos_desde_conclusao, treineiro)
SELECT DISTINCT
    {chave_candidato(st, ano)},
    {case_label(C(st, "TP_SEXO"), SEXO)},
    {case_label(C(st, "TP_FAIXA_ETARIA"), FAIXA_ETARIA)},
    {case_label(C(st, "TP_COR_RACA"), COR_RACA)},
    {case_label(C(st, "TP_ESTADO_CIVIL"), ESTADO_CIVIL)},
    {case_label(C(st, "TP_NACIONALIDADE"), NACIONALIDADE)},
    {case_label(C(st, "TP_ENSINO"), TIPO_ENSINO)},
    {rede},
    {trajetoria},
    {case_label(C(st, "TP_ST_CONCLUSAO"), SITUACAO_CONCLUSAO)},
    CASE WHEN {ano_concluiu} ~ '^[0-9]+$' AND {ano_concluiu} <> '0'
         THEN {ano_concluiu}::smallint END,
    upper(trim(coalesce({C(st, "IN_TREINEIRO")}, '0'))) = '1'
FROM {st.tabela} s
WHERE {safe_bigint(C(st, "NU_INSCRICAO"))} IS NOT NULL
ON CONFLICT (chave) DO NOTHING;
"""


def sql_dim_socio(st: Staging, ano: int) -> str:
    c = campos_socio(ano)
    pai, mae = C(st, c["pai"]), C(st, c["mae"])
    moradores = C(st, c["moradores"])
    renda = C(st, c["renda"])
    internet = C(st, c["internet"])
    computador = C(st, c["computador"])

    tem_dado = " OR ".join(
        f"coalesce(trim({x}), '') <> ''" for x in (pai, mae, moradores, renda, internet, computador)
    )
    renda_codigo = (
        f"(CASE WHEN upper(trim({renda})) ~ '^[A-Q]$' THEN upper(trim({renda}))::char(1) END)"
    )
    return f"""
INSERT INTO enem.dim_socioeconomico
    (chave, escolaridade_pai, escolaridade_mae,
     escolaridade_pai_ordinal, escolaridade_mae_ordinal,
     renda_faixa_codigo, renda_faixa_ordinal, qtd_moradores,
     tem_internet, tem_computador)
SELECT DISTINCT
    {chave_socio(st, ano)},
    {case_label(pai, ESCOLARIDADE)},
    {case_label(mae, ESCOLARIDADE)},
    {case_int(pai, ESCOLARIDADE_ORDINAL)},
    {case_int(mae, ESCOLARIDADE_ORDINAL)},
    {renda_codigo},
    {case_int(renda, RENDA_ORDINAL)},
    {safe_smallint(moradores, 1, 20)},
    CASE upper(trim({internet}))
        WHEN 'A' THEN false
        WHEN 'B' THEN true
    END,
    CASE
        WHEN upper(trim({computador})) IN ('B', 'C', 'D', 'E') THEN true
        WHEN upper(trim({computador})) = 'A' THEN false
    END
FROM {st.tabela} s
WHERE {tem_dado}
ON CONFLICT (chave) DO NOTHING;
"""


def sql_dim_localidade(st: Staging) -> str:
    codigo = C(st, "CO_MUNICIPIO_PROVA")
    municipio = C(st, "NO_MUNICIPIO_PROVA")
    uf = C(st, "SG_UF_PROVA")
    return f"""
INSERT INTO enem.dim_localidade (codigo_municipio, municipio, uf, regiao)
SELECT DISTINCT ON (t.codigo, t.uf)
       t.codigo, coalesce(nullif(trim(t.municipio), ''), ''), t.uf, r.regiao
FROM (
    SELECT {safe_int(codigo)} AS codigo,
           {municipio} AS municipio,
           upper(trim({uf})) AS uf
    FROM {st.tabela} s
) t
JOIN enem.ref_uf r ON r.uf = t.uf
WHERE t.codigo IS NOT NULL AND t.uf ~ '^[A-Z]{{2}}$'
ORDER BY t.codigo, t.uf, t.municipio
ON CONFLICT (codigo_municipio, uf) DO NOTHING;
"""


def sql_dim_escola(st: Staging, ano: int) -> str:
    codigo = C(st, "CO_ESCOLA")
    nome = C(st, "NO_ESCOLA")
    municipio = C(st, "NO_MUNICIPIO_ESC")
    uf = C(st, "SG_UF_ESC")
    return f"""
INSERT INTO enem.dim_escola
    (ano_referencia, codigo_escola, nome_escola, codigo_municipio, municipio,
     uf, dependencia, localizacao, situacao_funcionamento)
SELECT DISTINCT ON (t.codigo)
       {ano}, t.codigo, t.nome, t.codigo_municipio, t.municipio, t.uf,
       {case_label("t.dependencia", DEPENDENCIA)},
       {case_label("t.localizacao", LOCALIZACAO)},
       {case_label("t.situacao", SITUACAO_FUNCIONAMENTO)}
FROM (
    SELECT {safe_bigint(codigo)} AS codigo,
           {nome} AS nome,
           {safe_int(C(st, "CO_MUNICIPIO_ESC"))} AS codigo_municipio,
           {municipio} AS municipio,
           upper(trim({uf})) AS uf,
           {C(st, "TP_DEPENDENCIA_ADM_ESC")} AS dependencia,
           {C(st, "TP_LOCALIZACAO_ESC")} AS localizacao,
           {C(st, "TP_SIT_FUNC_ESC")} AS situacao
    FROM {st.tabela} s
) t
WHERE t.codigo IS NOT NULL
ORDER BY t.codigo, t.nome
ON CONFLICT (ano_referencia, codigo_escola)
    WHERE codigo_escola IS NOT NULL
    DO NOTHING;
"""


def join_localidade(st: Staging) -> str:
    return f"""LEFT JOIN enem.dim_localidade dl
        ON dl.codigo_municipio = {safe_int(C(st, "CO_MUNICIPIO_PROVA"))}
       AND dl.uf = upper(trim({C(st, "SG_UF_PROVA")}))"""


def sql_fato_participante(st: Staging, ano: int) -> str:
    nu = C(st, "NU_INSCRICAO")
    return f"""
INSERT INTO enem.fato_participante
    (ano, nu_inscricao, sk_candidato, sk_socioeconomico, sk_localidade)
SELECT {ano}, {safe_bigint(nu)}, dc.sk_candidato, ds.sk_socioeconomico, dl.sk_localidade
FROM {st.tabela} s
JOIN enem.dim_candidato dc ON dc.chave = {chave_candidato(st, ano)}
LEFT JOIN enem.dim_socioeconomico ds ON ds.chave = {chave_socio(st, ano)}
{join_localidade(st)}
WHERE {safe_bigint(nu)} IS NOT NULL
ON CONFLICT (ano, nu_inscricao) DO NOTHING;
"""


def sql_fato_resultado(st: Staging, ano: int, ligado: bool) -> str:
    nu = C(st, "NU_INSCRICAO") if ano <= 2023 else C(st, "NU_SEQUENCIAL")
    if ligado:
        candidato = "dc.sk_candidato"
        socio = "ds.sk_socioeconomico"
        joins = (
            f"LEFT JOIN enem.dim_candidato dc ON dc.chave = {chave_candidato(st, ano)}\n"
            f"LEFT JOIN enem.dim_socioeconomico ds ON ds.chave = {chave_socio(st, ano)}"
        )
    else:
        candidato = "NULL::bigint"
        socio = "NULL::bigint"
        joins = ""

    escola = C(st, "CO_ESCOLA")
    return f"""
INSERT INTO enem.fato_resultado
    (ano, nu_registro, sk_localidade, sk_escola, sk_candidato, sk_socioeconomico,
     presenca_cn, presenca_ch, presenca_lc, presenca_mt,
     lingua_estrangeira, status_redacao,
     nota_cn, nota_ch, nota_lc, nota_mt, nota_redacao)
SELECT
    {ano},
    {safe_bigint(nu)},
    dl.sk_localidade,
    de.sk_escola,
    {candidato},
    {socio},
    {safe_smallint(C(st, "TP_PRESENCA_CN"), 0, 2)},
    {safe_smallint(C(st, "TP_PRESENCA_CH"), 0, 2)},
    {safe_smallint(C(st, "TP_PRESENCA_LC"), 0, 2)},
    {safe_smallint(C(st, "TP_PRESENCA_MT"), 0, 2)},
    {case_label(C(st, "TP_LINGUA"), LINGUA)},
    {safe_smallint(C(st, "TP_STATUS_REDACAO"), 0, 9)},
    {safe_numeric(C(st, "NU_NOTA_CN"))},
    {safe_numeric(C(st, "NU_NOTA_CH"))},
    {safe_numeric(C(st, "NU_NOTA_LC"))},
    {safe_numeric(C(st, "NU_NOTA_MT"))},
    {safe_numeric(C(st, "NU_NOTA_REDACAO"))}
FROM {st.tabela} s
{join_localidade(st)}
LEFT JOIN enem.dim_escola de
       ON de.ano_referencia = {ano}
      AND de.codigo_escola = {safe_bigint(escola)}
{joins}
WHERE {safe_bigint(nu)} IS NOT NULL
ON CONFLICT (ano, nu_registro) DO NOTHING;
"""


# ---------------------------------------------------------------------------
# Execucao
# ---------------------------------------------------------------------------


def registrar_inicio(conn, ano: int, fonte: str, arquivo: str) -> int:
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO enem.carga_log (ano, fonte, arquivo) VALUES (%s, %s, %s) RETURNING id",
            (ano, fonte, arquivo),
        )
        return cur.fetchone()[0]


def registrar_fim(conn, log_id: int, linhas: int, status: str, detalhe: str | None = None) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE enem.carga_log SET linhas_lidas = %s, linhas_carregadas = %s, "
            "status = %s, detalhe = %s, concluido_em = now() WHERE id = %s",
            (linhas, linhas, status, detalhe, log_id),
        )


def resumir_erro(exc: Exception) -> str:
    """Resume a falha sem copiar valores da linha para o log de carga.

    Mensagens do PostgreSQL em COPY podem incluir o conteudo da linha
    (NU_INSCRICAO, respostas). O console mostra o erro completo para
    depuracao; no banco fica apenas o tipo e o SQLSTATE.
    """
    sqlstate = getattr(exc, "sqlstate", None)
    return f"{type(exc).__name__}" + (f" (SQLSTATE {sqlstate})" if sqlstate else "")


def contar_nao_mapeados(conn, st: Staging, ano: int) -> dict[str, int]:
    """Conta codigos brutos preenchidos que nao estao no mapeamento conhecido.

    Esses valores viram NULL na dimensao/fato; registrar a contagem evita
    regressao silenciosa quando um dicionario novo traz codigos inesperados.
    Faz uma unica passada na staging com count(*) FILTER (...).
    """
    checks: list[tuple[str, set[str]]] = [
        ("TP_SEXO", set(SEXO)),
        ("TP_FAIXA_ETARIA", set(FAIXA_ETARIA)),
        ("TP_COR_RACA", set(COR_RACA)),
        ("TP_ESTADO_CIVIL", set(ESTADO_CIVIL)),
        ("TP_NACIONALIDADE", set(NACIONALIDADE)),
        ("TP_ST_CONCLUSAO", set(SITUACAO_CONCLUSAO)),
        ("TP_ENSINO", set(TIPO_ENSINO)),
        ("TP_PRESENCA_CN", {"0", "1", "2"}),
        ("TP_PRESENCA_CH", {"0", "1", "2"}),
        ("TP_PRESENCA_LC", {"0", "1", "2"}),
        ("TP_PRESENCA_MT", {"0", "1", "2"}),
        ("TP_STATUS_REDACAO", {str(i) for i in range(10)}),
        ("TP_LINGUA", set(LINGUA)),
        ("TP_DEPENDENCIA_ADM_ESC", set(DEPENDENCIA)),
        ("TP_LOCALIZACAO_ESC", set(LOCALIZACAO)),
        ("TP_SIT_FUNC_ESC", set(SITUACAO_FUNCIONAMENTO)),
        ("Q001", set(ESCOLARIDADE)),
        ("Q002", set(ESCOLARIDADE)),
    ]
    if ano <= 2023:
        checks.append(("TP_ESCOLA", set(TIPO_ESCOLA)))
    else:
        checks.append(("Q023", set(TRAJETORIA_ENSINO_MEDIO)))

    ativos = [(col, validos) for col, validos in checks if col in st.colmap]
    if not ativos:
        return {}

    exprs = []
    params: list[str] = []
    for col, validos in ativos:
        raw = C(st, col)
        placeholders = ", ".join(["%s"] * len(validos))
        params.extend(v.upper() for v in validos)
        exprs.append(
            f"count(*) FILTER (WHERE trim(coalesce({raw}, '')) <> '' "
            f"AND upper(trim({raw})) NOT IN ({placeholders}))"
        )

    sql = f"SELECT {', '.join(exprs)} FROM {st.tabela} s"
    with conn.cursor() as cur:
        cur.execute(sql, params)
        row = cur.fetchone()

    achados: dict[str, int] = {}
    for (col, _), n in zip(ativos, row, strict=True):
        if n:
            achados[col] = n
    return achados


def executar(conn, sql: str, descricao: str) -> int:
    inicio = time.monotonic()
    with conn.cursor() as cur:
        cur.execute(sql)
        afetadas = cur.rowcount
    print(f"  {descricao}: {afetadas:,} linhas ({time.monotonic() - inicio:.1f}s)")
    return afetadas


def carregar_ano(conn, ano: int, limite: int | None, manter_staging: bool) -> None:
    config = ANOS[ano]
    print(f"\n=== {ano} ({config['layout']}) ===")

    with conn.cursor() as cur:
        cur.execute("SET work_mem = '256MB'")
        cur.execute("SET maintenance_work_mem = '512MB'")
        cur.execute("SET synchronous_commit = off")
        cur.execute("SET jit = off")

    stagings: dict[str, Staging] = {}
    log_ids: dict[str, int] = {}

    for kind, pattern in config["arquivos"]:
        fonte = localizar_fonte(ano, kind, pattern)
        print(f"  fonte: {fonte.nome}")
        log_id = registrar_inicio(conn, ano, kind, fonte.nome)
        log_ids[kind] = log_id
        try:
            cabecalho = ler_cabecalho(fonte)
            nomes, mapa = nomes_staging(cabecalho)
            tabela = criar_staging(conn, fonte, cabecalho, nomes)
            print(f"  staging {tabela} com {len(nomes)} colunas")
            linhas = copiar_staging(conn, fonte, tabela, nomes, limite=limite)
            print(f"  copiadas {linhas:,} linhas")
            stagings[kind] = Staging(ano, kind, tabela, mapa, linhas)
            registrar_fim(conn, log_id, linhas, "staging_ok")
        except Exception as exc:  # noqa: BLE001
            registrar_fim(conn, log_id, 0, "erro", resumir_erro(exc))
            raise

    # Dimensoes e fatos em transacao: em falha, nada parcial fica comitado.
    principal = stagings.get("participantes") or stagings["single"]
    try:
        with conn.transaction():
            executar(conn, sql_dim_candidato(principal, ano), "dim_candidato")
            executar(conn, sql_dim_socio(principal, ano), "dim_socioeconomico")

            for st in stagings.values():
                executar(conn, sql_dim_localidade(st), f"dim_localidade ({st.kind})")

            if "resultados" in stagings:
                executar(conn, sql_dim_escola(stagings["resultados"], ano), "dim_escola")
            else:
                executar(conn, sql_dim_escola(principal, ano), "dim_escola")

            n_participante = executar(
                conn, sql_fato_participante(principal, ano), "fato_participante"
            )

            if "resultados" in stagings:
                n_resultado = executar(
                    conn,
                    sql_fato_resultado(stagings["resultados"], ano, ligado=False),
                    "fato_resultado",
                )
            else:
                n_resultado = executar(
                    conn, sql_fato_resultado(principal, ano, ligado=True), "fato_resultado"
                )
    except Exception as exc:  # noqa: BLE001
        for log_id in log_ids.values():
            registrar_fim(conn, log_id, 0, "erro", resumir_erro(exc))
        raise

    descartadas = {}
    for st in stagings.values():
        col = "NU_INSCRICAO" if st.kind in ("single", "participantes") else "NU_SEQUENCIAL"
        if col in st.colmap:
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT count(*) FROM {st.tabela} s WHERE {safe_bigint(C(st, col))} IS NULL"
                )
                descartadas[st.kind] = cur.fetchone()[0]

    nao_mapeados: dict[str, dict[str, int]] = {}
    for kind, st in stagings.items():
        nao_mapeados[kind] = contar_nao_mapeados(conn, st, ano)
        if nao_mapeados[kind]:
            resumo = ", ".join(f"{c}={n}" for c, n in sorted(nao_mapeados[kind].items()))
            print(f"  aviso: codigos nao mapeados ({kind}): {resumo}")

    with conn.cursor() as cur:
        for kind, log_id in log_ids.items():
            carregadas = n_resultado if kind in ("single", "resultados") else n_participante
            partes = []
            d = descartadas.get(kind, 0)
            if d:
                partes.append(f"descartadas_sem_id={d}")
            for col, n in sorted(nao_mapeados.get(kind, {}).items()):
                partes.append(f"nao_mapeado.{col}={n}")
            if carregadas == 0 and stagings[kind].linhas > 0:
                partes.append("reexecucao_sem_novas_linhas")
            detalhe = "; ".join(partes) if partes else None
            cur.execute(
                "UPDATE enem.carga_log SET linhas_carregadas = %s, status = 'ok', "
                "detalhe = COALESCE(%s, detalhe) WHERE id = %s",
                (carregadas, detalhe, log_id),
            )

    with conn.cursor() as cur:
        cur.execute("ANALYZE")

    if not manter_staging:
        with conn.cursor() as cur:
            for st in stagings.values():
                cur.execute(f"DROP TABLE IF EXISTS {st.tabela}")
        print("  staging removido")


def anos_disponiveis() -> list[int]:
    """Anos com algum arquivo (zip ou csv) presente em data/raw."""
    base = data_dir() / "raw"
    anos: list[int] = []
    for ano in sorted(ANOS):
        pasta = base / str(ano)
        if not pasta.exists():
            continue
        if any(pasta.rglob("*.csv")) or any(pasta.glob("*.zip")):
            anos.append(ano)
    return anos


INDICES_SECUNDARIOS = (
    "fato_participante_localidade_idx",
    "fato_resultado_localidade_idx",
    "fato_resultado_escola_idx",
)


def remover_indices(conn) -> None:
    """Remove índices secundários para não mantê-los durante a carga em massa."""
    with conn.cursor() as cur:
        for nome in INDICES_SECUNDARIOS:
            cur.execute(f"DROP INDEX IF EXISTS enem.{nome}")
    print("indices secundarios removidos para a carga")


def recriar_indices(conn) -> None:
    run_sql_file(conn, sql_files("03_indexes.sql")[0])
    with conn.cursor() as cur:
        cur.execute("ANALYZE")
    print("indices secundarios recriados")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ano", type=int, choices=sorted(ANOS), help="ano a carregar")
    parser.add_argument("--todos", action="store_true", help="carrega todos os anos disponiveis")
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="carrega apenas as N primeiras linhas de cada arquivo (teste)",
    )
    parser.add_argument(
        "--keep-staging",
        action="store_true",
        help="mantem as tabelas stg.raw_* para inspecao",
    )
    parser.add_argument(
        "--otimizar",
        action="store_true",
        help="remove indices secundarios durante a carga e recria no final",
    )
    args = parser.parse_args()

    if not args.ano and not args.todos:
        parser.error("informe --ano YYYY ou --todos")

    anos = anos_disponiveis() if args.todos else [args.ano]
    if not anos:
        parser.error("nenhum ano com dados em data/raw")

    with connect() as conn:
        if args.otimizar:
            remover_indices(conn)
        for ano in anos:
            carregar_ano(conn, ano, args.limit, args.keep_staging)
        if args.otimizar:
            recriar_indices(conn)

    print("\ncarga concluida")
    return 0


if __name__ == "__main__":
    sys.exit(main())
