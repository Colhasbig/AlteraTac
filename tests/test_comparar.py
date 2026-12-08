from alteratac.comparar import Linha, Resultado, comparar, fatores_embalagem
from alteratac.leitores import ItemCompra, ItemTabela


def compra(cod="1", un="UN", desc="PRODUTO", custo=10.0, nro="00001"):
    return ItemCompra(cod_interno=cod, unidade=un, descricao=desc, custo=custo, nro=nro)


def tab(codigo="00001", desc="PRODUTO", un="UN", preco=10.0):
    return ItemTabela(codigo=codigo, descricao=desc, unidade=un, preco=preco)


def um(c, t, sistema=None):
    r = comparar([c], {t.codigo: t}, sistema)
    return r


def test_cento():
    r = um(compra(custo=0.113), tab(un="CE", preco=12.0))
    (l,) = r.divergentes
    assert l.fator == 100
    assert abs(l.valor_novo - 0.12) < 1e-9
    assert abs(l.dif - 6.19) < 0.05


def test_rolo_metros():
    r = um(compra(un="MT", custo=1.55),
           tab(desc="FIO TV COAX.RG06 67% BC MEGA  300MT", preco=547.20))
    (l,) = r.divergentes + r.iguais
    assert l.fator == 300


def test_pacote_fic():
    r = um(compra(desc="BUCHA NYLON PCTE 10", custo=0.39), tab(desc="BUCHA C/500", preco=21.90))
    (l,) = r.divergentes
    assert l.fator == 50


def test_fatores_embalagem():
    assert fatores_embalagem("X", "UN", tab()) == {1}
    assert fatores_embalagem("X", "UN", tab(un="CE")) == {1, 100}
    assert fatores_embalagem("X", "UN", tab(desc="A C/ 30")) == {1, 30}
    assert fatores_embalagem("X", "UN", tab(desc="A 300MT")) == {1}
    assert fatores_embalagem("X", "MT", tab(desc="A 300MT")) == {1, 300}


def test_igual():
    r = um(compra(custo=10.0), tab(preco=10.0))
    assert len(r.iguais) == 1 and not r.divergentes
    assert r.iguais[0].dif == 0


def test_conferir():
    r = um(compra(custo=1.0), tab(preco=50.0))
    assert len(r.conferir) == 1 and not r.divergentes
    assert r.conferir[0].dif > 100


def test_sem_nro():
    r = um(compra(nro=""), tab())
    (l,) = r.sem_preco
    assert l.motivo == "sem código do fornecedor"
    assert l.item is None and l.valor_novo is None and l.dif is None


def test_codigo_ausente():
    r = um(compra(nro="99999"), tab())
    assert r.sem_preco[0].motivo == "código não está na tabela"


def test_custo_zero():
    r = um(compra(custo=0.0), tab())
    assert r.sem_preco[0].motivo == "custo atual zero ou vazio"
    assert not r.divergentes


def test_preco_zero_na_tabela():
    r = um(compra(custo=10.0), tab(preco=0.0))
    assert r.sem_preco[0].motivo == "preço zero na tabela"
    assert not r.divergentes and not r.conferir


def test_custo_do_sistema_tem_prioridade():
    r = um(compra(custo=5.0), tab(preco=10.0), sistema={"1": 10.0})
    assert len(r.iguais) == 1
    assert r.iguais[0].origem_custo == "sistema"
    assert r.iguais[0].custo == 10.0


def test_custo_fallback_planilha():
    r = um(compra(custo=10.0), tab(preco=10.0), sistema={"outro": 3.0})
    assert r.iguais[0].origem_custo == "planilha de compras"
    r = um(compra(custo=10.0), tab(preco=10.0), sistema=None)
    assert r.iguais[0].origem_custo == "planilha de compras"


def test_nro_com_espacos():
    r = um(compra(nro=" 1141 "), tab(codigo="01141"))
    assert len(r.iguais) == 1


def test_ordem_e_total():
    compras = [compra(cod="a", custo=9.0), compra(cod="b", custo=5.0),
               compra(cod="c", custo=10.0, nro=""), compra(cod="d", custo=10.0)]
    r = comparar(compras, {"00001": tab(preco=10.0)}, None)
    assert [l.cod_interno for l in r.divergentes] == ["b", "a"]
    assert r.total == 4
    assert [l.cod_interno for l in r.iguais] == ["d"]
    assert isinstance(r, Resultado) and isinstance(r.divergentes[0], Linha)


def test_cnt_e_milheiro():
    assert 100 in fatores_embalagem("X", "PC", tab(un="CNT"))
    assert 1000 in fatores_embalagem("X", "PC", tab(un="MIL"))


def test_c_barra_com_espaco_e_colado():
    assert 50 in fatores_embalagem("X", "PC", tab(desc="CEBEL E 1 1/2 C/ 50"))
    assert 10 in fatores_embalagem("X", "PC", tab(desc="3M DERIVACAO C/10PÇS"))
    assert fatores_embalagem("X", "PC", tab(desc="TAMPA C/0")) == {1}


def test_pcs():
    assert 16 in fatores_embalagem("X", "PC", tab(desc="380V 16PCS 1,50 X 3,50"))


def test_rolo_sem_metragem_100m():
    f = fatores_embalagem("CORDAO 2X2,50", "MT", tab(desc="CONDLIGHT 2X12", un="RL"))
    assert f == {1, 100}
    assert fatores_embalagem("CABO", "MT", tab(desc="MEGATRON 06/67 BCO 300M", un="RL")) == {1, 300}
    assert fatores_embalagem("SPIRAL", "MT", tab(desc="H 3/4 PRETO C/50MTS", un="RL")) == {1, 50}
    assert fatores_embalagem("CABO", "MT", tab(desc="FIO P/TELEF FE DROPS STE 200MT", un="RL")) == {1, 200}
    assert fatores_embalagem("CABO", "MT", tab(desc="CABO FLEX 2.500M", un="RL")) == {1}
    assert 100 not in fatores_embalagem("CORDAO", "PC", tab(desc="CONDLIGHT 2X12", un="RL"))


def test_pacote_fic_no_fim():
    f = fatores_embalagem("W TERM. ILHOS P/I. DUPLO 2,50MM C10", "PCT", tab(un="CNT"))
    assert 10 in f and 100 in f and 1 in f
    assert 10 in fatores_embalagem("TERMINAL ILHOS 1,00MM PCT 10", "PCT", tab(un="CNT"))


def test_ilhos_c10_compara_por_pacote():
    r = um(compra(un="PCT", desc="W TERM. ILHOS P/I. DUPLO 2,50MM C10", custo=1.97),
           tab(un="CNT", preco=20.765))
    (l,) = r.divergentes
    assert l.fator == 10 and abs(l.dif - 5.41) < 0.05


def test_nro_sem_digitos_vai_para_sem_preco():
    r = um(compra(nro="SD132A10M"), tab())
    assert r.sem_preco[0].motivo == "código não está na tabela"


def test_metragem_ignora_zero_e_decimal():
    for d in ("CABO 1,00M", "FIO 10,00 MT", "CABO 1,50M"):
        f = fatores_embalagem("X", "MT", tab(desc=d, un="RL"))
        assert 0 not in f and 50 not in f and f == {1, 100}, d
    assert 300 in fatores_embalagem("X", "MT", tab(desc="A 300M"))
    assert 20 in fatores_embalagem("X", "MT", tab(desc="A 20MT"))
    assert 50 in fatores_embalagem("X", "MT", tab(desc="A C/50MTS"))
