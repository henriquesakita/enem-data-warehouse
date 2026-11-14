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
        assert cur.fetchone()[0] > 1_000_000
        cur.execute("SELECT count(*) FROM enem.fato_resultado")
        assert cur.fetchone()[0] > 1_000_000


def test_2024_nao_tem_ligacao_entre_perfil_e_resultado():
    from db import connect

    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT count(sk_candidato) FROM enem.fato_resultado WHERE ano = 2024")
        assert cur.fetchone()[0] == 0
