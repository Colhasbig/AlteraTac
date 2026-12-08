"""Janela do AlteraTac (Tkinter) e o pipeline de processamento."""
import os
import re
import webbrowser
from datetime import date, datetime
from pathlib import Path

from alteratac.comparar import Resultado, comparar
from alteratac.config import carregar_config, salvar_config
from alteratac.leitores import ErroDeFormato, ler_compras, ler_sistema, ler_tabela_cl
from alteratac.relatorio_pdf import gerar_pdf

TITULO = "AlteraTac — Divergência de custo"


def data_do_nome(nome: str, hoje: date) -> str:
    """Extrai dd-mm (ou dd_mm, dd.mm) do nome do arquivo; sem data válida, usa hoje."""
    for m in re.finditer(r"(?<!\d)(\d{1,2})[-_.](\d{1,2})(?!\d)", nome):
        try:
            d = date(hoje.year, int(m.group(2)), int(m.group(1)))
            if (d - hoje).days > 31:  # ex.: tabela "28-12" aberta em janeiro
                d = date(hoje.year - 1, int(m.group(2)), int(m.group(1)))
        except ValueError:
            continue
        return d.strftime("%d/%m/%Y")
    return hoje.strftime("%d/%m/%Y")


def validar_data(texto: str) -> bool:
    if not re.fullmatch(r"\d{2}/\d{2}/\d{4}", texto.strip()):
        return False
    try:
        datetime.strptime(texto.strip(), "%d/%m/%Y")
    except ValueError:
        return False
    return True


def processar(tabela: Path, compras: Path, sistema: Path | None, data: str,
              saida: Path) -> Resultado:
    """Lê os arquivos, compara e grava o PDF em `saida`."""
    tab = ler_tabela_cl(tabela)
    comp = ler_compras(compras)
    sis = ler_sistema(sistema) if sistema else None
    resultado = comparar(comp, tab, sis)
    arquivos = {"tabela": Path(tabela).name, "compras": Path(compras).name}
    if sistema:
        arquivos["sistema"] = Path(sistema).name
    saida = Path(saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    gerar_pdf(resultado, data, arquivos, saida)
    return resultado


def resumo(r: Resultado) -> str:
    sobem = sum(1 for l in r.divergentes if l.dif > 0)
    caem = sum(1 for l in r.divergentes if l.dif < 0)
    return (f"Relatório gerado: {len(r.divergentes)} produtos com custo divergente "
            f"({sobem} subiram, {caem} caíram), {len(r.iguais)} iguais, "
            f"{len(r.sem_preco)} sem preço, {len(r.conferir)} para conferir embalagem.")


def abrir_arquivo(caminho: Path) -> None:
    if hasattr(os, "startfile"):
        os.startfile(str(caminho))  # type: ignore[attr-defined]
    else:
        webbrowser.open(Path(caminho).resolve().as_uri())


def main() -> None:
    import sys
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    cfg = carregar_config()
    raiz = tk.Tk()
    raiz.title(TITULO)
    raiz.minsize(640, 360)
    quadro = ttk.Frame(raiz, padding=12)
    quadro.pack(fill="both", expand=True)
    quadro.columnconfigure(1, weight=1)

    vars_ = {k: tk.StringVar() for k in ("tabela", "compras", "sistema")}
    var_data = tk.StringVar(value=date.today().strftime("%d/%m/%Y"))
    var_resumo = tk.StringVar(value="")
    estado = {"pdf": None}

    tipos_planilha = [("Planilha Excel", "*.xlsx"), ("Todos os arquivos", "*.*")]
    tipos_csv = [("Arquivo CSV", "*.csv"), ("Todos os arquivos", "*.*")]
    seletores = [
        ("tabela", "Tabela do fornecedor (Casa do Lojista):", "pasta_tabela", tipos_planilha),
        ("compras", "Planilha de compras (CSV):", "pasta_compras", tipos_csv),
        ("sistema", "Custos do sistema (CSV) — opcional:", "pasta_sistema", tipos_csv),
    ]

    def escolher(chave, pasta_chave, tipos):
        inicial = cfg.get(pasta_chave) or str(Path.home())
        if not Path(inicial).is_dir():
            inicial = str(Path.home())
        caminho = filedialog.askopenfilename(initialdir=inicial, filetypes=tipos,
                                             title="Escolher arquivo")
        if not caminho:
            return
        vars_[chave].set(caminho)
        cfg[pasta_chave] = str(Path(caminho).parent)
        if chave == "tabela":
            var_data.set(data_do_nome(Path(caminho).name, date.today()))

    for i, (chave, rotulo, pasta_chave, tipos) in enumerate(seletores):
        ttk.Label(quadro, text=rotulo).grid(row=i * 2, column=0, columnspan=3, sticky="w",
                                            pady=(8, 0))
        ttk.Entry(quadro, textvariable=vars_[chave]).grid(row=i * 2 + 1, column=0,
                                                          columnspan=2, sticky="ew")
        ttk.Button(quadro, text="Escolher...",
                   command=lambda c=chave, p=pasta_chave, t=tipos: escolher(c, p, t)
                   ).grid(row=i * 2 + 1, column=2, padx=(6, 0))

    ttk.Label(quadro, text="Data da alteração (dd/mm/aaaa):").grid(
        row=6, column=0, sticky="w", pady=(12, 0))
    ttk.Entry(quadro, textvariable=var_data, width=14).grid(row=6, column=1, sticky="w",
                                                            pady=(12, 0))

    def gerar():
        tabela = vars_["tabela"].get().strip()
        compras = vars_["compras"].get().strip()
        sistema = vars_["sistema"].get().strip()
        if not tabela or not compras:
            messagebox.showerror(TITULO, "Escolha a tabela do fornecedor e a planilha de compras.")
            return
        data = var_data.get().strip()
        if not validar_data(data):
            messagebox.showerror(TITULO, "Data inválida. Use o formato dd/mm/aaaa.")
            return
        ddmm = data[:5].replace("/", "-")
        pasta_saida = cfg.get("pasta_saida") or str(Path(tabela).parent)
        if not Path(pasta_saida).is_dir():
            pasta_saida = str(Path(tabela).parent)
        destino = filedialog.asksaveasfilename(
            title="Salvar relatório", defaultextension=".pdf",
            initialdir=pasta_saida,
            initialfile=f"Divergencia de custo Casa do Lojista {ddmm}.pdf",
            filetypes=[("PDF", "*.pdf")])
        if not destino:
            return
        estado["pdf"] = None
        var_resumo.set("")
        botao_abrir.config(state="disabled")
        try:
            r = processar(Path(tabela), Path(compras), Path(sistema) if sistema else None,
                          data, Path(destino))
        except ErroDeFormato as e:
            messagebox.showerror(TITULO, str(e))
            return
        except OSError as e:
            messagebox.showerror(
                TITULO, "Não foi possível ler ou gravar um arquivo. Verifique se ele existe "
                        f"e não está aberto em outro programa.\n\nDetalhe: {e}")
            return
        except Exception as e:  # num executável --windowed, uma exceção em callback do Tk some sem aviso; mostramos em diálogo
            messagebox.showerror(TITULO, f"Erro inesperado: {e}")
            return
        cfg["pasta_saida"] = str(Path(destino).parent)
        try:
            salvar_config(cfg)
        except OSError:
            pass
        estado["pdf"] = Path(destino)
        var_resumo.set(resumo(r))
        botao_abrir.config(state="normal")

    def abrir():
        if estado["pdf"]:
            try:
                abrir_arquivo(estado["pdf"])
            except OSError as e:
                messagebox.showerror(TITULO, f"Não foi possível abrir o PDF: {e}")

    botoes = ttk.Frame(quadro)
    botoes.grid(row=7, column=0, columnspan=3, sticky="w", pady=(16, 0))
    ttk.Button(botoes, text="Gerar relatório", command=gerar).pack(side="left")
    botao_abrir = ttk.Button(botoes, text="Abrir PDF", command=abrir, state="disabled")
    botao_abrir.pack(side="left", padx=(8, 0))
    ttk.Label(quadro, textvariable=var_resumo, wraplength=600, justify="left").grid(
        row=8, column=0, columnspan=3, sticky="w", pady=(16, 0))

    def fechar():
        try:
            salvar_config(cfg)
        except OSError:
            pass
        raiz.destroy()

    raiz.protocol("WM_DELETE_WINDOW", fechar)
    raiz.mainloop()
