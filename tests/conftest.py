import pytest
from openpyxl import Workbook

LINHA_ABAFADOR = "88350 ABAFADOR ACOPLAR SUZUKA2 BLACK         1 PC            88.900   FERRAGENS "

CAB_COMPRAS = ("Cód. Interno;Cód. de Barras;Unidade;Descrição;Marca;Vl. Custo;"
               "FORNECEDOR;NRO_FABRICANTE;")
LINHAS_COMPRAS = [
    '"178701";"789";"PC";"ABRAC.FLUOR. 15W";"REDY";"1,42";"CASA DO LOJISTA";"1141";',
    '"178702";"790";"UN";"CABO FLEX";"X";"2,50";"CASA DO LOJISTA";"";',
]


def _xlsx(caminho, linhas):
    wb = Workbook()
    ws = wb.active
    for i, linha in enumerate(linhas, start=1):
        ws.cell(row=i, column=1, value=linha)
    wb.save(caminho)
    return caminho


@pytest.fixture
def xlsx_tabela(tmp_path):
    linhas = [
        LINHA_ABAFADOR,
        None,
        "",
        "curta",
        "00012 " + "CABO   FLEXIVEL    2,5MM    AZUL".ljust(36) + "   1" + " MT" + "1.250".rjust(19) + "   FERRAGENS ",
    ]
    return _xlsx(tmp_path / "tabela.xlsx", linhas)


@pytest.fixture
def make_xlsx(tmp_path):
    def _f(linhas, nome="t.xlsx"):
        return _xlsx(tmp_path / nome, linhas)
    return _f


@pytest.fixture
def csv_compras(tmp_path):
    p = tmp_path / "compras.csv"
    p.write_text("\n".join([CAB_COMPRAS, *LINHAS_COMPRAS]) + "\n", encoding="utf-8-sig")
    return p


@pytest.fixture
def csv_compras_cp1252(tmp_path):
    p = tmp_path / "compras_latin.csv"
    p.write_bytes(("\n".join([CAB_COMPRAS, *LINHAS_COMPRAS]) + "\n").encode("cp1252"))
    return p


@pytest.fixture
def csv_compras_sem_nro(tmp_path):
    p = tmp_path / "sem_nro.csv"
    p.write_text("Cód. Interno;Unidade;Descrição;Vl. Custo\n1;PC;X;1,0\n", encoding="utf-8-sig")
    return p


@pytest.fixture
def csv_sistema(tmp_path):
    p = tmp_path / "sistema.csv"
    p.write_text(
        "Cód. Produto;Referência;Cód. Barras;Descrição;Custo;Margem Lucro;Vl. Unitário\n"
        '"1141";"R";"789";"ITEM";"0,113";"30";"0,20"\n',
        encoding="utf-8-sig",
    )
    return p
