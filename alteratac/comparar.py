"""Comparação por código: custo atual da FIC x preço da tabela do fornecedor."""
import re
from dataclasses import dataclass

from alteratac.leitores import ItemCompra, ItemTabela

LIMITE_IGUAL = 0.05  # |dif| abaixo disso (em %) é considerado igual
LIMITE_CONFERIR = 100.0  # |dif| acima disso (em %) pede conferência


@dataclass
class Linha:
    cod_interno: str
    nome_fic: str
    nro: str
    custo: float
    origem_custo: str
    item: ItemTabela | None
    fator: float
    valor_novo: float | None
    dif: float | None
    motivo: str


@dataclass
class Resultado:
    divergentes: list[Linha]
    iguais: list[Linha]
    conferir: list[Linha]
    sem_preco: list[Linha]
    total: int


def fatores_embalagem(desc_fic: str, un_fic: str, item: ItemTabela) -> set[float]:
    """Quantas unidades da FIC cabem na embalagem do fornecedor (candidatos)."""
    fatores: set[float] = {1}
    desc = item.descricao
    if item.unidade in ("CE", "CNT"):
        fatores.add(100)
    elif item.unidade == "MIL":
        fatores.add(1000)
    for m in re.finditer(r"C/\s?(\d{1,4})(?!\d)", desc):
        if int(m.group(1)) > 0:
            fatores.add(int(m.group(1)))
    for m in re.finditer(r"(\d{1,4})\s?P[CÇ]S\b", desc):
        if int(m.group(1)) > 0:
            fatores.add(int(m.group(1)))
    if un_fic == "MT":
        # "2.500M" etc. são rejeitados pelo lookbehind abaixo, mas ainda indicam metragem
        tem_metragem = bool(re.search(r"(?<![\d,.])\d{1,3}(?:\.\d{3})+\s?M(?:TS?|ETROS)?\b", desc))
        for m in re.finditer(r"(?<![\d,.])(\d{2,4})\s?M(?:TS?|ETROS)?\b", desc):
            if int(m.group(1)) > 0:
                fatores.add(int(m.group(1)))
                tem_metragem = True
        if item.unidade == "RL" and not tem_metragem:
            fatores.add(100)  # rolo padrão, só quando a descrição não traz metragem
    m = re.search(r"PCTE?\s?(\d{1,4})", desc_fic) or \
        re.search(r"(?:\bC/?)\s?(\d{1,4})\s*$", desc_fic.strip())
    if m and int(m.group(1)) > 1:
        n = int(m.group(1))
        fatores = fatores | {f / n for f in fatores}
    return fatores


def _sem_preco(base: dict, item, motivo: str) -> Linha:
    return Linha(**base, item=item, fator=1, valor_novo=None, dif=None, motivo=motivo)


def comparar(compras: list[ItemCompra], tabela: dict[str, ItemTabela],
             sistema: dict[str, float] | None) -> Resultado:
    divergentes: list[Linha] = []
    iguais: list[Linha] = []
    conferir: list[Linha] = []
    sem_preco: list[Linha] = []
    for c in compras:
        nro = c.nro.strip().zfill(5) if c.nro.strip() else ""
        if sistema is not None and c.cod_interno in sistema:
            custo, origem = sistema[c.cod_interno], "sistema"
        else:
            custo, origem = c.custo, "planilha de compras"
        base = dict(cod_interno=c.cod_interno, nome_fic=c.descricao, nro=nro,
                    custo=custo, origem_custo=origem)
        item = tabela.get(nro) if nro else None
        if not nro:
            sem_preco.append(_sem_preco(base, None, "sem código do fornecedor"))
            continue
        if item is None:
            sem_preco.append(_sem_preco(base, None, "código não está na tabela"))
            continue
        if custo <= 0:
            sem_preco.append(_sem_preco(base, item, "custo atual zero ou vazio"))
            continue
        if item.preco <= 0:
            sem_preco.append(_sem_preco(base, item, "preço zero na tabela"))
            continue
        fator = min(fatores_embalagem(c.descricao, c.unidade, item),
                    key=lambda k: abs(item.preco / k - custo))
        novo = item.preco / fator
        dif = (novo - custo) / custo * 100
        linha = Linha(**base, item=item, fator=fator, valor_novo=novo, dif=dif, motivo="")
        if abs(dif) > LIMITE_CONFERIR:
            conferir.append(linha)
        elif abs(dif) < LIMITE_IGUAL:
            iguais.append(linha)
        else:
            divergentes.append(linha)
    divergentes.sort(key=lambda l: -l.dif)
    return Resultado(divergentes, iguais, conferir, sem_preco, len(compras))
