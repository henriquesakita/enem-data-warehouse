"""Cria o schema, os dados de referencia, as views e os indices.

Uso:
    python scripts/setup.py
    python scripts/setup.py --drop          # recria o schema do zero (apaga dados)
    python scripts/setup.py --sem-indices   # deixa os indices para o fim da carga
"""

from __future__ import annotations

import argparse
import sys

from db import connect, run_sql_file, sql_files


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--drop",
        action="store_true",
        help="apaga os schemas enem e stg antes de recriar (destrutivo)",
    )
    parser.add_argument(
        "--sem-indices",
        action="store_true",
        help="nao cria os indices secundarios (use com load.py --otimizar)",
    )
    args = parser.parse_args()

    arquivos = ["00_schema.sql", "01_reference.sql", "02_views.sql"]
    if not args.sem_indices:
        arquivos.insert(2, "03_indexes.sql")

    with connect() as conn:
        if args.drop:
            with conn.cursor() as cur:
                cur.execute("DROP SCHEMA IF EXISTS enem CASCADE")
                cur.execute("DROP SCHEMA IF EXISTS stg CASCADE")
            print("schemas enem e stg removidos")

        for nome in arquivos:
            path = sql_files(nome)[0]
            print(f"executando {path.name}")
            run_sql_file(conn, path)

        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM enem.dim_tempo")
            anos = cur.fetchone()[0]
            cur.execute("SELECT count(*) FROM enem.ref_uf")
            ufs = cur.fetchone()[0]

    print(f"pronto: {anos} anos em dim_tempo, {ufs} UFs em ref_uf")
    return 0


if __name__ == "__main__":
    sys.exit(main())
