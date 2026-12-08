import pytest
from reportlab.pdfgen import canvas

from alteratac import catalogo_aricanduva
from alteratac.catalogo_aricanduva import itens_das_paginas, ler_catalogo_aricanduva
from alteratac.leitores import ErroDeFormato, ItemTabela


def w(text, x0, top, font="Futura-Book", size=8.0):
    return dict(text=text, x0=x0, x1=x0 + 5 * len(text), top=top, size=size, fontname=font)


def cabecalho(x0=24):
    return w("C", x0, 50, "Burbank-Big", 9.0)


def test_item_com_secao_unidade_preco_e_promo():
    pal = [cabecalho(),
           w("ABRACADEIRA", 22, 70, "Helvetica-Condensed-Black"), w("D", 80, 70, "Helvetica-Condensed-Black"),
           w("22415", 21, 80), w("CEBEL", 50, 80), w("B", 80, 80), w("3/4", 90, 80), w("C/100", 105, 80),
           w("PCTE", 140, 80), w("394.206", 152, 80), w("370.554", 185, 80)]
    (i,) = itens_das_paginas([(600, pal)])
    assert (i.codigo, i.descricao, i.unidade, i.preco, i.promo, i.secao) == \
        ("22415", "CEBEL B 3/4 C/100", "PCTE", 394.206, 370.554, "ABRACADEIRA D")


def test_precos_colados_e_milhar():
    pal = [cabecalho(), w("12345", 21, 80), w("BARRAMENTO", 50, 80),
           w("PC", 140, 80), w("1.417.3691.332.327", 152, 80)]
    (i,) = itens_das_paginas([(600, pal)])
    assert (i.preco, i.promo) == (1417.369, 1332.327)


def test_continuacao_e_texto_fora_da_pagina():
    pal = [cabecalho(), w("11111", 21, 80), w("CABO", 50, 80),
           w("FLEX", 50, 90), w("PC", 140, 90), w("1.500", 152, 90),
           w("22222", -300, 80)]
    (i,) = itens_das_paginas([(600, pal)])
    assert (i.descricao, i.unidade, i.preco) == ("CABO FLEX", "PC", 1.5)


def test_secao_atravessa_colunas_e_paginas():
    p1 = [cabecalho(), cabecalho(224),
          w("LAMPADAS", 22, 70, "Helvetica-Bold"), w("10001", 21, 80), w("A", 50, 80),
          w("10002", 221, 80), w("B", 250, 80)]
    p2 = [cabecalho(), w("10003", 21, 80), w("C", 50, 80)]
    itens = itens_das_paginas([(600, p1), (600, p2)])
    assert [i.secao for i in itens] == ["LAMPADAS"] * 3
    assert [i.preco for i in itens] == [0.0] * 3 and [i.unidade for i in itens] == [""] * 3


def test_pagina_sem_cabecalho_e_ignorada():
    assert itens_das_paginas([(600, [w("10001", 21, 80), w("A", 50, 80)])]) == []


def test_pdf_que_nao_e_catalogo(tmp_path):
    p = tmp_path / "outro.pdf"
    c = canvas.Canvas(str(p))
    c.drawString(72, 700, "Relatório qualquer")
    c.save()
    with pytest.raises(ErroDeFormato, match="outro.pdf: não parece o catálogo da Elétrica Aricanduva"):
        ler_catalogo_aricanduva(p)


def test_arquivo_que_nao_e_pdf(tmp_path):
    p = tmp_path / "x.pdf"
    p.write_text("não sou pdf")
    with pytest.raises(ErroDeFormato, match="x.pdf: não parece o catálogo"):
        ler_catalogo_aricanduva(p)


def test_codigo_repetido_fica_o_primeiro(monkeypatch, tmp_path):
    pal = [cabecalho(), w("11111", 21, 80), w("PRIMEIRO", 50, 80),
           w("11111", 21, 90), w("SEGUNDO", 50, 90), w("22222", 21, 100), w("OUTRO", 50, 100)]
    monkeypatch.setattr(catalogo_aricanduva, "_paginas_do_pdf", lambda caminho: [(600, pal)])
    itens = ler_catalogo_aricanduva(tmp_path / "cat.pdf")
    assert list(itens) == ["11111", "22222"]
    assert itens["11111"].descricao == "PRIMEIRO"
    assert isinstance(itens["11111"], ItemTabela)


def test_paginas_do_pdf_fecha_cada_pagina(monkeypatch, tmp_path):
    import pdfplumber
    from alteratac.catalogo_aricanduva import _paginas_do_pdf
    fechadas = []

    class Pagina:
        width = 600

        def __init__(self, n):
            self.n = n

        def extract_words(self, **kw):
            assert self.n not in fechadas  # fecha só depois de extrair
            return [{"n": self.n}]

        def close(self):
            fechadas.append(self.n)

    class Pdf:
        pages = [Pagina(0), Pagina(1)]

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(pdfplumber, "open", lambda caminho: Pdf())
    saidas = list(_paginas_do_pdf(tmp_path / "x.pdf"))
    assert saidas == [(600, [{"n": 0}]), (600, [{"n": 1}])]
    assert fechadas == [0, 1]


def test_oserror_e_memoryerror_propagam(monkeypatch, tmp_path):
    from alteratac import catalogo_aricanduva as cat
    for exc in (PermissionError("em uso"), MemoryError()):
        def falha(caminho, exc=exc):
            raise exc
            yield
        monkeypatch.setattr(cat, "_paginas_do_pdf", falha)
        with pytest.raises(type(exc)):
            cat.ler_catalogo_aricanduva(tmp_path / "cat.pdf")

