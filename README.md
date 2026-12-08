# AlteraTac

Ferramenta para Windows da FIC Materiais Elétricos. Ela compara a tabela de preços de um fornecedor (Casa do Lojista ou Elétrica Aricanduva) com os custos cadastrados na FIC e gera um PDF com os produtos cujo custo mudou. A ligação entre as duas bases é feita somente pelo código do produto.

## Arquivos necessários

1. **Tabela do fornecedor** — obrigatória. Aceita o `.xlsx` da Casa do Lojista ou o catálogo `.pdf` da Elétrica Aricanduva; o fornecedor é identificado pelo nome do arquivo e pela extensão. O catálogo em PDF leva cerca de 30 segundos para ser lido.
2. **Planilha de compras do fornecedor (.csv)** — obrigatória. Exportada do sistema, com as colunas `Cód. Interno`, `Unidade`, `Descrição`, `Vl. Custo` e `NRO_FABRICANTE`. O `NRO_FABRICANTE` é o código do produto na tabela do fornecedor. A coluna `FORNECEDOR` é opcional e, quando existe, é usada para conferir se a planilha é do mesmo fornecedor da tabela.
3. **Exportação de produtos do sistema (.csv)** — opcional. Com as colunas `Cód. Produto` e `Custo`. Quando informada, o custo atual vem dela; produtos que não estiverem nela usam o `Vl. Custo` da planilha de compras.

## Como usar

1. Abra o `AlteraTac.exe`.
2. Escolha cada arquivo com o botão "Escolher...". Ao escolher a tabela, a data da alteração é preenchida a partir do nome do arquivo (formato dd-mm), ou com a data de hoje se o nome não tiver data. Você pode corrigi-la (dd/mm/aaaa).
3. Clique em "Gerar relatório" e escolha onde salvar o PDF (o nome sugerido inclui o fornecedor).
4. O relatório é gerado em segundo plano e a janela continua responsiva. Quando terminar, aparece um resumo na janela. Clique em "Abrir PDF" para ver o relatório.

O programa lembra as últimas pastas usadas.

## Como ler o relatório

O PDF lista os produtos com custo divergente: código interno, produto, data da alteração, custo atual, valor novo e diferença em %.

- **Embalagem:** quando a tabela traz o preço por embalagem (cento, caixa C/N, rolo NMT), o valor é convertido para a unidade do sistema antes de comparar.
- **Conferir embalagem:** produtos em que, mesmo após a conversão, a diferença passa de 100%. Normalmente indica embalagem diferente da esperada; verifique manualmente.
- **Sem preço na tabela:** produtos da planilha de compras que não puderam ser comparados: sem `NRO_FABRICANTE`, código que não está na tabela do fornecedor ou com custo atual zero/vazio, ou com preço zero na tabela. O relatório informa o motivo.

## Baixar o AlteraTac.exe

- No GitHub: aba **Actions** → último build com sucesso → artefato **AlteraTac**.
- Quando houver uma versão publicada (tag), o `.exe` também fica em **Releases**.

O Windows SmartScreen pode exibir um aviso ao abrir o programa, porque o `.exe` não é assinado. Escolha "Mais informações" → "Executar assim mesmo".

## Rodar pelo código

Requer Python 3.12.

```
pip install -r requirements.txt
python -m alteratac
```

## Testes

```
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
```

## Gerar uma nova versão

```
git tag v0.1.0
git push --tags
```

O envio da tag dispara o workflow "Build Windows", que roda os testes, gera o `AlteraTac.exe` e o anexa a uma Release. O workflow também pode ser disparado manualmente na aba Actions.
