"""Testes de integração. Rode com ENEM_TEST_DB=1 após carregar os dados."""

from __future__ import annotations

import os

import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("ENEM_TEST_DB") != "1",
    reason="defina ENEM_TEST_DB=1 e tenha um banco carregado",
)


def test_dimensao_tempo_completa():
    from db import connect

    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM enem.dim_tempo WHERE ano BETWEEN 2015 AND 2025")
        assert cur.fetchone()[0] == 11


def test_dimensoes_sem_chave_duplicada():
    from db import connect

    with connect() as conn, conn.cursor() as cur:
        for tabela in ("dim_candidato", "dim_socioeconomico"):
            cur.execute(
                f"SELECT count(*) FROM ("
                f"  SELECT chave FROM enem.{tabela} GROUP BY chave HAVING count(*) > 1"
                f") d"
            )
            assert cur.fetchone()[0] == 0, tabela


def test_fatos_tem_registros():
    from db import connect

    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM enem.fato_participante")
        assert cur.fetchone()[0] > 0
        cur.execute("SELECT count(*) FROM enem.fato_resultado")
        assert cur.fetchone()[0] > 0


def test_anos_sem_chave_de_ligacao_nao_tem_sk_candidato():
    from db import connect

    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT ano, count(sk_candidato) FROM enem.fato_resultado "
            "WHERE ano >= 2024 GROUP BY ano ORDER BY ano"
        )
        for ano, n in cur.fetchall():
            assert n == 0, f"ano {ano} deveria ter sk_candidato nulo"
