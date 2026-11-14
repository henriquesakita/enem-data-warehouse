"""Gera amostras pequenas dos microdados para versionar no repositório.

Uso:
    python scripts/sample.py
    python scripts/sample.py --linhas 500

As amostras preservam o layout e os tipos do arquivo original, mas não
copiam identificadores nem respostas individuais: NU_INSCRICAO,
NU_SEQUENCIAL e as marcações TX_RESPOSTAS/TX_GABARITO são substituídos
por valores sintéticos. O restante vem dos microdados públicos do Inep.
Elas servem para documentar o layout e para o teste de fumaça do CI, não
para análise.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import sys

from db import ROOT, data_dir
from load import ANOS, anos_disponiveis, localizar_fonte

COLUNAS_ID = {
    "NU_INSCRICAO": 12,
    "NU_SEQUENCIAL": 6,
}

COLUNAS_RESPOSTA = (
    "TX_RESPOSTAS_CN",
    "TX_RESPOSTAS_CH",
    "TX_RESPOSTAS_LC",
    "TX_RESPOSTAS_MT",
    "TX_GABARITO_CN",
    "TX_GABARITO_CH",
    "TX_GABARITO_LC",
    "TX_GABARITO_MT",
)

LETRAS = "ABCDE"


def id_sintetico(coluna: str, ano: int, indice: int) -> str:
    """Gera um identificador no mesmo formato do original, mas fictício."""
    largura = COLUNAS_ID[coluna]
    prefixo = "999" if coluna == "NU_INSCRICAO" else "9"
    resto = largura - len(prefixo) - 2
    sequencia = indice % (10**resto)
    return f"{prefixo}{ano % 100:02d}{sequencia:0{resto}d}"


def resposta_sintetica(valor: str, semente: int) -> str:
    """Troca as alternativas mantendo o tamanho e os marcadores * e ."""
    saida: list[str] = []
    for posicao, caractere in enumerate(valor):
        if caractere in LETRAS:
            resumo = hashlib.blake2s(
                f"{semente}:{posicao}".encode(), digest_size=1
            ).digest()
            saida.append(LETRAS[resumo[0] % len(LETRAS)])
        else:
            saida.append(caractere)
    return "".join(saida)


def anonimizar(
    linha: list[str], cabecalho: list[str], indice: int, ano: int
) -> list[str]:
    """Substitui identificadores e respostas de uma linha do CSV."""
    valores = list(linha)
    posicoes = {nome.strip().lstrip("\ufeff").upper(): i for i, nome in enumerate(cabecalho)}

    for coluna in COLUNAS_ID:
        posicao = posicoes.get(coluna)
        if posicao is not None and posicao < len(valores) and valores[posicao]:
            valores[posicao] = id_sintetico(coluna, ano, indice)

    for coluna in COLUNAS_RESPOSTA:
        posicao = posicoes.get(coluna)
        if posicao is not None and posicao < len(valores) and valores[posicao]:
            semente = ano * 100000 + indice * 10 + posicao
            valores[posicao] = resposta_sintetica(valores[posicao], semente)

    return valores


def gerar(ano: int, kind: str, pattern: str, linhas: int) -> str:
    fonte = localizar_fonte(ano, kind, pattern)
    destino = data_dir() / "sample" / f"{ano}_{kind}.csv"
    destino.parent.mkdir(parents=True, exist_ok=True)

    with fonte.open_binary() as origem:
        texto = io.TextIOWrapper(origem, encoding=fonte.encoding, newline="")
        leitor = csv.reader(texto, delimiter=";")
        cabecalho = next(leitor)
        cabecalho[0] = cabecalho[0].lstrip("\ufeff")
        corpo = []
        for indice, linha in enumerate(leitor, start=1):
            if len(corpo) >= linhas:
                break
            corpo.append(anonimizar(linha, cabecalho, indice, ano))

    with destino.open("w", encoding="utf-8", newline="") as saida:
        escritor = csv.writer(saida, delimiter=";", lineterminator="\n")
        escritor.writerow(cabecalho)
        escritor.writerows(corpo)

    try:
        exibicao = destino.relative_to(ROOT)
    except ValueError:
        exibicao = destino
    return f"{exibicao} ({len(corpo)} linhas)"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--linhas", type=int, default=200, help="linhas por arquivo")
    args = parser.parse_args()

    if not (data_dir() / "raw").exists():
        print("data/raw nao existe; baixe os microdados primeiro")
        return 1

    anos = anos_disponiveis()
    if not anos:
        print("nenhum ano com dados em data/raw")
        return 1

    for ano in anos:
        for kind, pattern in ANOS[ano]["arquivos"]:
            try:
                print(gerar(ano, kind, pattern, args.linhas))
            except FileNotFoundError as exc:
                print(f"{ano} {kind}: {exc}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
