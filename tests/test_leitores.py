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
