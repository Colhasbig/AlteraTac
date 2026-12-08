# AlteraTac Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Programa Windows que compara a tabela da Casa do Lojista com o custo do sistema da FIC, ligando por código, e gera um PDF de divergências.

**Architecture:** Lógica pura em `alteratac/` (leitores → comparar → relatorio_pdf), sem depender da janela; `app.py` é uma janela Tkinter fina por cima. Protótipo validado em `relatorio/relatorio_por_codigo.py` (fora do repo) serve de referência de regras e layout.

**Tech Stack:** Python 3.12, openpyxl, reportlab, tkinter, pytest, PyInstaller (GitHub Actions windows-latest).

**Spec:** `docs/superpowers/specs/2026-12-05-alteratac-design.md`

## Global Constraints

- Ligação só por código: `Cód. Interno` → custo; `NRO_FABRICANTE` (zfill 5) → código da tabela. Nunca por nome.
- Tabela CL: código `[0:5]`, descrição `[6:42]`, unidade `[46:49]`, preço `[49:68]` (ponto decimal).
- CSVs: separador `;`, vírgula decimal, UTF-8 com BOM; aceitar Latin-1 como alternativa.
- Igual quando |dif| < 0,05%; "Conferir embalagem" quando |dif| > 100%.
- Valores no PDF em formato brasileiro (1.234,56); A4 deitado.
- Textos da interface e do PDF em português.

## Review Focus

1. CSV salvo pelo Excel em Latin-1 (acentos em "Cód.") → deve ler igual. Teste em Task 1.
2. Coluna obrigatória faltando → `ErroDeFormato` com nome do arquivo e da coluna, não traceback. Teste em Task 1.
3. Custo atual zero ou vazio → produto vai para "Sem preço"/motivo "custo zero", sem divisão por zero. Teste em Task 2.
4. NRO_FABRICANTE com espaços ou já com 5 dígitos (`" 1141 "`, `"01141"`) → mesmo produto. Teste em Task 2.
5. Nome de arquivo sem data (`tabela.xlsx`) → data de hoje. Teste em Task 4.

---

### Task 1: Leitores dos arquivos

**Files:**
- Create: `pyproject.toml`, `requirements.txt` (openpyxl, reportlab), `alteratac/__init__.py`, `alteratac/leitores.py`
- Test: `tests/test_leitores.py`, `tests/conftest.py` (gera arquivos de exemplo em `tmp_path`)

**Interfaces:**
- Produces:
  - `class ErroDeFormato(Exception)`
  - `@dataclass ItemTabela(codigo: str, descricao: str, unidade: str, preco: float)`
  - `@dataclass ItemCompra(cod_interno: str, unidade: str, descricao: str, custo: float, nro: str)` — `nro` já `strip().zfill(5)`, `""` se vazio
  - `ler_tabela_cl(caminho) -> dict[str, ItemTabela]`
  - `ler_compras(caminho) -> list[ItemCompra]`
  - `ler_sistema(caminho) -> dict[str, float]` (Cód. Produto → Custo)

- [ ] **Step 1: Testes** — `test_tabela_largura_fixa`: linha `'88350 ABAFADOR ACOPLAR SUZUKA2 BLACK         1 PC            88.900   FERRAGENS '` → `codigo=="88350"`, `preco==88.9`, `unidade=="PC"`. `test_compras_nro_zfill`: NRO `"1141"` → `"01141"`; `test_compras_latin1`: mesmo CSV salvo em cp1252 lê igual; `test_coluna_faltando`: CSV sem `NRO_FABRICANTE` → `ErroDeFormato` cuja mensagem contém o nome do arquivo e `NRO_FABRICANTE`; `test_sistema_custo`: `"0,113"` → `0.113`.
- [ ] **Step 2:** `pytest tests/test_leitores.py -v` → FAIL (módulo não existe).
- [ ] **Step 3:** Implementar em `alteratac/leitores.py` (decodifica `utf-8-sig`, cai para `cp1252`; `csv.DictReader(delimiter=';')`; colunas pelo nome do cabeçalho).
- [ ] **Step 4:** `pytest tests/test_leitores.py -v` → PASS.
- [ ] **Step 5:** `git commit -m "feat: leitores da tabela CL, compras e sistema"`

### Task 2: Comparação por código

**Files:**
- Create: `alteratac/comparar.py`
- Test: `tests/test_comparar.py`

**Interfaces:**
- Consumes: Task 1 dataclasses.
- Produces:
  - `fatores_embalagem(desc_fic: str, un_fic: str, item: ItemTabela) -> set[float]` (regras da seção 7 do spec)
  - `@dataclass Linha(cod_interno, nome_fic, nro, custo, origem_custo: str, item: ItemTabela|None, fator: float, valor_novo: float|None, dif: float|None, motivo: str)`
  - `@dataclass Resultado(divergentes: list[Linha], iguais: list[Linha], conferir: list[Linha], sem_preco: list[Linha], total: int)` — `divergentes` ordenado por `dif` decrescente
  - `comparar(compras, tabela, sistema: dict|None) -> Resultado`

- [ ] **Step 1: Testes** — `test_cento`: unidade `CE`, preço 12,00, custo 0,113 → fator 100, dif ≈ +6,2%. `test_rolo_metros`: FIC `MT`, desc fornecedor `"FIO TV COAX.RG06 67% BC MEGA  300MT"`, 547,20, custo 1,55 → fator 300. `test_pacote_fic`: FIC `"BUCHA ... PCTE 10"`, fornecedor `"... C/500"` 21,90, custo 0,39 → fator 50. `test_igual`: dif 0 → em `iguais`. `test_conferir`: dif > 100% → `conferir`. `test_sem_nro` e `test_codigo_ausente` → `sem_preco` com motivos `"sem código do fornecedor"` / `"código não está na tabela"`. `test_custo_zero` → `sem_preco`, motivo `"custo zero no sistema"`. `test_custo_do_sistema_tem_prioridade` e fallback com `origem_custo=="planilha de compras"`. `test_nro_com_espacos`.
- [ ] **Step 2:** `pytest tests/test_comparar.py -v` → FAIL.
- [ ] **Step 3:** Implementar; escolha do fator = `min(fatores, key=lambda k: abs(preco/k - custo))`.
- [ ] **Step 4:** `pytest -v` → PASS.
- [ ] **Step 5:** `git commit -m "feat: comparação por código com conversão de embalagem"`

### Task 3: Relatório PDF

**Files:**
- Create: `alteratac/relatorio_pdf.py`, `alteratac/fontes/` (DejaVuSansCondensed + Bold, licença livre)
- Test: `tests/test_relatorio_pdf.py` (lê texto com `pypdf`, dependência só de teste)

**Interfaces:**
- Consumes: `Resultado` (Task 2).
- Produces: `gerar_pdf(resultado: Resultado, data_alteracao: str, arquivos: dict[str,str], saida: Path) -> Path`; `br(x: float, casas=2) -> str`.

- [ ] **Step 1: Testes** — `test_br`: `br(1234.5)=="1.234,50"`. `test_pdf_contem`: PDF de um `Resultado` com 1 divergente (+10%), 1 sem preço → texto contém `"Divergência de custo"`, a data, `"+10,0%"`, o nome do fornecedor e `"Sem preço na tabela"`. `test_fator_mostrado`: linha com fator 100 → texto contém `"÷ 100"`.
- [ ] **Step 2:** rodar → FAIL.
- [ ] **Step 3:** Portar o layout do protótipo (cabeçalho, quadro explicativo, resumo, tabelas, rodapé com página); fontes carregadas de `alteratac/fontes` via `importlib.resources`.
- [ ] **Step 4:** rodar → PASS; gerar o PDF com os arquivos reais de 05/12 e conferir 166 divergentes / 40 iguais / 29 sem preço / 1 conferir.
- [ ] **Step 5:** `git commit -m "feat: relatório PDF"`

### Task 4: Janela do aplicativo

**Files:**
- Create: `alteratac/app.py`, `alteratac/__main__.py`, `alteratac/config.py`
- Test: `tests/test_app_funcoes.py`

**Interfaces:**
- Consumes: Tasks 1–3.
- Produces: `data_do_nome(nome: str, hoje: date) -> str` (`"..._05-12.xlsx"` → `"05/12/<ano de hoje>"`; sem data → hoje); `carregar_config() -> dict`, `salvar_config(d: dict)` em `%APPDATA%\AlteraTac\config.json` (fallback `~/.alteratac`); `main()`.

- [ ] **Step 1: Testes** — `test_data_do_nome` (`"casa_do_lojista_tabela_05-12.xlsx"`, hoje 08/12/2026 → `"05/12/2026"`), `test_data_sem_nome` → hoje, `test_config_roundtrip` (com `APPDATA` apontado para `tmp_path`).
- [ ] **Step 2:** rodar → FAIL.
- [ ] **Step 3:** Implementar funções e a janela: 3 seletores (sistema marcado "opcional"), campo data, botão "Gerar relatório", área de resumo, botão "Abrir PDF" (`os.startfile`); `ErroDeFormato` vira `messagebox.showerror`.
- [ ] **Step 4:** `pytest -v` → PASS; `python -c "import alteratac.app"` sem erro.
- [ ] **Step 5:** `git commit -m "feat: janela do aplicativo"`

### Task 5: Instalador e documentação

**Files:**
- Create: `.github/workflows/build-windows.yml`, `alteratac.spec` (ou flags PyInstaller), `README.md`, `.gitignore`

- [ ] **Step 1:** Workflow: em push de tag `v*` e manual (`workflow_dispatch`), `windows-latest`, Python 3.12, instala deps, roda `pytest`, `pyinstaller --onefile --windowed --name AlteraTac --add-data "alteratac/fontes;alteratac/fontes" alteratac/__main__.py`, publica `dist/AlteraTac.exe` como artefato.
- [ ] **Step 2:** README em português: o que faz, quais arquivos exportar, como rodar (`python -m alteratac`), como baixar o .exe pelo GitHub Actions.
- [ ] **Step 3:** `pytest -v` → PASS.
- [ ] **Step 4:** `git commit -m "build: instalador Windows e README"`
