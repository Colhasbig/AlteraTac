# AlteraTac — Design

Data: 05/12/2026 · revisado em 08/12/2026
Status: aprovado

## 1. Para que serve

A FIC Materiais Elétricos recebe periodicamente a tabela de preços do atacadista
Casa do Lojista e precisa saber quais produtos que compra desse fornecedor estão com
o custo desatualizado no sistema e quanto mudaram. O AlteraTac é um programa para
Windows: o usuário escolhe as planilhas, informa a data da alteração e recebe um PDF
com as divergências de custo.

## 2. Objetivos

- Ler a tabela da Casa do Lojista (.xlsx), a planilha de compras da FIC na Casa do
  Lojista (.csv) e, opcionalmente, a exportação de produtos do sistema (.csv).
- Ligar os produtos **só por código** (nunca pelo nome).
- Converter o preço do fornecedor para a unidade da FIC quando a embalagem difere.
- Gerar o PDF com: nome do produto na tabela do fornecedor, data da alteração, valor
  novo, custo atual e percentual de diferença.

## 3. Não objetivos

- Ligação por semelhança de nome (descartada a pedido do usuário em 08/12).
- Outros fornecedores (o leitor da tabela fica isolado para permitir isso depois).
- Alterar preços no sistema da FIC.

## 4. Anti-objetivos

- Um produto aparecer com o preço de outro.
- Diferença causada por embalagem (cento, caixa, rolo) aparecer como aumento real.

## 5. Entradas

### 5.1 Tabela da Casa do Lojista (.xlsx)
Uma coluna, texto de largura fixa. Posições: código `[0:5]`, descrição `[6:42]`,
unidade `[46:49]`, preço `[49:68]` (ponto decimal, 3 casas: `88.900` = R$ 88,90).

### 5.2 Planilha de compras na Casa do Lojista (.csv) — obrigatória
UTF-8 com BOM, `;`, vírgula decimal. Colunas usadas: `Cód. Interno`, `Unidade`,
`Descrição`, `Vl. Custo`, `NRO_FABRICANTE`. **NRO_FABRICANTE = código do produto na
tabela da Casa do Lojista** (completar com zeros à esquerda até 5 dígitos).

### 5.3 Exportação do sistema (.csv) — opcional
Colunas `Cód. Produto` e `Custo`. Quando informada, o custo atual vem dela, achado
pelo `Cód. Interno`; produtos que não estiverem nela usam o `Vl. Custo` da planilha de
compras, e o PDF diz quais.

## 6. Abordagens consideradas

| | Como liga | Resultado |
|---|---|---|
| Nome + conferência manual | semelhança de nome, usuário confirma | ~230 pares prováveis, trabalho manual, risco de erro |
| Nome + preço, só pares seguros | regras automáticas | 117 pares, deixava muita coisa de fora |
| **Código (escolhida)** | Cód. Interno → custo; NRO_FABRICANTE → tabela | 207 de 236 ligados sem dúvida |

## 7. Regras

- **Embalagem:** fatores possíveis = 1; 100 se a unidade do fornecedor for `CE`;
  N para cada `C/N` na descrição do fornecedor; N para `NMT` quando a unidade da FIC for
  `MT`. Se a descrição da FIC tiver `PCTE N`, todos os fatores são divididos por N.
  Vale o fator que deixa o preço unitário mais perto do custo atual; o PDF mostra a
  conta (`547,20 ÷ 300`).
- **Diferença** = (valor novo − custo atual) ÷ custo atual × 100. Igual quando |dif| < 0,05%.
- **Conferir embalagem:** |dif| > 100% mesmo após a conversão (ex.: fornecedor vende por KG).
- **Sem preço:** sem NRO_FABRICANTE, ou código ausente na tabela.

## 8. Relatório PDF (A4 deitado)

1. Cabeçalho com data da alteração e arquivos usados; quadro explicando a ligação.
2. Resumo: comprados, com preço, divergentes, subiram, caíram, iguais, sem preço,
   conferir embalagem; maior aumento e maior queda.
3. Tabela "Produtos com custo divergente", do maior aumento para a maior queda:
   Cód. interno · Produto (tabela fornecedor, com nome FIC abaixo) · Data da alteração ·
   Custo atual · Valor novo · Diferença.
4. "Conferir embalagem" e "Sem preço na tabela".

## 9. Aplicativo

- Janela única (Tkinter, já vem com o Python — decisão minha, mais simples que PySide6
  agora que não há tela de conferência): três seletores de arquivo (o terceiro
  opcional), campo de data preenchido pelo nome do arquivo (`05-12` → 05/12/ano atual),
  botão "Gerar relatório", resumo do resultado e opção de abrir o PDF.
- Lembra as últimas pastas usadas em `%APPDATA%\AlteraTac\config.json`.
- Erros de formato mostram mensagem clara (qual arquivo, qual coluna falta).

## 10. Tecnologia

Python 3.12, `openpyxl`, `reportlab`, `tkinter`; testes com `pytest`. Instalador
`AlteraTac.exe` gerado por PyInstaller num runner Windows do GitHub Actions.

## 11. Estrutura

```
alteratac/
  leitores.py      # tabela CL, planilha de compras, exportação do sistema
  comparar.py      # ligação por código, embalagem, diferença
  relatorio_pdf.py # PDF
  app.py           # janela Tkinter
  __main__.py
tests/
.github/workflows/build-windows.yml
```
