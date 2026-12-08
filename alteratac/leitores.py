"""Leitores dos arquivos de entrada: tabela CL (.xlsx), compras e sistema (.csv)."""
import csv
import io
import re
from dataclasses import dataclass
from pathlib import Path

from openpyxl import load_workbook


class ErroDeFormato(Exception):
    """Arquivo de entrada fora do formato esperado (mensagem em português)."""


@dataclass
class ItemTabela:
    codigo: str
    descricao: str
    unidade: str
    preco: float
    secao: str = ""
    promo: float | None = None


@dataclass
class ItemCompra:
    cod_interno: str
    unidade: str
    descricao: str
    custo: float
    nro: str


def _nome(caminho) -> str:
    return Path(caminho).name


def _numero_br(texto: str, caminho, coluna: str) -> float:
    if not texto.strip():
        return 0.0
    try:
        return float(texto.strip().replace(".", "").replace(",", "."))
    except ValueError:
        raise ErroDeFormato(
            f"{_nome(caminho)}: valor inválido '{texto}' na coluna {coluna}."
        ) from None


def ler_tabela_cl(caminho) -> dict[str, ItemTabela]:
    try:
        wb = load_workbook(caminho, read_only=True, data_only=True)
    except Exception as exc:
        raise ErroDeFormato(f"{_nome(caminho)}: não foi possível abrir a planilha ({exc}).") from exc
    itens: dict[str, ItemTabela] = {}
    try:
        for (valor,) in wb.active.iter_rows(min_col=1, max_col=1, values_only=True):
            if valor is None:
                continue
            linha = str(valor)
            if len(linha.strip()) < 49:
                continue
            codigo = linha[0:5].strip()
            if not codigo:
                continue
            texto_preco = linha[49:68].strip()
            try:
                preco = float(texto_preco)
            except ValueError:
                raise ErroDeFormato(
                    f"{_nome(caminho)}: preço inválido '{texto_preco}' na linha do código {codigo}."
                ) from None
            itens[codigo] = ItemTabela(
                codigo=codigo,
                descricao=re.sub(r"\s+", " ", linha[6:42]).strip(),
                unidade=linha[46:49].strip(),
                preco=preco,
            )
    finally:
        wb.close()
    if not itens:
        raise ErroDeFormato(f"{_nome(caminho)}: nenhuma linha válida encontrada na tabela.")
    return itens


def _ler_csv(caminho, obrigatorias: list[str]) -> list[dict]:
    dados = Path(caminho).read_bytes()
    try:
        texto = dados.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = dados.decode("cp1252", errors="replace")
    leitor = csv.DictReader(io.StringIO(texto, newline=""), delimiter=";")
    cabecalho = [c.strip() for c in (leitor.fieldnames or [])]
    faltando = [c for c in obrigatorias if c not in cabecalho]
    if faltando:
        raise ErroDeFormato(
            f"{_nome(caminho)}: coluna(s) não encontrada(s): {', '.join(faltando)}."
        )
    leitor.fieldnames = cabecalho
    linhas = []
    for linha in leitor:
        linha.pop(None, None)  # ponto e vírgula final gera campo extra
        if any((v or "").strip() for v in linha.values()):
            linhas.append({k: (v or "").strip() for k, v in linha.items()})
    return linhas


def ler_compras(caminho) -> list[ItemCompra]:
    cols = ["Cód. Interno", "Unidade", "Descrição", "Vl. Custo", "NRO_FABRICANTE"]
    return [
        ItemCompra(
            cod_interno=l["Cód. Interno"],
            unidade=l["Unidade"],
            descricao=l["Descrição"],
            custo=_numero_br(l["Vl. Custo"], caminho, "Vl. Custo"),
            nro=l["NRO_FABRICANTE"].zfill(5) if l["NRO_FABRICANTE"] else "",
        )
        for l in _ler_csv(caminho, cols)
    ]


def ler_sistema(caminho) -> dict[str, float]:
    linhas = _ler_csv(caminho, ["Cód. Produto", "Custo"])
    return {l["Cód. Produto"]: _numero_br(l["Custo"], caminho, "Custo") for l in linhas}
