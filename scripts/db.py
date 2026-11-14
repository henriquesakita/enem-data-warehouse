"""Conexao e utilitarios comuns aos scripts do projeto."""

from __future__ import annotations

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg import Connection

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def data_dir() -> Path:
    """Diretorio de dados, resolvido a partir da raiz do projeto."""
    raw = os.getenv("DATA_DIR", "./data")
    path = Path(raw)
    return path if path.is_absolute() else (ROOT / path).resolve()


def conninfo() -> dict:
    return {
        "host": os.getenv("PGHOST", "localhost"),
        "port": int(os.getenv("PGPORT", "5432")),
        "user": os.getenv("PGUSER", "postgres"),
        "password": os.getenv("PGPASSWORD", "postgres"),
        "dbname": os.getenv("PGDATABASE", "enem"),
    }


def connect(autocommit: bool = True) -> Connection:
    return psycopg.connect(**conninfo(), autocommit=autocommit)


def run_sql_file(conn: Connection, path: Path) -> None:
    sql = Path(path).read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(sql)


def sql_files(*names: str) -> list[Path]:
    return [ROOT / "sql" / name for name in names]
