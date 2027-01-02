# ETL BCB Crédito PF + Consumidor.gov.br (`bcb-credito-v1`)

Coleta dados públicos oficiais do **Banco Central do Brasil (BCB)** sob licença **ODbL** e indicadores opcionais da **Senacon/MJSP (Consumidor.gov.br)**:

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
   - Semântica de contadores no layout 2026: `reg_procedentes` preserva o valor bruto não extrapolado quando `> 0` (usando `extrapoladas` apenas como fallback quando `procedentes == 0`) — portanto não equivale a `indice_x100 × clientes_ccs_scr / 1.000.000` em grandes conglomerados — e `reg_outras` agrega todo o restante das reclamações respondidas (`total_reclamacoes - reg_procedentes`, com `nao_reguladas = 0`). *(Roadmap `v2`: avaliar adição do campo separado `reg_procedentes_extrapoladas` sem quebrar o schema `bcb-credito-v1`.)*
3. **Consumidor.gov.br (Fase 2, `consumidor_gov_opcional`)**: indicadores públicos dos últimos 365 dias via `https://www.consumidor.gov.br/pages/indicador/ranking/listar.json` para os segmentos `5` (*Bancos, Financeiras e Administradoras de Cartão*) e `10` (*Empresas de Pagamento Eletrônico*):
   - `solucao` (Índice de Solução %, escala `x100`)
   - `satisfacao` (Satisfação 1-5, escala `x100`)
   - `prazo` (Prazo médio de resposta em dias, 0-10, escala `x100`)
   - `respondidas` (Reclamações respondidas %, escala `x100`)
   - **Nota metodológica**: adesão voluntária (ausência não indica irregularidade), sem denominador por número de clientes, e reclamações não avaliadas após 20 dias contam como "Resolvidas" pela Senacon.

## Execução local

```bash
uv run python -m etl.bcb.build \
  --output-dir web/data/bcb \
  --snapshot-tag data-bcb-2027-01
```

Flags opcionais:
- `--no-consumidor-gov`: mantém `"consumidor_gov_opcional": null` (modo Fase 1).
- `--consumidor-gov-best-effort`: usado no workflow mensal para não interromper atualizações do BCB se o portal da Senacon estiver indisponível.


## Guardrails jurídicos e metodológicos (`WBS 23.0` / `#110`)

- **Juros remuneratórios puros vs. CET/TIR:** as séries do BCB SGS refletem exclusivamente taxas médias de juros remuneratórios puros (sem IOF, tarifas ou seguros). Comparações usando CET ou estimativa pela parcela (TIR) exigem separação explícita (`preliminar_cet_ou_estimada`).
- **Base legal de referência:** **STJ Tema 27** (`REsp 1.061.530/RS`), **Súmulas 382/530/539/541 STJ**, **Tema 972 STJ** e **Res. CMN nº 3.517/2007, 4.292/2013, 4.549/2017, 4.765/2019 (art. 3º; vigência em `06/01/2020` conforme art. 7º) e 4.881/2020**.
- **Vedação de rotulagem simplista e exclusão de DataJud/CNJ:** proíbe-se rotular automaticamente como "juros abusivos" contratos acima de `1,0×` ou `P80` da média BCB; este pipeline e domínio não integram `DataJud`/CNJ.
- **Aviso não comercial (BCB RDR):** os indicadores RDR medem reclamações reguladas procedentes por milhão de clientes ativos (CCS/SCR) — **não** taxa de solução/resolutividade — e não constituem recomendação comercial, análise de crédito nem juízo difamatório.
