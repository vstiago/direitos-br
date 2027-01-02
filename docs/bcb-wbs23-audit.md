# Auditoria Primária & Desenho Jurídico-Estatístico — WBS 23.0 (BCB SGS/RDR & Consumidor.gov.br)

> **Issue:** #110 (Epic #109) | **Data da auditoria:** 2027-01-02 | **Status:** Concluída — WBS 23.0–23.6 entregues nos PRs `#117`–`#124` e Release `data-bcb-2027-01` (`--latest=false`); follow-ups rastreados em `#125`–`#130`.

Este documento consolida a auditoria técnica, estatística e jurídica exigida pelo marco **WBS 23.0** antes da entrega incremental do pipeline ETL (`etl/bcb/`), do catálogo offline (`src/direitos_br/domains/financeiro/catalog/`), das regras determinísticas (`juros_bancarios.py` e `bcb_rdr.py`) e das superfícies CLI, MCP, REST e Web do domínio `financeiro`.

Regra de rigor aplicada em todo o documento: cada afirmação distingue explicitamente o que foi **verificado** em endpoints públicos e no snapshot compilado `data-bcb-2027-01` daquilo que é **limitação metodológica**, **endpoint indisponível/bloqueado** ou **decisão de escopo deliberada**. Nenhum código SGS, contagem institucional ou constante normativa foi fabricado.

---

## 1. Auditoria de Conectividade e APIs Públicas

| Fonte / Endpoint | Método / Protocolo | Resultado observado | Decisão arquitetural |
| --- | --- | --- | --- |
| `https://api.bcb.gov.br/dados/serie/bcdata.sgs.{cod}/dados` | `GET` REST JSON (`formato=json`) | **Ativo e verificado** (10 duplas PF, `2011-03` a `2026-11`, `189` meses, `0` nulos). Retorna **HTTP 404** quando a janela solicitada não possui observações. | Adotado como fonte primária. Coleta fatiada em blocos de até 8 anos, *skip* de HTTP 404 em janelas vazias e *fast-fail* em outros HTTP 4xx (exceto `429`). |
| BCData/SGS WSDL / SOAP (legado) | SOAP/XML | **Desativação programada pelo BCB em `15/01/2027`** | **Não utilizado.** Apenas REST JSON é permitido (`BCB_ALLOWED_HOSTS`). |
| `https://www3.bcb.gov.br/rdrweb/rest/ext/ranking` e `/arquivo` | `GET` REST JSON (lista) + CSV trimestral | **Ativo e verificado** (últimos 4 trimestres: `2025-T4` a `2026-T3`, `221` instituições no snapshot). | Adotado como fonte primária de reclamações regulatórias (`BCB RDR`, licença `ODbL`). |
| `https://www.consumidor.gov.br/pages/indicador/ranking/listar.json` | `GET` JSON paginado | **Ativo e verificado** (segmentos `5` e `10`, 4 métricas, janela de `365` dias, `397` empresas ativas em `2027-01-02`). | Adotado como **Fase 2 opcional** (`consumidor_gov_opcional`), coletado em modo *best-effort* (`--consumidor-gov-best-effort`) para não bloquear atualizações do BCB. |
| `dados.mj.gov.br` | Portal dados abertos MJSP | **Offline / indisponível** durante a auditoria | Não utilizado; substituído pelo endpoint público `listar.json` do próprio `consumidor.gov.br`. |
| `dados.gov.br` (API CKAN/MJSP) | REST autenticado | **HTTP `401` (exige autenticação/chave)** | Não utilizado para preservar coleta pública sem segredos no workflow. |
| `www.consumidor.gov.br/.../publicacoes.json` | `GET` JSON | **Timeout por F5 WAF** | Não utilizado; substituído por `ranking/listar.json`. |
| `DataJud` / CNJ | API processual | **Excluído por escopo** (ver Seção 5.2) | Sem integração judicial automatizada no domínio `financeiro`. |

**Política de transporte e allowlist HTTPS (`M-002`):**
- O ETL impõe **somente HTTPS** com `follow_redirects=False` (redirects para hosts fora da allowlist ou downgrade para HTTP são rejeitados fail-closed via `assert_safe_https_url`).
- Allowlist exata de coleta: **`api.bcb.gov.br`**, **`www3.bcb.gov.br`** (`BCB_ALLOWED_HOSTS`) e **`www.consumidor.gov.br`** (`CONSUMIDOR_GOV_ALLOWED_HOSTS`).

---

## 2. As 10 Modalidades PF do BCB SGS (Mensal e Anual)

Todas as séries abaixo foram validadas em `api.bcb.gov.br` com frequência mensal, janela verificada de **`2011-03` a `2026-11`** (**`189` meses**, **`0` nulos** nas séries mensal e anual do snapshot `data-bcb-2027-01`) e licença **ODbL**.

No artefato compacto `bcb-credito-v1`, os valores percentuais são armazenados como inteiros de ponto fixo sem `float` (`scale_rate_bps = 100`, ou seja, `1,97%` → `197`).

| Slug | Descrição | SGS Mensal (`% a.m.`) | SGS Anual (`% a.a.`) | Início verificado | Último mês verificado | Meses / Nulos | Tipo de amortização |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `veiculos_pf` | Aquisição de veículos (PF) | `25471` | `20749` | `2011-03` | `2026-11` | `189` / `0` | `price_prefixado` |
| `outros_bens_pf` | Aquisição de outros bens / crediário (PF) | `25472` | `20750` | `2011-03` | `2026-11` | `189` / `0` | `price_prefixado` |
| `pessoal_nao_consignado` | Crédito pessoal não consignado (PF) | `25464` | `20742` | `2011-03` | `2026-11` | `189` / `0` | `price_prefixado` |
| `composicao_dividas` | Crédito pessoal — composição de dívidas (PF) | `25465` | `20743` | `2011-03` | `2026-11` | `189` / `0` | `price_prefixado` |
| `consignado_inss` | Crédito consignado — INSS (aposentados e pensionistas) | `25468` | `20746` | `2011-03` | `2026-11` | `189` / `0` | `price_prefixado` |
| `consignado_publico` | Crédito consignado — setor público | `25467` | `20745` | `2011-03` | `2026-11` | `189` / `0` | `price_prefixado` |
| `consignado_privado` | Crédito consignado — setor privado (CLT) | `25466` | `20744` | `2011-03` | `2026-11` | `189` / `0` | `price_prefixado` |
| `cheque_especial` | Cheque especial (PF) | `25463` | `20741` | `2011-03` | `2026-11` | `189` / `0` | `rotativo` |
| `cartao_rotativo` | Cartão de crédito rotativo (PF) | `25477` | `22022` | `2011-03` | `2026-11` | `189` / `0` | `rotativo` |
| `cartao_parcelado` | Cartão de crédito parcelado (PF) | `25478` | `22023` | `2011-03` | `2026-11` | `189` / `0` | `price_prefixado` |

**Convenções de taxa e capitalização:**
- As séries do BCB SGS representam **taxas médias de juros remuneratórios puros** contratados nas concessões do mês, **sem IOF, tarifas ou seguros** (não representam CET).
- Conversão composta exata entre taxa mensal e anual: `i_a = (1 + i_m)^12 - 1` e `i_m = (1 + i_a)^(1/12) - 1` (calculadas em `Decimal` de alta precisão no Python e `BigInt` no JS, nunca multiplicando `i_m × 12`).
- Operações `price_prefixado` admitem cálculo de prestação teórica pela Tabela Price; operações `rotativo` (`cheque_especial`, `cartao_rotativo`) **não** usam Tabela Price.

---

## 3. Comparativo: BCB RDR CSV 2026 vs. Consumidor.gov.br

| Dimensão | BCB RDR (Ranking Trimestral 2026) | Consumidor.gov.br (Senacon/MJSP) |
| --- | --- | --- |
| **Endpoint / Formato** | CSV trimestral (`www3.bcb.gov.br/rdrweb/rest/ext/ranking/arquivo`) | JSON paginado (`www.consumidor.gov.br/pages/indicador/ranking/listar.json`) |
| **Codificação e layout** | Delimitador `;`; tentativa de decodificação `utf-8-sig` → `cp1252` → `latin-1`. Usa travessão `\u2013` / `-` para valores ausentes. | UTF-8 JSON estruturado. |
| **Peculiaridades verificadas (`2026-T3`)** | `CNPJ IF` vem **em branco em conglomerados** — apenas **3 instituições de pagamento** têm `cnpj8` preenchido (`BLU INSTITUIÇÃO DE PAGAMENTO LTDA.`, `UZZIPAY INSTITUIÇÃO DE PAGAMENTO S.A.`, `PAGPRIME INSTITUICAO DE PAGAMENTO LTDA`). `Índice` vem **em branco abaixo do corte** de divulgação (**`148` de `221`** instituições com `indice_x100 = null` em `2026-T3`). | Adesão **voluntária**; ausência de uma empresa não indica irregularidade. Permite múltiplos perfis por grupo econômico (ex.: banco, cartão, financeira). |
| **Chave de reconciliação** | `cnpj8` quando presente; fallback `NAME:<chave>` normalizada (remoção de acentos e sufixo `(CONGLOMERADO)`) + aliases curados (`CURATED_BANK_ALIASES`). | ID próprio (`id_consumidor_gov`), busca textual por nome fantasia/razão social e fallback `CNPJ8 -> nome normalizado` a partir do RDR. |
| **O que mede** | **Reclamações reguladas procedentes por milhão de clientes ativos (CCS/SCR)** encerradas no trimestre. **Não mede taxa de solução ou resolutividade.** | 4 indicadores (últimos **`365` dias**): `solucao` (%), `satisfacao` (`1–5`), `prazo` médio de resposta (`0–10` dias) e `respondidas` (%). |
| **Viés e limitações** | Instituições menores apresentam maior variância estatística no índice por milhão de clientes. | **Sem denominador de clientes ativos**; reclamações não avaliadas após **20 dias** são contabilizadas como **"Resolvidas"** pela Senacon. |
| **Cobertura verificada (`data-bcb-2027-01`)** | **`221` instituições**, 4 trimestres (`2025-T4`, `2026-T1`, `2026-T2`, `2026-T3`). | **`397` empresas ativas** (`369` no segmento `5` — *Bancos, Financeiras e Administradoras de Cartão*; `28` no segmento `10` — *Empresas de Pagamento Eletrônico*). |
| **Uso cidadão recomendado** | Canal **prioritário** para indício de descumprimento de norma BCB (teto `8%` cheque especial, teto `100%` rotativo, consignado não autorizado, Pix MED, transparência de CET). | Canal complementar de **mediação** para conflitos comerciais e taxa livre (Tema 27 STJ, onde o BCB não arbitra preços). |

**Trade-off sinal/ruído e manutenção:**
- O **BCB RDR** oferece alto sinal regulatório e denominador oficial (CCS/SCR), mas exige fallback por nome devido aos conglomerados sem `CNPJ IF` e não traduz "resolutividade".
- O **Consumidor.gov.br** complementa a visão de atendimento comercial, porém possui maior ruído de comparabilidade (adesão voluntária, ausência de base de clientes e regra de 20 dias). Por isso permanece **opcional** no schema (`consumidor_gov_opcional`) e coletado com *best-effort* no workflow mensal.

---

## 4. Armadilhas Estatísticas e Jurídicas Mapeadas

1. **Taxa mensal vs. taxa anual (juros compostos):** comparar taxa mensal multiplicada por 12 (`i_m × 12`) contra série anual do BCB distorce a diferença real. Toda conversão deve usar capitalização composta `(1 + i_m)^12 - 1`.
2. **Juros remuneratórios puros (BCB, sem IOF) vs. CET / TIR:** o BCB SGS mede exclusivamente juros remuneratórios. Comparar o **CET** da CCB ou a **TIR** estimada pela parcela diretamente contra a média SGS gera **falsos positivos**, porque CET/TIR embutem:
   - IOF PF (referência Decreto nº 6.306/2007: **`0,38%`** fixo + **`0,0082%/dia`** até **`365` dias**);
   - tarifas administrativas/cadastro e avaliação de bem;
   - seguros prestamistas eventualmente financiados.
3. **Tabela Price com carência na 1ª parcela:** quando o intervalo até o 1º vencimento difere de 30 dias (`dias_1a != 30`), há capitalização proporcional pré-parcela: `PV_eff = PV × (1 + i)^((dias_1a - 30) / 30)`. Desconsiderar a carência infla artificialmente a taxa implícita estimada pela parcela.
4. **Modalidades rotativas sem Tabela Price:** `cheque_especial` e `cartao_rotativo` não possuem prestação fixa amortizável por Price; a comparação financeira deve ser apresentada sobre custo mensal estimado (e verificação de teto regulatório aplicável).
5. **Divergência entre parcela real e parcela teórica (Tema 972 STJ):** diferença relevante (tolerância padrão **`3,00%`**) entre a parcela efetivamente cobrada e a parcela teórica calculada apenas sobre principal + juros puros sinaliza possível financiamento de IOF, tarifas ou seguro prestamista (vedada venda casada).
6. **Casos-limite da bissecção TIR (`M-011`):** a estimativa implícita pela parcela usa bissecção determinística no intervalo **`[0, 100]` % a.m.** com **`80` iterações** (ajustando carência `dias_1a != 30`); quando `pmt × n <= pv` (ou `< pv`), retorna taxa zero (`0,00% a.m.`); quando a prestação exige taxa acima de **`100% a.m.`**, retorna `None` (indeterminada).

---

## 5. Matriz Jurídica e Guardrails Obrigatórios

### 5.1 Fontes normativas e jurisprudenciais

| Norma / Precedente | Aplicação no domínio `financeiro` |
| --- | --- |
| **STJ Tema 27** (`REsp 1.061.530/RS`) | A taxa média de mercado do BCB serve apenas como **parâmetro referencial**; a caracterização de abusividade exige exame do caso concreto (risco, garantias, prazo, perfil de crédito). |
| **Súmula 382 do STJ** | A estipulação de juros remuneratórios superiores a `12%` ao ano, por si só, não indica abusividade. |
| **Súmula 530 do STJ** | Nos contratos bancários, na impossibilidade de comprovar a taxa de juros efetivamente contratada (taxa ausente), aplica-se a taxa média de mercado divulgada pelo BCB, salvo se a taxa cobrada for mais vantajosa ao cliente. |
| **Súmulas 539 e 541 do STJ** | É permitida a capitalização mensal de juros quando expressamente pactuada em contratos celebrados a partir de **`31/03/2000`** — marco da **MP nº 1.963-17/2000**, reeditada como **MP nº 2.170-36/2001** (Súmula 539); a previsão de taxa de juros anual superior ao duodécuplo (`12×`) da taxa mensal basta para comprovar a pactuação (Súmula 541). |
| **STJ Tema 972** | Validade/abusividade de tarifas e seguros financiados em contratos bancários, vedando venda casada de seguro prestamista. |
| **Res. CMN nº 3.517/2007 e nº 4.881/2020** | Transparência e obrigatoriedade de informar o **Custo Efetivo Total (CET)** separado da taxa de juros remuneratórios. |
| **Res. CMN nº 4.292/2013** | Portabilidade de operações de crédito como primeira via concorrencial/administrativa em divergências de taxa livre. |
| **Res. CMN nº 4.549/2017**, **Lei nº 14.690/2023** e **Res. CMN nº 5.112/2023** | Regras de financiamento do saldo devedor da fatura de cartão de crédito (rotativo e parcelamento) e **teto legal de 100%** sobre o principal no rotativo/parcelamento de fatura a partir de janeiro/2024 (`Lei nº 14.690/2023`, art. 28). |
| **Res. CMN nº 4.765/2019** | **Teto objetivo do cheque especial:** **`8,00% a.m.`** (**`151,82% a.a.`**) (art. 3º; vigência em **`06/01/2020`** conforme art. 7º). |
| **Teto CNPS/INSS (Resoluções CNPS, sob Lei nº 10.820/2003, Leis 14.431/2022, 14.601/2023 e 15.179/2025; IN PRES/INSS nº 138/2022)** | Os tetos numéricos de juros do `consignado_inss` (`1,85% a.m.` empréstimo / `2,46% a.m.` cartão nas tabelas versionadas `2026-01`, `2026-10` e `2027-01.toml`) derivam especificamente de **Resoluções CNPS** editadas sob esse marco legal. Aplicado com **guarda não retroativa**: apenas para contratos com `data_contratacao >= effective_from` da tabela carregada (contratos anteriores recebem ressalva orientando checar o teto CNPS/INSS histórico vigente na época). |
| **Decreto nº 6.306/2007** | Alíquotas de referência do IOF PF (`0,38%` fixo + `0,0082%/dia`, limite `365` dias) para alerta na distinção CET vs. juros puros. |

### 5.2 Guardrails obrigatórios de produto e linguagem

1. **Exclusão explícita de `DataJud` / CNJ:** nenhuma ferramenta consulta decisões judiciais ou estatísticas processuais do DataJud, evitando ruído estatístico, viés de seleção e promessa implícita de resultado judicial.
2. **Proibição de rotulagem simplista de "juros abusivos":** é proibido classificar automaticamente como "abusivo" qualquer contrato acima de **`1,0×`** ou **`P80`** da média BCB. Adotam-se apenas faixas empíricas prudentes alinhadas ao Tema 27 STJ:
   - `teto_regulatorio_excedido`: violação objetiva de limite normativo (ex.: cheque especial `> 8,00% a.m.` / `> 151,82% a.a.` a partir de `06/01/2020`, ou `consignado_inss` acima do teto CNPS vigente para contratos com `data_contratacao >= effective_from`).
   - `dentro_ou_abaixo_media`: razão `<= 1,00×` da média BCB.
   - `acima_media_faixa_comum`: `1,00× < razão < 1,50×` (variação usual de mercado).
   - `discrepancia_relevante`: `1,50× <= razão < 2,00×` (priorizar portabilidade/negociação e análise concreta).
   - `discrepancia_substancial`: `razão >= 2,00×` (forte indício empírico; abusividade jurídica ainda depende do caso concreto).
3. **Guarda obrigatória `preliminar_cet_ou_estimada`:** quando o usuário informa CET ou estimativa via parcela (em vez da taxa de juros remuneratórios pura da CCB), o nível de confiança é travado em `preliminar_cet_ou_estimada` e eventual enquadramento `discrepancia_substancial` é **rebaixado** para `PENDENTE_ANALISE_OU_PRAZO` até confirmação da taxa pura na CCB (CDC art. 52).
4. **Avisos não comerciais e não difamatórios (padrão inspirado no `saude-br`):**
   - `AVISO_NAO_COMERCIAL_BCB_RDR`: explicita que a consulta **não** faz recomendação comercial, análise de crédito nem juízo difamatório, exibindo apenas dados públicos oficiais do BCB RDR (reclamações procedentes por milhão de clientes CCS/SCR — **não** taxa de solução) e alertando sobre maior variância em instituições menores.
   - `AVISO_METODOLOGICO_CONSUMIDOR_GOV`: explicita adesão voluntária (ausência não indica irregularidade), ausência de denominador por clientes e regra de **20 dias** ("Resolvidas").

---

## 6. Schema Compacto Zero-Float, Orçamento & Arquitetura Cidadã

### 6.1 Contrato `bcb-credito-v1` e dimensões verificadas

- **Formato e licenciamento (`M-010`):** `bcb-credito.v1.json.gz` + `manifest.json` em `web/data/bcb/` (CORS nativo no GitHub Pages), `schema_version = 1`. Os dados do **BCB SGS/RDR** seguem licença **`ODbL`**; o bloco opcional **Consumidor.gov.br** (Fase 2) reúne **dados públicos abertos da Senacon/MJSP** com atribuição obrigatória (fora do escopo ODbL do BCB).
- **Zero-float estrito:** `scale_rate_bps = 100` (pontos-base inteiros / `% × 100`, resolução de `0,01%` — ex.: `1,97%` → `197` para taxas `% a.m.`/`% a.a.`) e `scale_index_x100 = 100` (índices RDR e métricas Consumidor.gov.br). Integridade validada via `archive_sha256`, `json_sha256` e **`semantic_sha256`** determinístico (ignora campos de data/build como `coleta_em`).
- **Orçamento de bytes:** limite fail-closed **`< 150 KB gzip`** (`DEFAULT_MAX_ARCHIVE_BYTES = 150_000`).
- **Dimensões verificadas no snapshot `data-bcb-2027-01` (`M-012`):**
  - **Fase 1** (apenas BCB SGS + RDR): **`15.677 bytes gzip`** (`86.269 bytes` JSON).
  - **Fase 2 (build local inicial no repo `web/data/bcb/`):** **`32.648 bytes gzip`** (**`193.083 bytes`** JSON descompactado), ou ~**21,8%** do teto de `150 KB`.
  - **Release publicada (`data-bcb-2027-01`, `--latest=false` preservando `v0.25.0`):** asset `bcb-credito.v1.json.gz` compilado no CI com **`32.691 bytes`** (`manifest.json`: `2.250 bytes`).
  - Conteúdo: `10` modalidades SGS (`2011-03..2026-11`, `189` meses), `221` instituições BCB RDR (`2025-T4..2026-T3`), `397` empresas Consumidor.gov.br (`365` dias).

### 6.2 Atualização mensal automatizada (`etl-bcb-monthly.yml`)

- Agendamento mensal via GitHub Actions: `cron: "0 7 5 * *"`, além de `workflow_dispatch` (`snapshot_tag`, `keep_snapshots`, `dry_run`, `force`).
- **Privilégio mínimo e supply-chain (`M-003`):** `permissions: {}` no topo do workflow, permissões restritas por job (`contents: write` e `pull-requests: write`) e todas as GitHub Actions fixadas por commit SHA (`actions/checkout`, `astral-sh/setup-uv`).
- Grupo de dependências isolado fora do wheel PyPI (`[dependency-groups] etl-bcb`).
- Executa `uv run python -m etl.bcb.build --consumidor-gov-best-effort`, compara `semantic_sha256` contra `web/data/bcb/manifest.json` e, se houver mudança:
  1. publica Release `data-bcb-YYYY-MM` com **`--latest=false`** (sem sobrescrever a release de código mais recente);
  2. mantém retenção dos **`3`** snapshots mais recentes (`prune_data_releases.py --prefix data-bcb- --keep 3`);
  3. abre/atualiza PR automático em `chore/bcb-credito-sync` espelhando `web/data/bcb/`.

### 6.3 Arquitetura Zero-PII, Offline-First e UX cidadã

- **Contrato Zero-PII estrutural (`M-004`):** entradas Pydantic v2 herdando `StrictZeroPIIModel` (`extra="forbid"`), rejeitando `CPF`, `NIS`, `RG`, `nome`, `email`, `endereco`, `agência`, `conta` e `número de contrato` (e equivalentes em `share-state.js` / `assertZeroPii` no navegador). Compartilhamento de estado usa **somente fragmento `#` na URL** (nunca *query params* `?`), com zero PII em logs, respostas HTTP (`422` sem eco de segredos), sessões efêmeras HMAC de bots e relatórios. Precisão numérica (`M-075`): zero `float` no Python (`Decimal`) e artefatos persistidos; no JS (`web/engines/financeiro.js`), `BigInt` para centavos BRL e `Number` IEEE-754 (`Math.pow`/bissecção) apenas para matemática transcendental composta/TIR arredondada em `ROUND_HALF_UP` com paridade Python verificada.
- **Offline-first:** catálogo local cacheado com verificação SHA-256, proteção anti-symlink/traversal e leitura gzip limitada (`direitos-br data sync bcb`), além do carregamento *lazy* em `web/app/bcb-catalog.js` com Service Worker PWA.
- **Duas ferramentas cidadãs em linguagem simples:**
  1. **`avaliar_juros_bancarios`**: recebe modalidade, competência (`YYYY-MM`) e taxa (ou parcela/prazo/valor), compara com a média histórica BCB SGS da época, verifica teto regulatório (`cheque_especial` / `consignado_inss`), aplica a trava `preliminar_cet_ou_estimada` e devolve passos práticos (CCB, portabilidade, Ouvidoria, Consumidor.gov.br ou BCB RDR) com impacto estimado em reais.
  2. **`consultar_instituicao_bcb_rdr`**: busca banco, financeira ou instituição de pagamento por nome/apelido ou `cnpj8`, exibe índice trimestral BCB RDR + histórico de 4 trimestres e, quando disponível, os 4 indicadores opcionais do Consumidor.gov.br com ambos os avisos metodológicos obrigatórios.
