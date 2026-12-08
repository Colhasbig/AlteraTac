# AlteraTac — Catálogo da Elétrica Aricanduva

Data: 08/12/2026 · Status: aprovado · Complementa `2026-12-05-alteratac-design.md`

## Para que serve

A FIC também compra da Comercial Elétrica Aricanduva, que manda a lista de preços como
um catálogo em PDF (não em planilha). O AlteraTac passa a aceitar esse catálogo e gera o
mesmo relatório de divergência de custo, ligado **só por código**, como já faz com a Casa
do Lojista.

## Objetivos

- O campo "Tabela do fornecedor" aceita o `.xlsx` da Casa do Lojista **ou** o `.pdf` da
  Aricanduva; o programa reconhece sozinho qual é.
- Ligação: `NRO_FABRICANTE` da planilha de compras = código de 5 dígitos do catálogo,
  ignorando zeros à esquerda (`047016` = `47016`).
- Se a planilha de compras tiver a coluna `FORNECEDOR` e ela for de outro fornecedor que
  não o da tabela escolhida, o programa avisa e não gera o relatório.
- Novas conversões de embalagem, válidas para todos os fornecedores.
- PDF com o nome do fornecedor certo; para a Aricanduva mostra também a seção do
  catálogo e o preço promocional à vista (só referência).

## Não objetivos

- Ligação por nome (continua descartada).
- Outros fornecedores além dos dois.
- Usar o preço promocional como valor novo.

## Anti-objetivos

- O relatório da Casa do Lojista mudar de resultado com os arquivos reais atuais
  (166 divergentes, 40 iguais, 1 conferir, 29 sem preço).
- O programa travar ("Não respondendo") enquanto lê o catálogo (~20 s para 108 páginas).

## Abordagens

| | Como funciona | Troca |
|---|---|---|
| **Detectar pelo arquivo (escolhida)** | `.xlsx` → Casa do Lojista; `.pdf` → Aricanduva | Menos cliques, sem risco de escolher o fornecedor errado |
| Lista de fornecedores na tela | Usuário escolhe o fornecedor e depois o arquivo | Clique a mais e erro possível |

## Catálogo PDF (como ler)

Validado no catálogo de dezembro/2026 (108 páginas, 11.846 itens, 43 sem preço, nenhum
código repetido). O leitor já existe como protótipo (`parse_catalogo.py`):

- 3 colunas por página. Cada coluna começa no "C" de "Cód" do cabeçalho (fonte Burbank,
  9 pt), menos 4 pt. Palavras com x0 < 0 ou x1 > largura da página são ignoradas (texto
  duplicado fora da página).
- Só palavras em fonte Futura (itens) ou Helvetica (títulos de seção). Uma linha só de
  Helvetica é um título de seção; a seção vale até a próxima, atravessando colunas e
  páginas.
- Item começa numa linha cujo primeiro texto é um código de 5 dígitos a menos de 8 pt do
  início da coluna. Unidade a 118–132 pt; números a ≥ 130 pt são preços (normal e promo).
- Preço com ponto de milhar e 3 casas: `1.417.369` = R$ 1.417,369; `537.463` = R$ 537,463.
  Preços colados num token só (`1.417.3691.332.327`) são separados em dois.
- Linhas sem código continuam a descrição do item anterior.
- Arquivo PDF que não tem esse formato → aviso "não parece o catálogo da Elétrica
  Aricanduva".

## Regras de embalagem novas (somam às atuais)

- Unidade do fornecedor `CNT` = cento (fator 100), como `CE`; `MIL` = milheiro (1000).
- `C/ 50` (com espaço) e `C/10PÇS` (número colado em letras) também contam.
- `16PCS` / `16PÇS` na descrição do fornecedor = 16 unidades.
- FIC vende por metro (`MT`) e o fornecedor por rolo (`RL`): metragem da descrição
  (`300M`, `20MT`, `50MTS`) ou, sem metragem, rolo de 100 m.
- Descrição da FIC terminando em `C10`, `C/10`, `PCT 10`, ou contendo `PCTE 10`: a FIC
  vende pacote; os fatores divididos por N entram como candidatos a mais.
- Continua valendo: o fator escolhido é o que deixa o valor novo mais perto do custo.

## O que fica com o construtor

Nomes de funções e módulos, a mensagem exata de "processando", como rodar em segundo
plano no Tkinter, e as opções do PyInstaller para empacotar a leitura de PDF.
