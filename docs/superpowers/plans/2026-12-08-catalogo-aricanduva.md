# Catálogo da Elétrica Aricanduva — Plano de Implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** O AlteraTac aceita o catálogo PDF da Elétrica Aricanduva como tabela do fornecedor e gera o relatório de divergência ligado só por código.

**Architecture:** Um leitor novo (`alteratac/catalogo_aricanduva.py`) transforma as palavras do PDF (pdfplumber) em `ItemTabela`. `leitores.ler_tabela` escolhe o leitor pela extensão e devolve também o nome do fornecedor, que segue até o PDF. As regras de embalagem ganham casos novos, válidos para todos os fornecedores. A janela roda o processamento em segundo plano.

**Tech Stack:** Python 3.12, pdfplumber, openpyxl, reportlab, Tkinter, pytest, pypdf (testes), PyInstaller (GitHub Actions).

**Spec:** `docs/superpowers/specs/2026-12-08-catalogo-aricanduva-design.md` (complementa `docs/superpowers/specs/2026-12-05-alteratac-design.md`)

## Global Constraints

- Ligação **só por código**; nada de comparação por nome.
- `NRO_FABRICANTE` normalizado: dígitos iniciais → sem zeros à esquerda, completado até 5 dígitos (`047016` → `47016`, `1141` → `01141`, `8177 siemens` → `08177`); sem dígito no início → texto sem espaços nas pontas (`SD132A10M`); vazio → `""`.
- Nomes de fornecedor exibidos: `"Casa do Lojista"` e `"Elétrica Aricanduva"`. Palavra-chave para conferir a coluna FORNECEDOR (sem acento, maiúsculas): `LOJISTA` e `ARICANDUVA`.
- `.xlsx`/`.xlsm` → Casa do Lojista; `.pdf` → Elétrica Aricanduva (extensão sem diferença de maiúsculas).
- Preço do catálogo: `"1.417.369"` = 1417.369; `"537.463"` = 537.463; token `"1.417.3691.332.327"` = [1417.369, 1332.327] (normal, promo).
- Valor novo usa sempre o preço normal; o promocional só aparece como referência.
- Mensagens de erro ao usuário em português, via `ErroDeFormato`.
- Todos os testes existentes continuam passando (`python -m pytest -q`).
- Resultado da Casa do Lojista com os arquivos reais não muda (o controlador confere com `/home/claude/regressao/snapshot.py`).

## Review Focus

1. Planilha de compras **sem** a coluna FORNECEDOR (exportação antiga) → funciona, sem conferência de fornecedor. Teste na Tarefa 3.
2. FORNECEDOR com acento ou minúsculas (`"Comercial Elétrica Aricanduva"`) → reconhecido como Aricanduva. Teste na Tarefa 3.
3. PDF que não é o catálogo (ex.: o próprio relatório do AlteraTac) → `ErroDeFormato` "não parece o catálogo da Elétrica Aricanduva", nunca relatório vazio. Teste na Tarefa 2.
4. Extensão em maiúsculas (`CATALOGO.PDF`, `TABELA.XLSX`) → reconhecida. Teste na Tarefa 3.
5. NRO com texto (`"8177 siemens"`, `"SD132A10M"`) → não quebra; vai para "código não está na tabela". Testes nas Tarefas 3 e 1 (comparar com nro sem dígitos).

---

### Task 1: Regras de embalagem novas

**Files:**
- Modify: `alteratac/comparar.py` (função `fatores_embalagem`)
- Test: `tests/test_comparar.py`

**Interfaces:**
- Consumes: `ItemTabela(codigo, descricao, unidade, preco)` (Tarefa 2 adiciona campos opcionais com padrão; esta tarefa não depende deles).
- Produces: `fatores_embalagem(desc_fic: str, un_fic: str, item: ItemTabela) -> set[float]` com a mesma assinatura.

Regras (somam às atuais; o fator 1 continua sempre candidato):
- unidade do fornecedor `CE` **ou `CNT`** → 100; `MIL` → 1000.
- `C/N` na descrição do fornecedor aceita espaço e número colado em letras: regex `C/\s?(\d{1,4})(?!\d)`; ignora N = 0.
- `N PCS` / `NPÇS` na descrição do fornecedor → N (regex `(\d{1,4})\s?P[CÇ]S\b`, N > 0).
- FIC em `MT`: metragem na descrição do fornecedor `(\d{2,4})\s?M(?:TS?|ETROS)?\b` → N; e, se a unidade do fornecedor for `RL`, também 100 (rolo padrão).
- Pacote na descrição da FIC: `PCTE N`/`PCT N` em qualquer posição, ou `C N`/`C/N`/`CN` no fim (regex sugerida: `(?:PCTE?|\bC/?)\s?(\d{1,4})\s*$` ou `PCTE?\s?(\d{1,4})`); com N > 1, os fatores ficam `f ∪ {x / N para x em f}` (antes: `{x/N} ∪ {1}`).

- [ ] **Step 1: Escrever os testes que falham**

```python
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
    assert 300 in fatores_embalagem("CABO", "MT", tab(desc="MEGATRON 06/67 BCO 300M", un="RL"))
    assert 50 in fatores_embalagem("SPIRAL", "MT", tab(desc="H 3/4 PRETO C/50MTS", un="RL"))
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
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `python -m pytest tests/test_comparar.py -q`
Expected: os testes novos falham (exceto `test_nro_sem_digitos_vai_para_sem_preco`, que já pode passar); os antigos passam.

- [ ] **Step 3: Implementar as regras em `fatores_embalagem`**

- [ ] **Step 4: Rodar todos os testes**

Run: `python -m pytest -q`
Expected: todos passam (os 50 antigos inclusive).

- [ ] **Step 5: Commit**

```bash
git add alteratac/comparar.py tests/test_comparar.py
git commit -m "feat: novas regras de embalagem (cento CNT, milheiro, PCS, rolo 100 m, pacote FIC)"
```

---

### Task 2: Leitor do catálogo PDF da Aricanduva

**Files:**
- Create: `alteratac/catalogo_aricanduva.py`
- Modify: `alteratac/leitores.py` (só os campos novos de `ItemTabela`)
- Modify: `requirements.txt` (acrescentar `pdfplumber`)
- Create: `tests/test_catalogo_aricanduva.py`

**Interfaces:**
- Consumes: `ErroDeFormato`, `ItemTabela` de `alteratac.leitores`.
- Produces:
  - `ItemTabela` ganha `secao: str = ""` e `promo: float | None = None` (no fim, com padrão — construtores atuais continuam valendo).
  - `itens_das_paginas(paginas: Iterable[tuple[float, list[dict]]]) -> list[ItemTabela]`: cada página é `(largura, palavras)`, palavra = dict com `text, x0, x1, top, size, fontname` (como `page.extract_words(x_tolerance=1.5, extra_attrs=["size", "fontname"])`). Item sem preço → `preco=0.0`; sem unidade → `""`.
  - `ler_catalogo_aricanduva(caminho) -> dict[str, ItemTabela]`: código de 5 dígitos → item; código repetido: fica o primeiro.
  - `ErroDeFormato` com `"<nome do arquivo>: não parece o catálogo da Elétrica Aricanduva."` quando o PDF não abre ou nenhum item é encontrado.

Algoritmo: portar `/home/claude/aricanduva/parse_catalogo.py` (função `parse`, `split_merged`, `num`), validado no catálogo real (11.846 itens, 43 sem preço). Regras exatas no spec, seção "Catálogo PDF". Em resumo: início de coluna = `round(x0) - 4` de cada palavra `"C"` em fonte com `Burbank` e tamanho 9 ± 0,5, juntando inícios a menos de 50 pt; cabeçalho = menor `top` dessas palavras; ignorar palavras com `top <= cabeçalho + 5` ou `top > 800`, `x0 < 0` ou `x1 > largura`, e fontes que não contenham `Futura` nem `Helvetica`; palavra vai para a coluna de maior início `<= x0 + 2`; `rel = x0 - início`; linhas = mesmo `top` a menos de 2 pt, na ordem de `top`; linha só com Helvetica = seção; primeira palavra Futura `\d{5}` com `rel < 8` inicia item; `rel >= 130` e `[\d.]+` → preços (separar colados); `118 <= rel < 132` e `[A-ZÇ()0-9]{1,6}`, primeira ocorrência → unidade; resto → descrição; linha sem código continua a descrição só enquanto o item não tem preço (e preenche unidade vazia); primeiro preço válido (`^\d{1,3}(?:\.\d{3})+$`) = preço, segundo = promo. A seção atravessa colunas e páginas. Página sem cabeçalho é pulada.

- [ ] **Step 1: Escrever os testes que falham**

Ajudante de teste: `def w(text, x0, top, font="Futura-Book", size=8.0): return dict(text=text, x0=x0, x1=x0 + 5 * len(text), top=top, size=size, fontname=font)`; cabeçalho de coluna `w("C", 24, 50, "Burbank-Big", 9.0)` → início da coluna 20.

```python
def test_item_com_secao_unidade_preco_e_promo():
    pal = [w("C", 24, 50, "Burbank-Big", 9.0),
           w("ABRACADEIRA", 22, 70, "Helvetica-Condensed-Black"), w("D", 80, 70, "Helvetica-Condensed-Black"),
           w("22415", 21, 80), w("CEBEL", 50, 80), w("B", 80, 80), w("3/4", 90, 80), w("C/100", 105, 80),
           w("PCTE", 140, 80), w("394.206", 152, 80), w("370.554", 185, 80)]
    (i,) = itens_das_paginas([(600, pal)])
    assert (i.codigo, i.descricao, i.unidade, i.preco, i.promo, i.secao) == \
        ("22415", "CEBEL B 3/4 C/100", "PCTE", 394.206, 370.554, "ABRACADEIRA D")

def test_precos_colados_e_milhar():
    pal = [w("C", 24, 50, "Burbank-Big", 9.0), w("12345", 21, 80), w("BARRAMENTO", 50, 80),
           w("PC", 140, 80), w("1.417.3691.332.327", 152, 80)]
    (i,) = itens_das_paginas([(600, pal)])
    assert (i.preco, i.promo) == (1417.369, 1332.327)

def test_continuacao_e_texto_fora_da_pagina():
    pal = [w("C", 24, 50, "Burbank-Big", 9.0), w("11111", 21, 80), w("CABO", 50, 80),
           w("FLEX", 50, 90), w("PC", 140, 90), w("1.500", 152, 90),
           w("22222", -300, 80)]
    (i,) = itens_das_paginas([(600, pal)])
    assert (i.descricao, i.unidade, i.preco) == ("CABO FLEX", "PC", 1.5)

def test_secao_atravessa_colunas_e_paginas():
    p1 = [w("C", 24, 50, "Burbank-Big", 9.0), w("C", 224, 50, "Burbank-Big", 9.0),
          w("LAMPADAS", 22, 70, "Helvetica-Bold"), w("10001", 21, 80), w("A", 50, 80),
          w("10002", 221, 80), w("B", 250, 80)]
    p2 = [w("C", 24, 50, "Burbank-Big", 9.0), w("10003", 21, 80), w("C", 50, 80)]
    itens = itens_das_paginas([(600, p1), (600, p2)])
    assert [i.secao for i in itens] == ["LAMPADAS"] * 3
    assert [i.preco for i in itens] == [0.0] * 3 and [i.unidade for i in itens] == [""] * 3

def test_pagina_sem_cabecalho_e_ignorada():
    assert itens_das_paginas([(600, [w("10001", 21, 80), w("A", 50, 80)])]) == []

def test_pdf_que_nao_e_catalogo(tmp_path):
    # PDF qualquer feito com reportlab (ex.: texto "Relatório") → ErroDeFormato
    ...
    with pytest.raises(ErroDeFormato, match="não parece o catálogo da Elétrica Aricanduva"):
        ler_catalogo_aricanduva(p)

def test_arquivo_que_nao_e_pdf(tmp_path):
    p = tmp_path / "x.pdf"; p.write_text("não sou pdf")
    with pytest.raises(ErroDeFormato, match="não parece o catálogo"):
        ler_catalogo_aricanduva(p)

def test_codigo_repetido_fica_o_primeiro(monkeypatch, tmp_path):
    # monkeypatch de itens_das_paginas/abertura não é obrigatório; aceitável testar via
    # uma função auxiliar que monta o dict a partir da lista de itens.
    ...
```

(Os `...` são do implementador: montar o PDF com reportlab, e a forma de testar o primeiro-vence.)

- [ ] **Step 2: Rodar e ver falhar** — `python -m pytest tests/test_catalogo_aricanduva.py -q` → ImportError.
- [ ] **Step 3: Implementar o módulo e os campos de `ItemTabela`; acrescentar `pdfplumber` ao `requirements.txt`**
- [ ] **Step 4: Rodar todos os testes** — `python -m pytest -q` → todos passam.
- [ ] **Step 5: Commit** — `git commit -m "feat: leitor do catálogo PDF da Elétrica Aricanduva"`

---

### Task 3: Leitura da tabela por fornecedor, código normalizado e conferência do fornecedor

**Files:**
- Modify: `alteratac/leitores.py`
- Test: `tests/test_leitores.py`, `tests/conftest.py` (fixtures novas se precisar)

**Interfaces:**
- Consumes: `ler_catalogo_aricanduva(caminho) -> dict[str, ItemTabela]` (Tarefa 2; importar dentro da função para o programa abrir rápido), `ler_tabela_cl`.
- Produces:
  - `normalizar_codigo(texto: str) -> str` (regras nas Global Constraints).
  - `ItemCompra` ganha `fornecedor: str = ""` (no fim, com padrão); `ler_compras` preenche com a coluna `FORNECEDOR` quando existe (coluna opcional) e usa `normalizar_codigo` no `nro`.
  - `@dataclass class Tabela: fornecedor: str; itens: dict[str, ItemTabela]`.
  - `fornecedor_do_arquivo(caminho) -> str`: `"Casa do Lojista"` ou `"Elétrica Aricanduva"` pela extensão; outra extensão → `ErroDeFormato("<nome>: formato não reconhecido. Use a tabela da Casa do Lojista (.xlsx) ou o catálogo da Elétrica Aricanduva (.pdf).")`.
  - `ler_tabela(caminho) -> Tabela`.
  - `conferir_fornecedor(tabela: Tabela, compras: list[ItemCompra], caminho_compras) -> None`: se algum `fornecedor` não vazio, sem acento e em maiúsculas, não contém a palavra-chave do fornecedor da tabela → `ErroDeFormato(f"A planilha de compras {nome} é do fornecedor {valor}, mas a tabela escolhida é da {tabela.fornecedor}. Escolha os arquivos do mesmo fornecedor.")` (valor = o primeiro que não bate, como está no arquivo).

- [ ] **Step 1: Escrever os testes que falham**

```python
@pytest.mark.parametrize("entrada,saida", [("047016", "47016"), ("1141", "01141"), (" 25066 ", "25066"),
    ("8177 siemens", "08177"), ("SD132A10M", "SD132A10M"), ("", ""), ("  ", "")])
def test_normalizar_codigo(entrada, saida):
    assert normalizar_codigo(entrada) == saida

def test_compras_codigo_6_digitos_e_fornecedor(tmp_path):
    # CSV com FORNECEDOR "COMERCIAL ELETRICA ARICANDUVA" e NRO "047016"
    (c,) = ler_compras(p)
    assert c.nro == "47016" and c.fornecedor == "COMERCIAL ELETRICA ARICANDUVA"

def test_compras_sem_coluna_fornecedor(tmp_path):
    # CSV sem a coluna FORNECEDOR → lê normalmente, fornecedor == ""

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
    # monkeypatch alteratac.catalogo_aricanduva.ler_catalogo_aricanduva → {"47016": item}
    t = ler_tabela(tmp_path / "catalogo.pdf")
    assert t.fornecedor == "Elétrica Aricanduva" and "47016" in t.itens

def test_conferir_fornecedor():
    tab = Tabela("Elétrica Aricanduva", {})
    conferir_fornecedor(tab, [compra(fornecedor="Comercial Elétrica Aricanduva"), compra(fornecedor="")], "c.csv")
    with pytest.raises(ErroDeFormato, match="CASA DO LOJISTA ATAC. M.C LTDA.*Elétrica Aricanduva"):
        conferir_fornecedor(tab, [compra(fornecedor="CASA DO LOJISTA ATAC. M.C LTDA")], "c.csv")
    conferir_fornecedor(Tabela("Casa do Lojista", {}), [compra(fornecedor="CASA DO LOJISTA ATAC. M.C LTDA")], "c.csv")
```

(`compra(...)` = ajudante local que monta `ItemCompra`.) O teste antigo `test_compras_nro_zfill` continua passando (`"1141"` → `"01141"`).

- [ ] **Step 2: Rodar e ver falhar** — `python -m pytest tests/test_leitores.py -q`.
- [ ] **Step 3: Implementar**
- [ ] **Step 4: Rodar todos os testes** — `python -m pytest -q` → todos passam.
- [ ] **Step 5: Commit** — `git commit -m "feat: tabela por fornecedor, código sem zeros à esquerda e conferência do fornecedor"`

---

### Task 4: PDF com o nome do fornecedor, seção e promoção

**Files:**
- Modify: `alteratac/relatorio_pdf.py`
- Test: `tests/test_relatorio_pdf.py`

**Interfaces:**
- Consumes: `ItemTabela.secao`, `ItemTabela.promo` (Tarefa 2).
- Produces: `gerar_pdf(resultado, data_alteracao, arquivos, saida, fornecedor: str = "Casa do Lojista") -> Path` (parâmetro novo no fim, com padrão).

Mudanças:
- Todo texto fixo "Casa do Lojista" (título, subtítulo, quadro explicativo, cabeçalho "Produto (tabela …)", seção "Sem preço", rodapé, `title` do documento) passa a usar `fornecedor`. No cabeçalho da coluna de produto: `"Produto (tabela Casa do Lojista)"` para a Casa e `"Produto (catálogo Elétrica Aricanduva)"` para a Aricanduva; subtítulo `"Tabela: …"` vira `"Catálogo: …"` para a Aricanduva.
- Célula do produto: depois de `cód. … · unidade`, acrescentar ` · {secao}` quando `item.secao` não for vazio.
- Valor novo: quando `item.promo` existir, linha cinza `promo à vista {br(promo / fator)}` (3 casas se < 1), depois da linha da conta `preço ÷ fator`.
- Quadro explicativo ganha (para todos): "Zeros à esquerda do NRO_FABRICANTE são ignorados (047016 = 47016). Rolo de cabo sem metragem na descrição foi considerado de 100 m." e, só quando houver algum item com promo: "O valor novo usa o preço normal; a promoção à vista aparece só como referência."

- [ ] **Step 1: Escrever os testes que falham**

```python
def test_fornecedor_no_titulo_e_rodape(tmp_path):
    t = texto_forn(tmp_path, Resultado([linha()], [], [], [], 1), "Elétrica Aricanduva")
    assert "Divergência de custo — Elétrica Aricanduva" in t
    assert "FIC x Elétrica Aricanduva" in t
    assert "Casa do Lojista" not in t

def test_padrao_continua_casa_do_lojista(tmp_path):
    assert "Divergência de custo — Casa do Lojista" in texto(tmp_path, Resultado([linha()], [], [], [], 1))

def test_secao_e_promo(tmp_path):
    l = linha(preco=394.206, fator=100, custo=3.71)
    l.item.secao, l.item.promo = "ABRACADEIRA D", 370.554
    t = texto_forn(tmp_path, Resultado([l], [], [], [], 1), "Elétrica Aricanduva")
    assert "ABRACADEIRA D" in t and "promo à vista 3,71" in t
    assert "preço normal" in t

def test_nota_zeros_e_rolo(tmp_path):
    t = texto(tmp_path, Resultado([linha()], [], [], [], 1))
    assert "047016 = 47016" in t and "100 m" in t
```

(`texto_forn` = como `texto`, passando `fornecedor`.) Extração de texto do pypdf pode quebrar linhas: compare com o texto sem quebras (`" ".join(t.split())`) quando preciso.

- [ ] **Step 2: Rodar e ver falhar** — `python -m pytest tests/test_relatorio_pdf.py -q`.
- [ ] **Step 3: Implementar**
- [ ] **Step 4: Rodar todos os testes** — `python -m pytest -q` → todos passam.
- [ ] **Step 5: Commit** — `git commit -m "feat: relatório com o nome do fornecedor, seção e promoção do catálogo"`

---

### Task 5: Janela, processamento em segundo plano, README e build

**Files:**
- Modify: `alteratac/app.py`
- Modify: `README.md`
- Modify: `.github/workflows/build-windows.yml` (só se a build precisar de opção nova para pdfplumber)
- Test: `tests/test_app_funcoes.py`

**Interfaces:**
- Consumes: `ler_tabela -> Tabela`, `conferir_fornecedor`, `fornecedor_do_arquivo` (Tarefa 3); `gerar_pdf(..., fornecedor=)` (Tarefa 4).
- Produces: `processar(tabela, compras, sistema, data, saida) -> Resultado` (mesma assinatura): lê a tabela com `ler_tabela`, confere o fornecedor (antes de comparar), passa `fornecedor=` ao `gerar_pdf`. `nome_relatorio(fornecedor: str, ddmm: str) -> str` = `f"Divergencia de custo {fornecedor sem acento} {ddmm}.pdf"` (ex.: `"Divergencia de custo Eletrica Aricanduva 08-12.pdf"`, `"Divergencia de custo Casa do Lojista 05-12.pdf"`).

Janela:
- Rótulo do primeiro campo: `"Tabela do fornecedor (Casa do Lojista .xlsx ou Elétrica Aricanduva .pdf):"`; tipos do diálogo: `[("Tabela ou catálogo", "*.xlsx *.xlsm *.pdf"), ("Todos os arquivos", "*.*")]`.
- Nome sugerido do relatório com `nome_relatorio(fornecedor_do_arquivo(tabela), ddmm)`; se a extensão não for reconhecida, mostrar o erro antes de abrir o diálogo de salvar.
- `processar` roda numa `threading.Thread` (daemon); a janela não chama Tk fora da thread principal: o resultado (ou a exceção) volta por uma fila lida com `raiz.after(150, …)`. Enquanto roda: botão "Gerar relatório" desabilitado e texto `"Gerando relatório… o catálogo em PDF leva cerca de 30 segundos."` no rótulo de resumo. Tratamento de erros igual ao atual (ErroDeFormato, OSError, Exception → messagebox), com o botão reabilitado em todos os casos.

README: dizer que o campo da tabela aceita o .xlsx da Casa do Lojista e o .pdf da Elétrica Aricanduva, que a planilha de compras precisa da coluna NRO_FABRICANTE (FORNECEDOR opcional, usada para conferir) e que o catálogo em PDF leva uns 30 s.

Build: `pdfplumber` entra pelo `requirements.txt` (Tarefa 2). Acrescentar opções ao PyInstaller só se a análise mostrar necessidade (pdfplumber não importa `pypdfium2` para extrair palavras). Não rodar o .exe em lugar nenhum.

- [ ] **Step 1: Escrever os testes que falham**

```python
def test_nome_relatorio():
    assert nome_relatorio("Elétrica Aricanduva", "08-12") == "Divergencia de custo Eletrica Aricanduva 08-12.pdf"
    assert nome_relatorio("Casa do Lojista", "05-12") == "Divergencia de custo Casa do Lojista 05-12.pdf"

def test_processar_aricanduva(monkeypatch, tmp_path):
    # monkeypatch ler_catalogo_aricanduva → {"47016": ItemTabela("47016", "ABRACADEIRA PRETA A 1/2", "PC", 1.021, secao="ABRAC", promo=0.96)}
    # compras CSV com FORNECEDOR "COMERCIAL ELETRICA ARICANDUVA" e NRO "047016", custo "0,98"
    r = processar(tmp_path / "catalogo.pdf", compras, None, "08/12/2026", tmp_path / "r.pdf")
    assert len(r.divergentes) == 1 and r.divergentes[0].nro == "47016"
    assert "Elétrica Aricanduva" in texto_do_pdf(tmp_path / "r.pdf")

def test_processar_fornecedor_trocado(xlsx_tabela, tmp_path):
    # compras com FORNECEDOR "COMERCIAL ELETRICA ARICANDUVA" + tabela .xlsx da Casa
    with pytest.raises(ErroDeFormato, match="mesmo fornecedor"):
        processar(xlsx_tabela, compras, None, "05/12/2026", tmp_path / "r.pdf")
    assert not (tmp_path / "r.pdf").exists()
```

- [ ] **Step 2: Rodar e ver falhar** — `python -m pytest tests/test_app_funcoes.py -q`.
- [ ] **Step 3: Implementar `processar`, `nome_relatorio`, a janela, o README**
- [ ] **Step 4: Rodar todos os testes e conferir que o módulo importa sem Tk** — `python -m pytest -q` → todos passam; `python -c "import alteratac.app"` sem erro.
- [ ] **Step 5: Commit** — `git commit -m "feat: janela aceita o catálogo da Aricanduva e gera o relatório em segundo plano"`
