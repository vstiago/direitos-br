# ETL Isolado — Snapshot Tarifário ANEEL (`aneel-tarifas-v1`)

Pipeline quinzenal isolado que compila tarifas homologadas da ANEEL (`B1`, `B2` e `A4` Verde/Azul), componentes `TUSD_FioB` e `CDE`, UFs atendidas (`PDD`) e horários de ponta curados (`postos_ponta.json`) em um único artefato compacto e determinístico (`aneel-tarifas.v1.json.gz`, teto `< 60 KB`, zero-float, Zero-PII, offline-first) compartilhado entre `direitos-br` e `campo-br`.

## Princípios de Isolamento e Segurança

- **Fora da wheel/sdist PyPI:** `etl/` e `pyarrow` ficam estritamente fora de `[project.dependencies]`, de `--group pages` e dos artefatos PyPI. Use `--group etl-aneel` somente no job ETL ou localmente quando precisar ler Parquet.
- **Zero-PII:** apenas CNPJ numérico de **14 dígitos** é aceito (`NumCPFCNPJ`/`NumCNPJDistribuidora`). Registros não vazios com 11 dígitos (CPF) ou formato inválido são descartados na ingestão.
- **Segurança HTTP:** requisições restritas a `https://` na allowlist `dadosabertos.aneel.gov.br`, com `follow_redirects=False`, validação de cada redirect hop-by-hop, timeouts e limite máximo de bytes em streaming.
- **Aritmética exata (zero-float):** todos os valores monetários são convertidos via `Decimal` (`ROUND_HALF_UP`) para inteiros escalados. Eventuais arredondamentos em valores com mais de 2 casas decimais em `R$/MWh` (ou `R$/kW`) são contabilizados em `sources.rounding_applied_count`.

## Fontes Públicas Oficiais (Licença ODbL)

Atribuição: dados abertos públicos da **ANEEL** (Agência Nacional de Energia Elétrica), licenciados sob **ODbL** (Open Database License).

1. **`tarifas-distribuidoras-energia-eletrica`** (`5a583f3e-1646-4f67-bf0f-69db4203e89e`):
   - Leitura preferencial em **CSV streaming** (o Parquet oficial costuma defasar semanas em relação ao CSV).
   - Filtros: `DscBaseTarifaria == "Tarifa de Aplicação"`, `DscSubGrupo in {"B1", "B2", "A4"}`, `SigAgenteAcessante == "Não se aplica"`.
2. **`componentes-tarifarias`** (`613e6b74-1a4b-4c48-a231-096815e96bd5`, anos `YYYY-1` e `YYYY`):
   - Estratégia híbrida: lê **Parquet em batches** (`pyarrow.parquet`, pushdown de colunas) quando `year < as_of.year` ou quando `last_modified` está a `<= 7 dias` do CSV; faz fallback automático para **CSV streaming** caso contrário (ou se `pyarrow` não estiver instalado).
   - De-para validado no **dry run ao vivo `52548479355`** (17 colunas em `componentes-tarifarias`: `DatGeracaoConjuntoDados`, `DscResolucaoHomologatoria`, `SigNomeAgente`, `NumCPFCNPJ`, `DatInicioVigencia`, `DatFimVigencia`, `DscBaseTarifaria`, `DscSubGrupoTarifario`, `DscModalidadeTarifaria`, `DscClasseConsumidor`, `DscSubClasseConsumidor`, `DscDetalheConsumidor`, `DscPostoTarifario`, `DscUnidade` [`R$/MWh`/`R$/kW`], `SigNomeAgenteAcessante`, `DscComponenteTarifario`, `VlrComponenteTarifario`). Em `tarifas-distribuidoras`, `DscUnidadeTerciaria` aparece sem prefixo (`MWh`, `kW`).
   - Matching auditável registrado em `sources.fio_b_components_matched` e `sources.cde_components_matched`:
     - `Fio B`: `TUSD_FioB` (confirmado no run `52548479355`).
     - `CDE`: soma apenas rótulos exatos (`TUSD_CDE` e `TE_CDE`, quando existir). No run `52548479355`, apenas **`TUSD_CDE`** existe como exato (`TE_CDE` aparece apenas como variantes `TE_CDE_COVID`, `TE_CDE_ELET`, `TE_CDE_GD`, além de `TUSD_CDE_COVID` — todas registradas em `sources.cde_components_ignored` sem dupla contagem). Como consequência conservadora, `b1.cde` reflete apenas `TUSD_CDE` exato (piso conservador, sem somar parcelas `TE_CDE_*` sobrepostas).
   - **Nota sobre `A4`:** `a4.verde.fio_b`/`cde` e `a4.azul.fio_b`/`cde` referem-se ao posto `fp` (fora ponta) em `R$/MWh` (fallback `na`, depois `p`), usando `scale_energy = 100000`.
3. **PDD — Plano de Desenvolvimento da Distribuição (`6838f13d-7ea5-4482-a2b9-1515fa56ef42`, `pdd-distribuicao-aneel.csv`, ODbL):**
   - Extrai apenas o array enxuto `ufs` por CNPJ (fallback por sigla) usando `SigAgente`, `NumCPFCNPJ` e `SigUF`.
   - **Por que substituiu `indqual-municipio`:** no run `52548479355`, `indqual.csv` retornou apenas `["DatGeracaoConjuntoDados", "IdeConjUnidConsumidoras", "CodMunicipio", "NomMunicipio", "SigUF"]` — sem `SigAgente` nem `CNPJ` para join direto.

## Convenção de `etl/aneel/postos_ponta.json`

- **Intervalo semiaberto canônico `[ponta_ini, ponta_fim)`** em `HH:MM` com delta exato de **180 minutos** (ex.: `"18:00"` e `"21:00"`, `"17:30"` e `"20:30"`).
- **`inter_antes_min` / `inter_depois_min`:** suporta assimetria (ex.: CPFL Paulista, RGE e Energisa MT com `120` antes e `60` depois). `null` = não mapeado/pendente na REH; `0` = inexistência de posto intermediário.
- **`cnpj`:** `null` até verificação direta no CKAN/REH (nunca fabricar CNPJ).
- **`status`:** `"verificado_oficial"`, `"verificado_secundario"`, `"divergencia_a_confirmar"` ou `"pendente_reh"`. Registros com ponta ambígua mantêm `ponta_ini`/`ponta_fim` como `null` e não são expostos no artefato compilado.

## Contrato JSON Estável (`aneel-tarifas-v1`)

Compartilhado entre **`direitos-br`** e **`campo-br`**:

- `schema_version`: `1`
- `scale_energy`: `100000` (`10⁻⁵ R$/kWh` = `0,01 R$/MWh`; ex.: `684,21 R$/MWh` → `68421`)
- `scale_demand`: `100` (`centavos/kW`; ex.: `25,40 R$/kW` → `2540`)
- `bandeiras_ref`: `{ "verde": 0, "amarela": 1885, "vermelha_p1": 4463, "vermelha_p2": 7877 }`
- `irrigacao_descontos_art186`: descontos REN ANEEL nº 1.000/2021 art. 186 + Portaria Normativa MME nº 137/2026 (`grupo_b_pct`: `73`/`67`/`60`, `grupo_a_pct`: `90`/`80`/`70`, `8.5h/dia` em até `3` intervalos, múltiplos de `30 min`, fora de `17:00-21:30 (horario local)`).
- `resumo_nacional`: medianas inteiras exatas (`b1_tusd_mediana`, `b1_te_mediana`, `b1_total_mediana`, `b1_fio_b_mediana`, `b1_cde_mediana`).
- `distribuidoras[]`: ordenadas por `id`, contendo `sigla`, `cnpj`, `ufs`, `reh`, `vigencia_ini`, `vigencia_fim`, `prorrogada`, `b1` (`conv`, `branca`, `fio_b`, `cde`), `b2`, `a4` (`verde`, `azul`) e `ponta` (`ini`, `fim`, `inter_antes_min`, `inter_depois_min`, `status`) ou `null` (entradas `divergencia_a_confirmar` e `pendente_reh` são omitidas como `null`).
- `manifest.json`: compatível com `fetchVerifyAndCacheJson` (`web/vendor/ecobr/catalog-loader.js`), trazendo `schema_version`, `snapshot_tag`, `generated_at`, `archive_filename`, `archive_bytes`, `archive_sha256`, `json_bytes`, `json_sha256`, `semantic_sha256` (hash apenas de `schema_version`, `dataset`, `scale_energy`, `scale_demand`, `bandeiras_ref`, `irrigacao_descontos_art186`, `resumo_nacional` e `distribuidoras` — invariante a `generated_at`, `snapshot_tag`, `as_of` e `sources`), `total_distribuidoras`, `counts` e `sources` (apenas basename quando origem local).

## Execução Manual

Modo live via CKAN (requer `--group etl-aneel` para leitura Parquet):

```bash
uv sync --frozen --group etl-aneel
uv run python -m etl.aneel.build \
  --output-dir etl_out \
  --snapshot-tag data-aneel-2026-12 \
  --inspect-schema
```

Modo offline com arquivos locais:

```bash
uv run python -m etl.aneel.build \
  --output-dir etl_out \
  --snapshot-tag data-aneel-local \
  --as-of 2026-12-29 \
  --tarifas-csv ./tarifas.csv \
  --componentes-inputs ./componentes-2025.parquet ./componentes-2026.csv \
  --pdd-csv ./pdd-distribuicao-aneel.csv
```

## Distribuição Dupla (`.github/workflows/etl-aneel-biweekly.yml`)

O workflow roda nos dias `2` e `16` de cada mês (`07:00 UTC`) ou via `workflow_dispatch`:
1. Executa `etl.aneel.build` com `--group etl-aneel`.
2. Compara `semantic_sha256` com `web/data/aneel/manifest.json` (termina em *no-op* se idêntico).
3. Se houver mudança:
   - publica GitHub Release `data-aneel-YYYY-MM` (`--latest=false`, `--clobber`) e mantém os 3 snapshots mais recentes via `scripts/prune_data_releases.py --prefix data-aneel- --keep 3`;
   - atualiza a branch `chore/aneel-tarifas-sync` com `web/data/aneel/{aneel-tarifas.v1.json.gz, manifest.json}` e abre/atualiza PR automático contra `main` (servido com CORS nativo pelo GitHub Pages após merge).
   - **Permissão PR automática:** se o PR for aberto/atualizado com `GITHUB_TOKEN`, pode ser necessário reabrir/redisparar o workflow de CI (ou habilitar *Allow GitHub Actions to create and approve pull requests* nas configurações do repositório).

## Notas de Contrato (`campo-br` v1) & Bandeiras

- **`BANDEIRAS_REF`:** valores de referência oficiais **sem tributos** (em inteiros escalados por `scale_energy = 100000`; ex.: `vermelha_p2 = 7877` → `R$ 0,07877/kWh` / `R$ 7,877/100 kWh`).
- **Grupo `A4` (`a4.*.fio_b`):** no snapshot live v1, `a4.verde.fio_b` e `a4.azul.fio_b` são `0` em energia (`R$/kWh`), pois no Grupo A4 o componente `TUSD_FioB` incide sobre demanda (`R$/kW`), enquanto `a4.*.cde > 0` em energia.
- **Chaves de posto de ponta:** no JSON compacto compilado (`aneel-tarifas.v1.json.gz`), os horários ficam em `distribuidora.ponta.{ini, fim}` (não `ponta_ini`/`ponta_fim` de `postos_ponta.json`), mais `inter_antes_min`, `inter_depois_min` e `status`.
- **Zero-PII vs. Catálogo Público:** o snapshot contém chave pública `"cnpj"` das distribuidoras e o `manifest.json` contém UUIDs CKAN; **nunca** passe o catálogo público nem o manifesto por `scan_payload_zero_pii`/`assertZeroPii` (aplique Zero-PII apenas em entradas do cidadão).
