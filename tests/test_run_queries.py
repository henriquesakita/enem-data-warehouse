"""Testes da formatacao dos CSVs gerados por run_queries.py."""

from __future__ import annotations

from decimal import Decimal

from run_queries import formatar


def test_decimal_usa_virgula_para_o_excel_em_portugues():
    assert formatar(Decimal("523.4")) == "523,4"
    assert formatar(Decimal("0.0")) == "0,0"


def test_valores_nao_numericos_passam_intactos():
    assert formatar(7) == 7
    assert formatar("Pública") == "Pública"


def test_nulo_vira_campo_vazio():
    assert formatar(None) == ""
