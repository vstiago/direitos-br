# ETL Isolado — Catálogo Offline Saúde (`ANVISA` + `CNES`)

Esta pasta contém o pipeline mensal de engenharia de dados que compila bases públicas abertas do Ministério da Saúde / DATASUS e da ANVISA em um banco SQLite compacto e indexado (`saude.sqlite.gz` + `manifest.json`), publicado separadamente nos Releases do GitHub sob tags `data-saude-YYYY-MM`.

## Princípios de Isolamento

- **Fora da wheel PyPI (`src/direitos_br`):** nada sob `etl/` entra no pacote core nem exige download em quem usa apenas regras determinísticas (Farmácia Popular / RENAME / Falta no SUS) ou a Calculadora Web no GitHub Pages.
- **Desacoplado do CI Core (`.github/workflows/ci.yml`):** mudanças temporárias nos portais externos (`dados.anvisa.gov.br` ou `dadosabertos.saude.gov.br` / S3 DATASUS) nunca quebram os testes unitários nem o deploy Web.

## Fontes Públicas Oficiais

1. **ANVISA — Medicamentos Regularizados (`DADOS_ABERTOS_MEDICAMENTOS.csv`):**
   - URL: `https://dados.anvisa.gov.br/dados/DADOS_ABERTOS_MEDICAMENTOS.csv`
   - Filtra registros válidos/ativos e indexa `principio_ativo_norm`, `nome_produto_norm`, `categoria_norm` (`GENERICO`, `SIMILAR`, `NOVO`, etc.) e `numero_registro`.
2. **DATASUS / CNES — Estabelecimentos Públicos/SUS:**
   - URL primária: `https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/CNES/cnes_estabelecimentos_csv.zip`
   - Fallback UBS: `https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/CNES/Unidades_Basicas_Saude-UBS_csv.zip`
   - Filtra estabelecimentos ativos SUS relevantes ao cidadão (códigos RNDS `01`, `02`, `04`, `05`, `07`, `15`, `20`, `21`, `43`, `70`, `72`, `73`: UBS, UPA, CAPS, Farmácia SUS, Policlínica, Pronto Socorro e Hospitais), com coordenadas validadas dentro do território brasileiro.

## Execução Manual

```bash
uv run python -m etl.saude.build \
  --output-dir dist_saude \
  --snapshot-tag data-saude-2026-12 \
  --min-anvisa-rows 1000 \
  --min-cnes-rows 5000
```

Para compilar localmente usando arquivos já baixados (modo offline):

```bash
uv run python -m etl.saude.build \
  --output-dir dist_saude \
  --snapshot-tag data-saude-local \
  --anvisa-csv ./DADOS_ABERTOS_MEDICAMENTOS.csv \
  --cnes-input ./cnes_estabelecimentos_csv.zip
```
