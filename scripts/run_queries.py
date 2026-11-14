"""Executa todas as consultas de queries/ e salva o resultado em results/.

Uso:
    python scripts/run_queries.py
    python scripts/run_queries.py --consulta queries/03_renda_e_desempenho.sql

Os arquivos saem em CSV (UTF-8 com BOM, separador ponto e virgula) para abrir
direto no Excel em portugues. Eles documentam a saida real das consultas sem
precisar de um banco carregado para conferir.
"""

from __future__ import annotations

import argparse
import csv
import sys
from decimal import Decimal
from pathlib import Path

from db import ROOT, connect


def formatar(valor):
    """Ajusta numeros ao padrao do Excel em portugues.

    O CSV usa ponto e virgula como separador; manter o ponto decimal faria o
    Excel tratar a coluna como texto. Decimal vira 523,4 em vez de 523.4.
    """
    if valor is None:
        return ""
    if isinstance(valor, (Decimal, float)):
        return str(valor).replace(".", ",")
    return valor


def executar(conn, caminho: Path, destino: Path) -> int:
    sql = caminho.read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(sql)
        colunas = [desc[0] for desc in cur.description]
        linhas = cur.fetchall()

    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("w", encoding="utf-8-sig", newline="") as arquivo:
        escritor = csv.writer(arquivo, delimiter=";", lineterminator="\n")
        escritor.writerow(colunas)
        escritor.writerows([formatar(v) for v in linha] for linha in linhas)
    return len(linhas)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--consulta", type=Path, help="roda apenas um arquivo .sql")
    parser.add_argument("--saida", type=Path, default=ROOT / "results", help="pasta de saida")
    args = parser.parse_args()

    arquivos = [args.consulta] if args.consulta else sorted((ROOT / "queries").glob("*.sql"))
    if not arquivos:
        print("nenhuma consulta encontrada em queries/")
        return 1

    with connect() as conn:
        for caminho in arquivos:
            destino = args.saida / f"{caminho.stem}.csv"
            linhas = executar(conn, caminho, destino)
            try:
                exibicao = destino.relative_to(ROOT)
            except ValueError:
                exibicao = destino
            print(f"{caminho.name:<38} {linhas:>7} linhas  ->  {exibicao}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
