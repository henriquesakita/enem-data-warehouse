"""Mede o custo das consultas analíticas com EXPLAIN (ANALYZE, BUFFERS).

Uso:
    python scripts/benchmark.py
    python scripts/benchmark.py --repetir 5
    python scripts/benchmark.py --arquivo queries/03_renda_e_desempenho.sql

A primeira execução de cada consulta serve de aquecimento e é descartada.
O resultado vai para benchmarks/results.json e benchmarks/RESULTS.md.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

from db import ROOT, connect


def resumir_plano(plano: dict) -> dict:
    nos: list[dict] = []

    def visitar(no: dict) -> None:
        nos.append(no)
        for filho in no.get("Plans", []):
            visitar(filho)

    visitar(plano["Plan"])
    relacoes = sorted({no["Relation Name"] for no in nos if "Relation Name" in no})
    buffers = sum(no.get("Shared Hit Blocks", 0) + no.get("Shared Read Blocks", 0) for no in nos)
    return {
        "relacoes": relacoes,
        "buffers": buffers,
        "nos": len(nos),
        "linhas_retornadas": plano["Plan"].get("Actual Rows", 0),
    }


def medir(conn, sql: str, repeticoes: int) -> dict:
    consulta = sql.strip().rstrip(";")
    tempos: list[float] = []
    plano: dict | None = None

    with conn.cursor() as cur:
        cur.execute("SET work_mem = '256MB'")
        for i in range(repeticoes + 1):
            cur.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + consulta)
            plano = cur.fetchone()[0][0]
            if i > 0:
                tempos.append(plano["Execution Time"])

    assert plano is not None
    resumo = resumir_plano(plano)
    return {
        "planejamento_ms": round(plano["Planning Time"], 2),
        "execucao_mediana_ms": round(statistics.median(tempos), 2),
        "execucao_minima_ms": round(min(tempos), 2),
        "execucao_maxima_ms": round(max(tempos), 2),
        **resumo,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repetir", type=int, default=3, help="execuções medidas por consulta")
    parser.add_argument("--arquivo", type=Path, help="roda apenas um arquivo .sql")
    args = parser.parse_args()

    arquivos = [args.arquivo] if args.arquivo else sorted((ROOT / "queries").glob("*.sql"))
    if not arquivos:
        print("nenhuma consulta encontrada em queries/")
        return 1

    resultados = []
    with connect() as conn:
        for caminho in arquivos:
            sql = caminho.read_text(encoding="utf-8")
            medidas = medir(conn, sql, args.repetir)
            resultados.append({"consulta": caminho.name, **medidas})
            print(
                f"{caminho.name:<38} "
                f"{medidas['execucao_mediana_ms']:>9.2f} ms  "
                f"{medidas['linhas_retornadas']:>7} linhas  "
                f"{medidas['buffers']:>8} buffers"
            )

    destino = ROOT / "benchmarks"
    destino.mkdir(exist_ok=True)
    (destino / "results.json").write_text(
        json.dumps(resultados, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    linhas = [
        "| consulta | linhas | planejamento (ms) | execução mediana (ms) | buffers |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for item in resultados:
        linhas.append(
            f"| `{item['consulta']}` | {item['linhas_retornadas']} | "
            f"{item['planejamento_ms']:.2f} | {item['execucao_mediana_ms']:.2f} | "
            f"{item['buffers']} |"
        )
    (destino / "RESULTS.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")

    print(f"\nresultados salvos em {destino / 'results.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
