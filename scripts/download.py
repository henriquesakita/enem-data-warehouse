"""Baixa os microdados do ENEM do site do Inep.

O zip de 2025 usa compressao Deflate64 no arquivo RESULTADOS. O zipfile do
Python nao le esse metodo, por isso a extracao usa o 7-Zip portatil
(.tools/7zip/7za.exe) quando ele existe.

Uso:
    python scripts/download.py --ano 2025
    python scripts/download.py --anos 2019 2023 2024 --extract
    python scripts/download.py --todos
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import zipfile
from pathlib import Path

import requests
from db import ROOT, data_dir
from tqdm import tqdm

URL = "https://download.inep.gov.br/microdados/microdados_enem_{ano}.zip"
SETE_ZIP = ROOT / ".tools" / "7zip" / "7za.exe"


def zip_valido(caminho: Path) -> bool:
    """Confere se o zip abre e se o diretorio central esta legivel."""
    try:
        with zipfile.ZipFile(caminho) as zf:
            return bool(zf.namelist())
    except (zipfile.BadZipFile, OSError):
        return False


def baixar(ano: int, forcar: bool = False) -> Path:
    url = URL.format(ano=ano)
    destino = data_dir() / "raw" / str(ano) / f"microdados_enem_{ano}.zip"
    destino.parent.mkdir(parents=True, exist_ok=True)

    with requests.Session() as sessao:
        cabecalho = sessao.head(url, allow_redirects=True, timeout=60)
        cabecalho.raise_for_status()
        total = int(cabecalho.headers["Content-Length"])

        if destino.exists() and not forcar:
            tamanho = destino.stat().st_size
            if tamanho == total and zip_valido(destino):
                print(f"{ano}: ja baixado e integro ({total / 1e6:.0f} MB)")
                return destino
            if tamanho >= total:
                # Arquivo do tamanho esperado mas invalido nao pode ser retomado:
                # um Range a partir do fim devolveria 416. Recomeca do zero.
                print(f"{ano}: arquivo local invalido, baixando de novo")
                destino.unlink()

        inicio = destino.stat().st_size if destino.exists() and not forcar else 0
        headers = {"Range": f"bytes={inicio}-"} if inicio else {}

        with sessao.get(url, headers=headers, stream=True, timeout=120) as resposta:
            resposta.raise_for_status()
            modo = "ab" if inicio and resposta.status_code == 206 else "wb"
            if modo == "wb":
                inicio = 0
            with (
                destino.open(modo) as arquivo,
                tqdm(
                    total=total,
                    initial=inicio,
                    unit="B",
                    unit_scale=True,
                    desc=f"ENEM {ano}",
                ) as barra,
            ):
                for bloco in resposta.iter_content(chunk_size=4 * 1024 * 1024):
                    if bloco:
                        arquivo.write(bloco)
                        barra.update(len(bloco))

    if destino.stat().st_size != total:
        raise RuntimeError(f"{ano}: tamanho final {destino.stat().st_size} difere de {total}")
    if not zip_valido(destino):
        destino.unlink()
        raise RuntimeError(f"{ano}: zip invalido, baixe novamente com --force")
    return destino


def extrair(zip_path: Path) -> None:
    destino = zip_path.parent
    if SETE_ZIP.exists():
        print(f"extraindo {zip_path.name} com 7-Zip")
        subprocess.run(
            [str(SETE_ZIP), "x", str(zip_path), "*.csv", f"-o{destino}", "-y", "-r"],
            check=True,
            capture_output=True,
        )
        return

    print(f"extraindo {zip_path.name} com zipfile")
    with zipfile.ZipFile(zip_path) as zf:
        for membro in zf.namelist():
            if "DADOS/" in membro and membro.lower().endswith(".csv"):
                zf.extract(membro, destino)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ano", type=int, help="ano unico")
    parser.add_argument("--anos", type=int, nargs="+", help="lista de anos")
    parser.add_argument("--todos", action="store_true", help="todos os anos de 2015 a 2025")
    parser.add_argument("--extract", action="store_true", help="extrai os CSVs depois do download")
    parser.add_argument("--force", action="store_true", help="baixa de novo mesmo se ja existir")
    args = parser.parse_args()

    anos = (
        list(range(2015, 2026)) if args.todos else (args.anos or ([args.ano] if args.ano else []))
    )
    if not anos:
        parser.error("informe --ano, --anos ou --todos")

    for ano in sorted(set(anos)):
        caminho = baixar(ano, forcar=args.force)
        if args.extract:
            extrair(caminho)

    return 0


if __name__ == "__main__":
    sys.exit(main())
