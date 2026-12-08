"""Leitor do catálogo PDF da Elétrica Aricanduva (texto posicional, colunas por página)."""
import re
from collections import defaultdict
from collections.abc import Iterable, Iterator

import pdfplumber

from alteratac.leitores import ErroDeFormato, ItemTabela, _nome

_PRECO = re.compile(r"^\d{1,3}(?:\.\d{3})+$")
_CODIGO = re.compile(r"\d{5}")
_SO_DIGITOS_E_PONTOS = re.compile(r"[\d.]+")
_UNIDADE = re.compile(r"[A-ZÇ()0-9]{1,6}")

_JUNTAR_COLUNAS_ATE = 50  # inícios de coluna mais próximos que isto são a mesma coluna
_ALTURA_MAX = 800
_FOLGA_CABECALHO = 5
_MESMA_LINHA = 2
_REL_MAX_CODIGO = 8
_REL_MIN_PRECO = 130
_REL_FAIXA_UNIDADE = (118, 132)


def _e_cabecalho_de_coluna(palavra: dict) -> bool:
    return (palavra["text"] == "C" and "Burbank" in palavra["fontname"]
            and abs(palavra["size"] - 9) < 0.5)


def _inicios_de_coluna(palavras: list[dict]) -> list[int]:
    inicios = sorted({round(p["x0"]) - 4 for p in palavras if _e_cabecalho_de_coluna(p)})
    colunas: list[int] = []
    for inicio in inicios:
        if not colunas or inicio - colunas[-1] > _JUNTAR_COLUNAS_ATE:
            colunas.append(inicio)
    return colunas


def _palavras_por_coluna(palavras: list[dict], colunas: list[int], topo_cabecalho: float):
    """Agrupa (posição relativa à coluna, palavra) por coluna, só texto de corpo."""
    por_coluna = defaultdict(list)
    for p in palavras:
        if p["top"] <= topo_cabecalho + _FOLGA_CABECALHO or p["top"] > _ALTURA_MAX:
            continue
        if "Futura" not in p["fontname"] and "Helvetica" not in p["fontname"]:
            continue
        candidatas = [i for i, inicio in enumerate(colunas) if inicio <= p["x0"] + 2]
        if candidatas:
            coluna = max(candidatas)
            por_coluna[coluna].append((p["x0"] - colunas[coluna], p))
    return por_coluna


def _linhas(palavras_da_coluna: list[tuple[float, dict]]) -> list[list[tuple[float, dict]]]:
    ordenadas = sorted(palavras_da_coluna, key=lambda rp: (round(rp[1]["top"]), rp[1]["x0"]))
    linhas: list[list[tuple[float, dict]]] = []
    for rp in ordenadas:
        if linhas and abs(linhas[-1][0][1]["top"] - rp[1]["top"]) < _MESMA_LINHA:
            linhas[-1].append(rp)
        else:
            linhas.append([rp])
    for linha in linhas:
        linha.sort(key=lambda rp: rp[1]["x0"])
    return linhas


def _separar_colados(texto: str) -> list[str]:
    """'1.417.3691.332.327' -> ['1.417.369', '1.332.327']."""
    for i in range(1, len(texto)):
        a, b = texto[:i], texto[i:]
        if _PRECO.match(a) and _PRECO.match(b):
            return [a, b]
    return [texto]


def _numero(texto: str) -> float:
    """'1.417.369' -> 1417.369 (o último ponto é o decimal)."""
    partes = texto.split(".")
    return float("".join(partes[:-1]) + "." + partes[-1])


def _e_inicio_de_item(rel: float, palavra: dict) -> bool:
    return bool(_CODIGO.fullmatch(palavra["text"])) and rel < _REL_MAX_CODIGO


def _classificar(linha_futura: list[tuple[float, dict]]):
    """Devolve (inicia_item, codigo, descricao, unidade, precos) de uma linha de texto Futura."""
    primeira = linha_futura[0] if linha_futura else None
    inicia = primeira is not None and _e_inicio_de_item(*primeira)
    codigo = primeira[1]["text"] if inicia else ""
    descricao: list[str] = []
    unidade = ""
    precos: list[str] = []
    for posicao, (rel, p) in enumerate(linha_futura):
        texto = p["text"]
        if inicia and posicao == 0:
            continue
        if rel >= _REL_MIN_PRECO and _SO_DIGITOS_E_PONTOS.fullmatch(texto):
            precos += _separar_colados(texto)
        elif (_REL_FAIXA_UNIDADE[0] <= rel < _REL_FAIXA_UNIDADE[1]
              and _UNIDADE.fullmatch(texto) and not unidade):
            unidade = texto
        else:
            descricao.append(texto)
    return inicia, codigo, " ".join(descricao), unidade, precos


def _aplicar_precos(item: ItemTabela, precos: list[str]) -> None:
    validos = [_numero(t) for t in precos if _PRECO.match(t)]
    if validos:
        item.preco = validos[0]
        item.promo = validos[1] if len(validos) > 1 else None


def itens_das_paginas(paginas: Iterable[tuple[float, list[dict]]]) -> list[ItemTabela]:
    itens: list[ItemTabela] = []
    secao = ""
    for largura, palavras in paginas:
        dentro = [p for p in palavras if p["x0"] >= 0 and p["x1"] <= largura]
        colunas = _inicios_de_coluna(dentro)
        if not colunas:
            continue
        topo_cabecalho = min(p["top"] for p in dentro if _e_cabecalho_de_coluna(p))
        por_coluna = _palavras_por_coluna(dentro, colunas, topo_cabecalho)
        for coluna in sorted(por_coluna):
            atual: ItemTabela | None = None
            tem_preco = False
            for linha in _linhas(por_coluna[coluna]):
                if all("Helvetica" in p["fontname"] for _, p in linha):
                    secao = " ".join(p["text"] for _, p in linha)
                    atual = None
                    continue
                futura = [rp for rp in linha if "Futura" in rp[1]["fontname"]]
                inicia, codigo, descricao, unidade, precos = _classificar(futura)
                if inicia:
                    atual = ItemTabela(codigo, descricao, unidade, 0.0, secao=secao)
                    itens.append(atual)
                    tem_preco = False
                elif atual is None:
                    continue
                else:
                    if descricao and not tem_preco:
                        atual.descricao += " " + descricao
                    if unidade and not atual.unidade:
                        atual.unidade = unidade
                if precos and not tem_preco:
                    _aplicar_precos(atual, precos)
                    tem_preco = any(_PRECO.match(t) for t in precos)
    return itens


def _paginas_do_pdf(caminho) -> Iterator[tuple[float, list[dict]]]:
    with pdfplumber.open(caminho) as pdf:
        for pagina in pdf.pages:
            palavras = pagina.extract_words(x_tolerance=1.5, extra_attrs=["size", "fontname"])
            largura = pagina.width
            pagina.close()  # sem isso o pdfplumber mantém o layout de todas as páginas em memória
            yield largura, palavras


def ler_catalogo_aricanduva(caminho) -> dict[str, ItemTabela]:
    erro = ErroDeFormato(f"{_nome(caminho)}: não parece o catálogo da Elétrica Aricanduva.")
    try:
        itens = itens_das_paginas(_paginas_do_pdf(caminho))
    except (OSError, MemoryError):
        raise  # o app já explica problemas de arquivo; memória não é "formato"
    except Exception as exc:
        raise erro from exc
    if not itens:
        raise erro
    por_codigo: dict[str, ItemTabela] = {}
    for item in itens:
        por_codigo.setdefault(item.codigo, item)
    return por_codigo
