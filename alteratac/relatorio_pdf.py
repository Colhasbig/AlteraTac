"""Relatório PDF de divergência de custo FIC x fornecedor."""
import importlib.resources
import ntpath
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.fonts import addMapping
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (KeepTogether, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

from alteratac.comparar import Linha, Resultado

AZUL = colors.HexColor("#1F3A5F")
CINZA = colors.HexColor("#6B7280")
LINHA_COR = colors.HexColor("#E5E7EB")
_fontes_registradas = False


def _registrar_fontes() -> None:
    global _fontes_registradas
    if _fontes_registradas:
        return
    pasta = importlib.resources.files("alteratac") / "fontes"
    for nome, arq in (("DV", "DejaVuSansCondensed.ttf"), ("DVB", "DejaVuSansCondensed-Bold.ttf")):
        with importlib.resources.as_file(pasta / arq) as caminho:
            pdfmetrics.registerFont(TTFont(nome, str(caminho)))
    addMapping("DV", 0, 0, "DV")
    addMapping("DV", 1, 0, "DVB")
    _fontes_registradas = True


def br(x: float, casas: int = 2) -> str:
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _fator(k: float) -> str:
    return str(int(k)) if float(k).is_integer() else br(k, 1)


def _e(s: str) -> str:
    return escape(" ".join(s.split()))


def _st(**k) -> ParagraphStyle:
    base = dict(fontName="DV", fontSize=8.5, leading=10.5)
    base.update(k)
    return ParagraphStyle("x", **base)


def _estilos() -> dict[str, ParagraphStyle]:
    branco = colors.white
    return dict(
        tit=_st(fontName="DVB", fontSize=17, leading=21, textColor=AZUL),
        sub=_st(fontSize=9.5, leading=13, textColor=CINZA),
        h=_st(fontName="DVB", fontSize=12, leading=16, textColor=AZUL, spaceBefore=10, spaceAfter=2),
        nota=_st(fontSize=8.5, leading=11, textColor=CINZA, spaceAfter=5),
        cel=_st(), r=_st(alignment=2),
        cab=_st(fontName="DVB", textColor=branco, fontSize=8),
        cabr=_st(fontName="DVB", textColor=branco, fontSize=8, alignment=2),
        box=_st(fontSize=9, leading=12.5, textColor=colors.HexColor("#1E3A5F")),
    )


def _tabela(dados, larguras) -> Table:
    t = Table(dados, colWidths=larguras, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), AZUL), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINHA_COR),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]))
    return t


def _palavra(fornecedor: str) -> str:
    return "catálogo" if fornecedor == "Elétrica Aricanduva" else "tabela"


def _tabela_precos(linhas: list[Linha], data: str, s, fornecedor: str) -> Table:
    cab = [Paragraph(t, st) for t, st in [
        ("Cód. interno", s["cab"]),
        (f"Produto ({_palavra(fornecedor)} {_e(fornecedor)})<br/><font size=7>nome no sistema FIC</font>", s["cab"]),
        ("Data da<br/>alteração", s["cab"]), ("Custo atual<br/>(R$)", s["cabr"]),
        ("Valor novo<br/>(R$)", s["cabr"]), ("Diferença", s["cabr"])]]
    dados = [cab]
    for x in linhas:
        it = x.item
        prod = (f"<b>{_e(it.descricao)}</b>  <font color='#6B7280' size=7>cód. {_e(x.nro)} · "
                f"{_e(it.unidade)}{' · ' + _e(it.secao) if it.secao else ''}</font><br/><font color='#6B7280' size=7.5>{_e(x.nome_fic)}</font>")
        novo = br(x.valor_novo, 3 if x.valor_novo < 1 else 2)
        if x.fator != 1:
            novo += (f"<br/><font color='#6B7280' size=7>{br(it.preco)} ÷ {_fator(x.fator)}</font>")
        if it.promo:
            pv = it.promo / x.fator
            novo += (f"<br/><font color='#6B7280' size=7>promo à vista "
                     f"{br(pv, 3 if pv < 1 else 2)}</font>")
        d = x.dif
        cor = "#B42318" if d > 0 else ("#067647" if d < 0 else "#374151")
        dados.append([
            Paragraph(_e(x.cod_interno), s["cel"]), Paragraph(prod, s["cel"]),
            Paragraph(_e(data), s["cel"]),
            Paragraph(br(x.custo, 3 if x.custo < 1 else 2), s["r"]), Paragraph(novo, s["r"]),
            Paragraph(f"<font color='{cor}'><b>{'+' if d > 0 else ''}{br(d, 1)}%</b></font>", s["r"])])
    return _tabela(dados, [20 * mm, 150 * mm, 22 * mm, 27 * mm, 28 * mm, 26 * mm])


def _nome(arquivos: dict, chave: str) -> str | None:
    v = arquivos.get(chave)
    return ntpath.basename(str(v).replace("/", "\\")) if v else None


def gerar_pdf(resultado: Resultado, data_alteracao: str, arquivos: dict[str, str],
              saida: Path, fornecedor: str = "Casa do Lojista") -> Path:
    _registrar_fontes()
    s = _estilos()
    saida = Path(saida)
    r = resultado
    sobe = [x for x in r.divergentes if x.dif > 0]
    cai = [x for x in r.divergentes if x.dif < 0]
    agora = datetime.now().strftime("%d/%m/%Y %H:%M")

    def rodape(c, doc):
        c.saveState()
        c.setFont("DV", 7.5)
        c.setFillColor(CINZA)
        c.drawString(12 * mm, 8 * mm,
                     f"AlteraTac · Divergência de custo FIC x {fornecedor} · gerado em {agora}")
        c.drawRightString(doc.pagesize[0] - 12 * mm, 8 * mm, f"Página {doc.page}")
        c.restoreState()

    palavra = _palavra(fornecedor)
    partes = [f"{palavra.capitalize()}: {_nome(arquivos, 'tabela')}", f"Compras: {_nome(arquivos, 'compras')}"]
    if _nome(arquivos, "sistema"):
        partes.append(f"Sistema: {_nome(arquivos, 'sistema')}")
    h = [Paragraph(f"Divergência de custo — {_e(fornecedor)}", s["tit"]),
         Paragraph(f"Data da alteração: <b>{_e(data_alteracao)}</b> · {_e(' · '.join(partes))} · "
                   f"{r.total} produtos que a FIC compra da {_e(fornecedor)}", s["sub"]),
         Spacer(1, 5)]
    com_promo = any(x.item and x.item.promo for x in r.divergentes + r.iguais + r.conferir)
    box = Table([[Paragraph(
        'Ligação feita só por código: o <b>código interno</b> identifica o produto no sistema da FIC '
        '(de onde vem o custo atual) e o <b>NRO_FABRICANTE</b> é o código do produto no fornecedor '
        f'({palavra} {_e(fornecedor)}). "Valor novo" é o preço por unidade da FIC: quando o fornecedor vende em '
        'cento (CE), caixa, pacote ou rolo ("C/30", "300MT"), o preço foi dividido pela quantidade, '
        'como mostrado abaixo do valor. Diferença = (valor novo − custo atual) ÷ custo atual. '
        'Zeros à esquerda do NRO_FABRICANTE são ignorados (047016 = 47016). Rolo de cabo sem '
        'metragem na descrição foi considerado de 100 m.'
        + (' O valor novo usa o preço normal; a promoção à vista aparece só como referência.'
           if com_promo else ''),
        s["box"])]], colWidths=[273 * mm])
    box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EEF4FB")),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#9DB7D5")),
        ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    h += [box, Spacer(1, 6)]
    nomes = ["Produtos comprados", "Com preço na tabela", "Custo divergente", "Subiram", "Caíram",
             "Iguais", "Sem preço na tabela", "Conferir embalagem"]
    vals = (r.total, len(r.divergentes) + len(r.iguais) + len(r.conferir), len(r.divergentes),
            len(sobe), len(cai), len(r.iguais), len(r.sem_preco), len(r.conferir))
    res = _tabela([[Paragraph(t, s["cabr"]) for t in nomes],
                   [Paragraph(f"<b>{v}</b>", s["r"]) for v in vals]], [33 * mm] * 8)
    res.hAlign = "LEFT"
    h += [res, Spacer(1, 4)]
    extremos = []
    if sobe:
        extremos.append(f"Maior aumento: <b>+{br(sobe[0].dif, 1)}%</b> ({_e(sobe[0].item.descricao)})")
    if cai:
        rot = "maior queda" if sobe else "Maior queda"
        extremos.append(f"{rot}: <b>{br(cai[-1].dif, 1)}%</b> ({_e(cai[-1].item.descricao)})")
    if extremos:
        h.append(Paragraph(" · ".join(extremos), s["nota"]))
    h.append(KeepTogether([
        Paragraph(f"Produtos com custo divergente ({len(r.divergentes)})", s["h"]),
        Paragraph("Do maior aumento para a maior queda.", s["nota"])]))
    if r.divergentes:
        h.append(_tabela_precos(r.divergentes, data_alteracao, s, fornecedor))
    if r.conferir:
        h.append(KeepTogether([
            Paragraph(f"Conferir embalagem ({len(r.conferir)})", s["h"]),
            Paragraph("Diferença acima de 100% mesmo depois da conversão. Provavelmente o fornecedor "
                      "vende em outra unidade (ex.: quilo) que não dá para converter só pela "
                      "descrição.", s["nota"]),
            _tabela_precos(r.conferir, data_alteracao, s, fornecedor)]))
    h.append(KeepTogether([
        Paragraph(f"Sem preço na tabela ({len(r.sem_preco)})", s["h"]),
        Paragraph(f"Produtos que a FIC compra da {_e(fornecedor)} e que não puderam ser "
                  "comparados — veja o motivo de cada um.", s["nota"])]))
    if r.sem_preco:
        dados = [[Paragraph(t, s["cab"]) for t in
                  ["Cód. interno", "Produto no sistema FIC", "NRO_FABRICANTE", "Custo atual (R$)", "Motivo"]]]
        for x in sorted(r.sem_preco, key=lambda x: x.nome_fic):
            dados.append([Paragraph(_e(x.cod_interno), s["cel"]), Paragraph(_e(x.nome_fic), s["cel"]),
                          Paragraph(_e(x.nro) or "—", s["cel"]), Paragraph(br(x.custo, 3 if x.custo < 1 else 2), s["r"]),
                          Paragraph(_e(x.motivo), s["cel"])])
        h.append(_tabela(dados, [22 * mm, 135 * mm, 30 * mm, 28 * mm, 58 * mm]))
    outros = [x for x in r.divergentes + r.iguais + r.conferir if x.origem_custo != "sistema"]
    if outros and not _nome(arquivos, "sistema"):
        h.append(Paragraph(
            "Custo atual tirado da planilha de compras (exportação do sistema não informada).",
            s["nota"]))
    elif outros:
        h.append(Paragraph(
            "Custo tirado da planilha de compras por não constar na exportação do sistema: "
            + ", ".join(f"{_e(x.cod_interno)} ({_e(x.nome_fic)})" for x in outros) + ".", s["nota"]))
    doc = SimpleDocTemplate(str(saida), pagesize=landscape(A4), leftMargin=12 * mm,
                            rightMargin=12 * mm, topMargin=12 * mm, bottomMargin=14 * mm,
                            title=f"Divergência de custo - FIC x {fornecedor}", author="AlteraTac")
    doc.build(h, onFirstPage=rodape, onLaterPages=rodape)
    return saida
