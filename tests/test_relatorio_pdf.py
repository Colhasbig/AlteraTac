from pypdf import PdfReader

from alteratac.comparar import Linha, Resultado
from alteratac.leitores import ItemTabela
from alteratac.relatorio_pdf import br, gerar_pdf

ARQ = {"tabela": "/x/tabela_05-12.xlsx", "compras": "/x/compras.csv", "sistema": "/x/sistema.csv"}


def linha(cod="1", nome="PRODUTO FIC", custo=10.0, preco=11.0, fator=1, desc="FORNECEDOR XYZ",
          un="UN", origem="sistema"):
    novo = preco / fator
    return Linha(cod_interno=cod, nome_fic=nome, nro="00001", custo=custo, origem_custo=origem,
                 item=ItemTabela("00001", desc, un, preco), fator=fator, valor_novo=novo,
                 dif=(novo - custo) / custo * 100, motivo="")


def sem(cod="9", nome="SEM PRECO", nro="", motivo="sem código do fornecedor"):
    return Linha(cod_interno=cod, nome_fic=nome, nro=nro, custo=1.5, origem_custo="sistema",
                 item=None, fator=1, valor_novo=None, dif=None, motivo=motivo)


def texto(tmp_path, resultado, arquivos=ARQ):
    p = gerar_pdf(resultado, "05/12/2026", arquivos, tmp_path / "r.pdf")
    return "\n".join(pg.extract_text() for pg in PdfReader(p).pages)


def texto_forn(tmp_path, resultado, fornecedor, arquivos=ARQ):
    p = gerar_pdf(resultado, "05/12/2026", arquivos, tmp_path / "r.pdf", fornecedor)
    return "\n".join(pg.extract_text() for pg in PdfReader(p).pages)


def test_br():
    assert br(1234.5) == "1.234,50"
    assert br(0.1234, 3) == "0,123"


def test_pdf_contem(tmp_path):
    r = Resultado([linha()], [], [], [sem()], 2)
    t = texto(tmp_path, r)
    for s in ("Divergência de custo", "05/12/2026", "+10,0%", "FORNECEDOR XYZ",
              "Sem preço na tabela", "tabela_05-12.xlsx", "Sistema: sistema.csv"):
        assert s in t


def test_fator_mostrado(tmp_path):
    t = texto(tmp_path, Resultado([linha(fator=100, preco=12.0, custo=0.113)], [], [], [], 1))
    assert "÷ 100" in t


def test_escapa_xml(tmp_path):
    r = Resultado([linha(desc="CABO 06/67 <BC> MEGA  &", nome="A & B <x>")], [], [],
                  [sem(nome="SEM & <PRECO>")], 2)
    t = texto(tmp_path, r)
    assert "CABO 06/67 <BC> MEGA &" in t.replace("  ", " ")
    assert "SEM & <PRECO>" in t


def test_vazio_e_so_quedas_sem_sistema(tmp_path):
    arq = {"tabela": "t.xlsx", "compras": "c.csv", "sistema": None}
    t = texto(tmp_path, Resultado([], [], [], [], 0), arq)
    assert "Maior aumento" not in t and "Sistema:" not in t
    t = texto(tmp_path, Resultado([linha(preco=9.0)], [], [], [], 1), {"tabela": "t", "compras": "c"})
    assert "Maior queda: -10,0%" in t
    t = texto(tmp_path, Resultado([linha(preco=11.0)], [], [], [], 1))
    assert "Maior aumento" in t


def test_conferir_e_idempotente(tmp_path):
    r = Resultado([], [], [linha(preco=500.0)], [], 1)
    assert "Conferir embalagem (1)" in texto(tmp_path, r)
    assert "Conferir embalagem (1)" in texto(tmp_path, r)


def test_custo_da_planilha(tmp_path):
    r = Resultado([linha(cod="777", origem="planilha de compras")], [], [], [], 1)
    assert "planilha de compras" in texto(tmp_path, r)


def test_nota_custo_planilha_so_com_sistema(tmp_path):
    r = Resultado([linha(cod="777", origem="planilha de compras")], [], [], [], 1)
    t = " ".join(texto(tmp_path, r).split())
    assert "por não constar na exportação do sistema: 777" in t
    assert "exportação do sistema não informada" not in t


def test_nota_sem_arquivo_sistema(tmp_path):
    r = Resultado([linha(cod="777", origem="planilha de compras")], [], [], [], 1)
    t = " ".join(texto(tmp_path, r, {"tabela": "t", "compras": "c"}).split())
    assert "por não constar na exportação do sistema" not in t
    assert "Custo atual tirado da planilha de compras (exportação do sistema não informada)." in t


def test_sem_preco_custo_pequeno_3_casas(tmp_path):
    x = sem()
    x.custo = 0.113
    t = texto(tmp_path, Resultado([], [], [], [x], 1))
    assert "0,113" in t
    assert "veja o motivo de cada um" in " ".join(t.split())


def test_fornecedor_no_titulo_e_rodape(tmp_path):
    t = texto_forn(tmp_path, Resultado([linha()], [], [], [], 1), "Elétrica Aricanduva")
    assert "Divergência de custo — Elétrica Aricanduva" in t
    assert "FIC x Elétrica Aricanduva" in t
    assert "Casa do Lojista" not in t
    assert "Catálogo: tabela_05-12.xlsx" in t
    assert "Produto (catálogo Elétrica Aricanduva)" in " ".join(t.split())


def test_padrao_continua_casa_do_lojista(tmp_path):
    t = texto(tmp_path, Resultado([linha()], [], [], [], 1))
    assert "Divergência de custo — Casa do Lojista" in t
    assert "Tabela: tabela_05-12.xlsx" in t
    assert "Produto (tabela Casa do Lojista)" in " ".join(t.split())
    assert "preço normal" not in " ".join(t.split())


def test_secao_e_promo(tmp_path):
    l = linha(preco=394.206, fator=100, custo=3.71)
    l.item.secao, l.item.promo = "ABRACADEIRA D", 370.554
    t = " ".join(texto_forn(tmp_path, Resultado([l], [], [], [], 1), "Elétrica Aricanduva").split())
    assert "ABRACADEIRA D" in t and "promo à vista 3,71" in t
    assert "preço normal" in t


def test_nota_zeros_e_rolo(tmp_path):
    t = " ".join(texto(tmp_path, Resultado([linha()], [], [], [], 1)).split())
    assert "047016 = 47016" in t and "100 m" in t


def test_sem_preco_com_item_none_e_fornecedor(tmp_path):
    t = " ".join(texto_forn(tmp_path, Resultado([], [], [], [sem()], 1), "Elétrica Aricanduva").split())
    assert "compra da Elétrica Aricanduva" in t
