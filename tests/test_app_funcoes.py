import json
from datetime import date

import pytest

from alteratac import config
from alteratac.app import data_do_nome, processar, resumo, validar_data
from alteratac.leitores import ErroDeFormato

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
    c.write_text(CAB_COMPRAS + '\n"1";"7";"PC";"X";"M";"";"CL";"88350";\n', encoding="utf-8-sig")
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
