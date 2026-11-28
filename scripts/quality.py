"""Executa as checagens de qualidade e imprime uma tabela no terminal.

Uso:
    python scripts/quality.py
    python scripts/quality.py --somente-falhas

O codigo de saida e 1 quando alguma checagem falha, o que permite usar o
script em pipeline de CI ou em uma etapa do Makefile.
"""

from __future__ import annotations

import argparse
import sys

from db import ROOT, connect


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--somente-falhas",
        action="store_true",
        help="mostra apenas as checagens com status FALHA",
    )
    parser.add_argument(
        "--limiar-cobertura",
        type=int,
        default=1_000_000,
        help="minimo de linhas por ano nas checagens de cobertura (padrao: 1000000)",
    )
    args = parser.parse_args()

    sql = (ROOT / "sql" / "04_quality_checks.sql").read_text(encoding="utf-8")
    sql = sql.replace(
        "SELECT 1000000::bigint AS limiar_cobertura",
        f"SELECT {int(args.limiar_cobertura)}::bigint AS limiar_cobertura",
        1,
    )

    with connect() as conn, conn.cursor() as cur:
        cur.execute(sql)
        linhas = cur.fetchall()

    if args.somente_falhas:
        linhas = [linha for linha in linhas if linha[3] != "ok"]

    if not linhas:
        print("todas as checagens passaram")
        return 0

    largura = max(len(str(linha[0])) for linha in linhas)
    print(f"{'verificacao'.ljust(largura)}  {'valor':>14}  {'esperado':<24}  status")
    print(f"{'-' * largura}  {'-' * 14}  {'-' * 24}  ------")
    for verificacao, valor, esperado, status in linhas:
        print(f"{verificacao.ljust(largura)}  {str(valor):>14}  {esperado:<24}  {status}")

    falhas = sum(1 for linha in linhas if linha[3] != "ok")
    print(f"\n{len(linhas)} checagens, {falhas} falha(s)")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
