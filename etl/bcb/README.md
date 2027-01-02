# ETL BCB Crédito PF (`bcb-credito-v1`)

Coleta dados públicos oficiais do **Banco Central do Brasil (BCB)** sob licença **ODbL** em um artefato compacto zero-float (`bcb-credito.v1.json.gz`, orçamento `< 150 KB gzip`):

1. **BCData/SGS (REST JSON, sem WSDL)**: 10 modalidades PF (mensal + anual), desde `2011-03`, fatiadas em blocos de até 8 anos.
   - `veiculos_pf` (`25471` / `20749`)
   - `outros_bens_pf` (`25472` / `20750`)
   - `pessoal_nao_consignado` (`25464` / `20742`)
   - `composicao_dividas` (`25465` / `20743`)
   - `consignado_inss` (`25468` / `20746`)
   - `consignado_publico` (`25467` / `20745`)
   - `consignado_privado` (`25466` / `20744`)
   - `cheque_especial` (`25463` / `20741`)
   - `cartao_rotativo` (`25477` / `22022`)
   - `cartao_parcelado` (`25478` / `22023`)
2. **BCB RDR (Ranking de Instituições por Índice de Reclamações)**: últimos 4 trimestres de `Bancos e financeiras`.
   - Mede **reclamações reguladas procedentes por milhão de clientes (CCS/SCR)** — não mede taxa de solução ou resolutividade.
   - Layout 2026 (`;`, `utf-8-sig`/`cp1252`/`latin-1`): `CNPJ IF` em branco em conglomerados (fallback `NAME:<chave>` + aliases curados), `Índice` em branco abaixo do corte de divulgação, e traços `-`/`–`/`—` tratados como ausentes.
   - Semântica de contadores no layout 2026: `reg_procedentes` preserva o valor bruto não extrapolado quando `> 0` (usando `extrapoladas` apenas como fallback quando `procedentes == 0`) — portanto não equivale a `indice_x100 × clientes_ccs_scr / 1.000.000` em grandes conglomerados — e `reg_outras` agrega todo o restante das reclamações respondidas (`total_reclamacoes - reg_procedentes`, com `nao_reguladas = 0`).
3. **Campo reservado para Fase 2 (`consumidor_gov_opcional`)**: emitido como `null` na Fase 1 (`sources.consumidor_gov_incluido: false`); a coleta opcional do Consumidor.gov.br (Senacon/MJSP) será adicionada na WBS 23.5 (#115).

## Execução local

```bash
uv run python -m etl.bcb.build \
  --output-dir web/data/bcb \
  --snapshot-tag data-bcb-2027-01
```

## Guardrails jurídicos e metodológicos (`WBS 23.0` / `#110`)

- **Juros remuneratórios puros vs. CET/TIR:** as séries do BCB SGS refletem exclusivamente taxas médias de juros remuneratórios puros (sem IOF, tarifas ou seguros). Comparações usando CET ou estimativa pela parcela (TIR) exigem separação explícita (`preliminar_cet_ou_estimada`).
- **Base legal de referência:** **STJ Tema 27** (`REsp 1.061.530/RS`), **Súmulas 382/530/539/541 STJ**, **Tema 972 STJ** e **Res. CMN nº 3.517/2007, 4.292/2013, 4.549/2017, 4.765/2019 (art. 3º; vigência em `06/01/2020` conforme art. 7º) e 4.881/2020**.
- **Vedação de rotulagem simplista e exclusão de DataJud/CNJ:** proíbe-se rotular automaticamente como "juros abusivos" contratos acima de `1,0×` ou `P80` da média BCB; este pipeline e domínio não integram `DataJud`/CNJ.
- **Aviso não comercial (BCB RDR):** os indicadores RDR medem reclamações reguladas procedentes por milhão de clientes ativos (CCS/SCR) — **não** taxa de solução/resolutividade — e não constituem recomendação comercial, análise de crédito nem juízo difamatório.
