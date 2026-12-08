import pytest

from alteratac.leitores import (ErroDeFormato, ler_compras, ler_sistema,
                                ler_tabela_cl)


def test_tabela_largura_fixa(xlsx_tabela):
    t = ler_tabela_cl(xlsx_tabela)
    item = t["88350"]
    assert item.codigo == "88350"
    assert item.preco == 88.9
    assert item.unidade == "PC"
    assert item.descricao == "ABAFADOR ACOPLAR SUZUKA2 BLACK"


def test_tabela_ignora_brancas_e_colapsa_espacos(xlsx_tabela):
    t = ler_tabela_cl(xlsx_tabela)
    assert set(t) == {"88350", "00012"}
    assert t["00012"].descricao == "CABO FLEXIVEL 2,5MM AZUL"
    assert t["00012"].preco == 1.25


def test_tabela_preco_invalido(make_xlsx):
    linha = "88350 ABAFADOR ACOPLAR SUZUKA2 BLACK         1 PC            abc.def  FERRAGENS "
    with pytest.raises(ErroDeFormato) as e:
        ler_tabela_cl(make_xlsx([linha], "ruim.xlsx"))
    assert "ruim.xlsx" in str(e.value)


def test_tabela_sem_linhas_validas(make_xlsx):
    with pytest.raises(ErroDeFormato) as e:
        ler_tabela_cl(make_xlsx([None, "", "x"], "vazia.xlsx"))
    assert "vazia.xlsx" in str(e.value)


def test_compras_nro_zfill(csv_compras):
    itens = ler_compras(csv_compras)
    assert itens[0].nro == "01141"
    assert itens[0].cod_interno == "178701"
    assert itens[0].custo == 1.42
    assert itens[1].nro == ""


def test_compras_latin1(csv_compras, csv_compras_cp1252):
    assert ler_compras(csv_compras_cp1252) == ler_compras(csv_compras)


def test_coluna_faltando(csv_compras_sem_nro):
    with pytest.raises(ErroDeFormato) as e:
        ler_compras(csv_compras_sem_nro)
    assert "sem_nro.csv" in str(e.value)
    assert "NRO_FABRICANTE" in str(e.value)


def test_sistema_custo(csv_sistema):
    assert ler_sistema(csv_sistema) == {"1141": 0.113}


def test_custo_vazio_na_compras_vira_zero(tmp_path):
    from tests.conftest import CAB_COMPRAS
    p = tmp_path / "c.csv"
    p.write_text(CAB_COMPRAS + '\n"1";"7";"PC";"X";"M";"";"CL";"1141";\n', encoding="utf-8-sig")
    assert ler_compras(p)[0].custo == 0.0


def test_custo_vazio_no_sistema_vira_zero(tmp_path):
    p = tmp_path / "s.csv"
    p.write_text('Cód. Produto;Custo\n"1141";""\n', encoding="utf-8-sig")
    assert ler_sistema(p) == {"1141": 0.0}


def test_custo_texto_invalido_continua_erro(tmp_path):
    p = tmp_path / "s.csv"
    p.write_text('Cód. Produto;Custo\n"1141";"abc"\n', encoding="utf-8-sig")
    with pytest.raises(ErroDeFormato):
        ler_sistema(p)


# --- Tarefa 3: fornecedor, código normalizado -------------------------------
import alteratac.leitores as _leitores
from alteratac.leitores import (ItemCompra, ItemTabela, Tabela, conferir_fornecedor,
                                fornecedor_do_arquivo, ler_tabela, normalizar_codigo)


def _compra(fornecedor=""):
    return ItemCompra("1", "PC", "X", 1.0, "00001", fornecedor)


@pytest.mark.parametrize("entrada,saida", [("047016", "47016"), ("1141", "01141"), (" 25066 ", "25066"),
    ("8177 siemens", "08177"), ("SD132A10M", "SD132A10M"), ("", ""), ("  ", "")])
def test_normalizar_codigo(entrada, saida):
    assert normalizar_codigo(entrada) == saida


def test_compras_codigo_6_digitos_e_fornecedor(tmp_path):
    from tests.conftest import CAB_COMPRAS
    p = tmp_path / "c.csv"
    p.write_text(CAB_COMPRAS + '\n"1";"789";"PC";"X";"M";"1,0";"COMERCIAL ELETRICA ARICANDUVA";"047016";\n',
                 encoding="utf-8-sig")
    (c,) = ler_compras(p)
    assert c.nro == "47016" and c.fornecedor == "COMERCIAL ELETRICA ARICANDUVA"


def test_compras_sem_coluna_fornecedor(tmp_path):
    p = tmp_path / "c.csv"
    p.write_text("Cód. Interno;Unidade;Descrição;Vl. Custo;NRO_FABRICANTE\n1;PC;X;1,0;1141\n",
                 encoding="utf-8-sig")
    (c,) = ler_compras(p)
    assert c.fornecedor == "" and c.nro == "01141"


@pytest.mark.parametrize("nome,forn", [("tabela.xlsx", "Casa do Lojista"), ("TABELA.XLSX", "Casa do Lojista"),
    ("t.xlsm", "Casa do Lojista"), ("catalogo.pdf", "Elétrica Aricanduva"), ("CATALOGO.PDF", "Elétrica Aricanduva")])
def test_fornecedor_do_arquivo(nome, forn):
    assert fornecedor_do_arquivo(nome) == forn


def test_fornecedor_do_arquivo_desconhecido():
    with pytest.raises(ErroDeFormato, match="formato não reconhecido"):
        fornecedor_do_arquivo("tabela.csv")


def test_ler_tabela_xlsx(xlsx_tabela):
    t = ler_tabela(xlsx_tabela)
    assert t.fornecedor == "Casa do Lojista" and "88350" in t.itens


def test_ler_tabela_pdf_chama_catalogo(monkeypatch, tmp_path):
    import alteratac.catalogo_aricanduva as cat
    item = ItemTabela("47016", "X", "PC", 1.0)
    monkeypatch.setattr(cat, "ler_catalogo_aricanduva", lambda caminho: {"47016": item})
    t = ler_tabela(tmp_path / "catalogo.pdf")
    assert t.fornecedor == "Elétrica Aricanduva" and "47016" in t.itens


def test_conferir_fornecedor():
    tab = Tabela("Elétrica Aricanduva", {})
    conferir_fornecedor(tab, [_compra("Comercial Elétrica Aricanduva"), _compra("")], "c.csv")
    with pytest.raises(ErroDeFormato, match="CASA DO LOJISTA ATAC. M.C LTDA.*Elétrica Aricanduva"):
        conferir_fornecedor(tab, [_compra("CASA DO LOJISTA ATAC. M.C LTDA")], "c.csv")
    conferir_fornecedor(Tabela("Casa do Lojista", {}), [_compra("CASA DO LOJISTA ATAC. M.C LTDA")], "c.csv")
