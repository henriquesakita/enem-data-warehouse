"""Testes da anonimização das amostras versionadas."""

from __future__ import annotations

import csv
import re
from pathlib import Path

from sample import anonimizar, id_sintetico, resposta_sintetica

RAIZ = Path(__file__).resolve().parents[1]


def test_id_sintetico_tem_o_formato_do_original():
    assert id_sintetico("NU_INSCRICAO", 2019, 1) == "999190000001"
    assert id_sintetico("NU_INSCRICAO", 2025, 200) == "999250000200"
    assert id_sintetico("NU_SEQUENCIAL", 2025, 200) == "925200"


def test_resposta_sintetica_preserva_tamanho_e_marcadores():
    original = "ABCDE*."
    sintetica = resposta_sintetica(original, semente=42)

    assert len(sintetica) == len(original)
    assert sintetica[-2:] == "*."
    assert set(sintetica[:5]) <= set("ABCDE")


def test_anonimizar_troca_identificadores_e_respostas():
    cabecalho = ["NU_INSCRICAO", "NU_ANO", "TX_RESPOSTAS_CN", "NU_NOTA_CN"]
    linha = ["id-original", "2019", "ABCDE*.", "523.4"]

    anonimizada = anonimizar(linha, cabecalho, indice=1, ano=2019)

    assert anonimizada[0] == "999190000001"
    assert anonimizada[1] == "2019"
    assert anonimizada[2] != "ABCDE*."
    assert anonimizada[2][-2:] == "*."
    assert anonimizada[3] == "523.4"


def test_amostras_versionadas_usam_ids_sinteticos():
    for caminho in sorted((RAIZ / "data" / "sample").glob("*.csv")):
        with caminho.open(encoding="utf-8", newline="") as arquivo:
            leitor = csv.DictReader(arquivo, delimiter=";")
            linhas = list(leitor)
            colunas = set(leitor.fieldnames or [])

        assert len(linhas) == 200, caminho.name

        for coluna, padrao in (
            ("NU_INSCRICAO", r"999\d{9}"),
            ("NU_SEQUENCIAL", r"9\d{5}"),
        ):
            if coluna not in colunas:
                continue
            valores = [linha[coluna] for linha in linhas if linha[coluna]]
            assert valores, f"{caminho.name}: {coluna} vazio"
            assert all(re.fullmatch(padrao, valor) for valor in valores), caminho.name
            assert len(set(valores)) == len(valores), caminho.name
