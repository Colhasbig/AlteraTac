import json
from datetime import date

import pytest

from alteratac import config
from pypdf import PdfReader

from alteratac.app import data_do_nome, nome_relatorio, processar, resumo, validar_data
from alteratac.leitores import ErroDeFormato, ItemTabela

HOJE = date(2026, 12, 8)


def test_data_do_nome():
    assert data_do_nome("casa_do_lojista_tabela_05-12.xlsx", HOJE) == "05/12/2026"


def test_data_do_nome_separadores():
    assert data_do_nome("tabela 05_12.xlsx", HOJE) == "05/12/2026"
    assert data_do_nome("tabela 5.12.xlsx", HOJE) == "05/12/2026"


def test_data_sem_nome():
    assert data_do_nome("tabela.xlsx", HOJE) == "08/12/2026"


def test_data_invalida_no_nome():
    assert data_do_nome("tabela_31-02.xlsx", HOJE) == "08/12/2026"


def test_data_do_nome_virada_de_ano():
    assert data_do_nome("tabela_28-12.xlsx", date(2027, 1, 5)) == "28/12/2026"
    assert data_do_nome("tabela_05-12.xlsx", date(2026, 12, 8)) == "05/12/2026"
    assert data_do_nome("tabela_05-01.xlsx", date(2026, 12, 28)) == "05/01/2026"


def test_validar_data():
    assert validar_data("05/12/2026")
    assert not validar_data("31/02/2026")
    assert not validar_data("5-12-2026")
    assert not validar_data("")


def test_config_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert config.carregar_config() == {}
    config.salvar_config({"pasta_tabela": "C:\\x", "n": "ç"})
    assert config.carregar_config() == {"pasta_tabela": "C:\\x", "n": "ç"}
    assert (tmp_path / "AlteraTac" / "config.json").exists()


def test_config_corrompida(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    pasta = tmp_path / "AlteraTac"
    pasta.mkdir()
    (pasta / "config.json").write_text("{nao é json", encoding="utf-8")
    assert config.carregar_config() == {}


def test_config_sem_appdata(tmp_path, monkeypatch):
    monkeypatch.delenv("APPDATA", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    config.salvar_config({"a": 1})
    assert json.loads((tmp_path / ".alteratac" / "config.json").read_text(encoding="utf-8")) == {"a": 1}


def test_processar_gera_pdf(xlsx_tabela, csv_compras, csv_sistema, tmp_path):
    saida = tmp_path / "out" / "r.pdf"
    res = processar(xlsx_tabela, csv_compras, csv_sistema, "05/12/2026", saida)
    assert saida.exists() and saida.read_bytes().startswith(b"%PDF")
    assert res.total == 2
    assert "Relatório gerado" in resumo(res)


def test_processar_sem_sistema(xlsx_tabela, csv_compras, tmp_path):
    saida = tmp_path / "r.pdf"
    processar(xlsx_tabela, csv_compras, None, "05/12/2026", saida)
    assert saida.exists()


def test_processar_erro_de_formato(xlsx_tabela, csv_compras_sem_nro, tmp_path):
    with pytest.raises(ErroDeFormato):
        processar(xlsx_tabela, csv_compras_sem_nro, None, "05/12/2026", tmp_path / "r.pdf")


def test_processar_arquivo_inexistente(xlsx_tabela, tmp_path):
    with pytest.raises(OSError):
        processar(xlsx_tabela, tmp_path / "nao.csv", None, "05/12/2026", tmp_path / "r.pdf")


def test_custo_vazio_vai_para_sem_preco(xlsx_tabela, tmp_path):
    from tests.conftest import CAB_COMPRAS
    c = tmp_path / "c.csv"
    c.write_text(CAB_COMPRAS + '\n"1";"7";"PC";"X";"M";"";"CASA DO LOJISTA";"88350";\n', encoding="utf-8-sig")
    res = processar(xlsx_tabela, c, None, "05/12/2026", tmp_path / "r.pdf")
    assert len(res.sem_preco) == 1
    assert res.sem_preco[0].motivo == "custo atual zero ou vazio"


def test_resumo_texto():
    from alteratac.comparar import Linha, Resultado

    def l(dif):
        return Linha("1", "n", "1", 1.0, "x", None, 1, 1.0, dif, "")
    res = Resultado([l(5.0), l(-3.0), l(2.0)], [l(0.0)], [l(300.0)], [l(None), l(None)], 7)
    assert resumo(res) == ("Relatório gerado: 3 produtos com custo divergente "
                           "(2 subiram, 1 caíram), 1 iguais, 2 sem preço, "
                           "1 para conferir embalagem.")


def test_nome_relatorio():
    assert nome_relatorio("Elétrica Aricanduva", "08-12") == "Divergencia de custo Eletrica Aricanduva 08-12.pdf"
    assert nome_relatorio("Casa do Lojista", "05-12") == "Divergencia de custo Casa do Lojista 05-12.pdf"


def _compras_aricanduva(tmp_path):
    from tests.conftest import CAB_COMPRAS
    c = tmp_path / "compras_ari.csv"
    c.write_text(CAB_COMPRAS + '\n"1";"7";"PC";"ABRAC";"M";"0,98";"COMERCIAL ELETRICA ARICANDUVA";"047016";\n',
                 encoding="utf-8-sig")
    return c


def test_processar_aricanduva(monkeypatch, tmp_path):
    from alteratac import catalogo_aricanduva
    monkeypatch.setattr(catalogo_aricanduva, "ler_catalogo_aricanduva", lambda caminho: {
        "47016": ItemTabela("47016", "ABRACADEIRA PRETA A 1/2", "PC", 1.021, secao="ABRAC", promo=0.96)})
    saida = tmp_path / "r.pdf"
    r = processar(tmp_path / "catalogo.pdf", _compras_aricanduva(tmp_path), None, "08/12/2026", saida)
    assert len(r.divergentes) == 1 and r.divergentes[0].nro == "47016"
    texto = "\n".join(p.extract_text() for p in PdfReader(saida).pages)
    assert "Elétrica Aricanduva" in texto


def test_processar_fornecedor_trocado(xlsx_tabela, tmp_path):
    saida = tmp_path / "r.pdf"
    with pytest.raises(ErroDeFormato, match="mesmo fornecedor"):
        processar(xlsx_tabela, _compras_aricanduva(tmp_path), None, "05/12/2026", saida)
    assert not saida.exists()


def test_processar_fornecedor_trocado_antes_de_ler_a_tabela(monkeypatch, tmp_path):
    from alteratac import catalogo_aricanduva
    def nao_deve_ler(caminho):
        raise AssertionError("catálogo lido antes de conferir o fornecedor")
    monkeypatch.setattr(catalogo_aricanduva, "ler_catalogo_aricanduva", nao_deve_ler)
    from tests.conftest import CAB_COMPRAS
    c = tmp_path / "compras_cl.csv"
    c.write_text(CAB_COMPRAS + '\n"1";"7";"PC";"X";"M";"0,98";"CASA DO LOJISTA ATAC. M.C LTDA";"047016";\n',
                 encoding="utf-8-sig")
    saida = tmp_path / "r.pdf"
    with pytest.raises(ErroDeFormato, match="mesmo fornecedor"):
        processar(tmp_path / "catalogo.pdf", c, None, "08/12/2026", saida)
    assert not saida.exists()
