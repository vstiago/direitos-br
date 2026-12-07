# Work Breakdown Structure (WBS) & Roadmap — direitos-br

Estrutura Analítica do Projeto e backlog oficial rastreado no GitHub (`vstiago/direitos-br`).

## 1. Baseline Atual (`v0.20.0`)

- **Arquitetura Modular por Domínios (`core/` + `domains/`):** Núcleo compartilhado `core/` (`StrictZeroPIIModel` com chaves estendidas para consumidor/saúde/transporte/bancos-Pix, `Decimal` exato, `LegalCitation` / `StatutoryDeadline` / `ActionStep`, `params_loader.py` e `DomainRegistry`) com 100% de retrocompatibilidade para os módulos existentes via `domains/social/` (`social` + `trabalho`) e expansão nativa via `domains/consumidor/`, `domains/saude/` (+ extra opcional `direitos-br[saude-dados]`) e `domains/financeiro/`.
- **Motor Determinístico (`Python 3.12` + `Decimal`):** tabelas normativas versionadas sociais (`2026-01.toml`, `2026-10.toml`, provisório `2027-01.toml`), de consumidor (`domains/consumidor/data/2026-01.toml`, `2026-10.toml` com Resoluções ANAC nº 813/819-2026 desde `2026-10-26`, provisório `2027-01.toml`), de saúde (`domains/saude/data/2026-01.toml`, `2026-10.toml` com Anexo LXXVII-A, provisório `2027-01.toml`) e financeiras (`domains/financeiro/data/2026-01.toml`, `2026-10.toml` com MED 2.0 multicamadas e 80 dias desde `2026-10-26`, provisório `2027-01.toml`), além do pipeline ETL mensal isolado fora do pacote (`etl/saude/`).
- **Cobertura atual (`43` ferramentas MCP base `read_only` — ou `45` com catálogo local `saude-dados` sincronizado — com filtragem `--domains` / `/mcp/{domain}` em `5` domínios / `34` cards com filtros por categoria no Hub Web / `68+` presets):**
  - 11 programas sociais familiares (`Bolsa Família + Regra de Proteção + Retorno Garantido`, `BPC/LOAS + Auxílio-Inclusão`, `Luz do Povo / TSEE`, `Tarifa Social de Água`, `Gás do Povo`, `Pé-de-Meia`, `Farmácia Popular`, `Dignidade Menstrual`, `ID Jovem`, `Carteira do Idoso`, `Isenção ENEM/Concursos`).
  - `Minha Casa, Minha Vida (MCMV) 2026`, `Reforma Casa Brasil (MCID / Caixa)`, `Seguro-Desemprego`, `Abono Salarial PIS/PASEP`, `INSS (Aposentadoria, Incapacidade Temporária, Maternidade e Pensão por Morte)`, `PRONAF Rural`, `PAA (Agricultura Familiar / CAF)`, `Salário Líquido CLT, Salário-Família & IRPF 2026 (Lei nº 15.270/2025)`, `Rescisão CLT / Férias / 13º / FGTS Saque-Aniversário`, `MEI 2026`, `Comparador CLT × PJ (Simples Nacional)`, `Programa Acredita (1º Passo & ProCred 360)`, `Move Brasil (Frota, Apps, Táxis & Entregadores)`, `ProUni / FIES / FIES Social`, `Pé-de-Meia Licenciaturas (CAPES)`, `Direitos PcD (Passe Livre Digital & Veículo IPI/LC 214/2025 + IOF)`, `CNH Social (Lei nº 15.153/2025)` e `Seguro-Defeso (Lei nº 15.399/2026)`.
  - **Direitos do Consumidor e Regulados (`consumidor`):** `CDC` (arrependimento 7d, vícios produto/serviço e garantia legal+contratual, cobrança indevida em dobro STJ Tema 929), `ANAC` (Res. 400/2016 + Res. 813/819-2026 com transição em 26/10/2026, preterição 250/500 DES, 24h/7d, bagagem até 1.519 DES), `ANEEL` (REN 1.000/2021 + PRODIST 24h/48h, PID vistoria/resposta/pagamento, corte e religação), `ANATEL` (Novo RGC Res. 765/2023, contestação 3a/30d, cancelamento imediato/2d úteis, fidelidade proporcional, corte 15d), `ANS` (RN 566/2022, RN 623/2024, STF ADI 7.265 5 requisitos) e enquadramento JEC (`20/40 SM`, Lei nº 9.099/1995).
  - **Saúde Pública & SUS (`saude`):** `Farmácia Popular` (41 itens 100% gratuitos em 12 indicações, validades 180d/365d, procuração, fraldas geriátricas e `Dignidade Menstrual`), roteamento `RENAME` (`CBAF`, `CESAF`, `CEAF` Grupos 1A/1B/2/3 com LME, Oncologia CACON/UNACON `30d/60d`, Hospitalar e não incorporado CONITEC), protocolo de `Falta no SUS` (Ouvidoria Disque `136`, Defensoria DPE/DPU, competência STF Temas 6/500/1.234 / SVs 60 e 61 e Juizados `<= 60 SM`), além de consultas offline opcionais em ANVISA e CNES via `data-saude-YYYY-MM`.
  - **Direitos Financeiros & Bancários (`financeiro`):** `Pix MED 2.0 & Pacote Essencial` (80d vítima e recebedor em `2026-10` via IN BCB nº 766/2026, rastreamento multicamadas Res. BCB nº 493/2025, Súmula 479 STJ, Res. CMN nº 3.919/2010), `Teto do Rotativo 100% & Consignado` (Lei nº 14.690/2023, Res. CMN nº 5.112/2023, margens INSS 45%, BPC 35%, CLT 40% Lei nº 15.179/2025 e desconto não autorizado), `Superendividamento` (Lei nº 14.181/2021, Decreto nº 11.567/2023 R$ 600,00 com ressalva STF, plano 5 anos) e `Negativação Indevida / Prescrição` (CDC art. 43 e Súmulas 323, 359, 385 e 548 STJ).
- **Interfaces e operação em produção:**
  - PyPI publicado (`direitos-br==0.20.0`), Official MCP Registry (`io.github.vstiago/direitos-br` publicado automaticamente via GitHub OIDC + Cosign com `packages` PyPI e `remotes` Streamable HTTP), [`glama.json`](../glama.json), CLI (`direitos-br` + `consumidor` + `saude` + `financeiro` + `data`), MCP SDK v2 `stdio` (`direitos-br-mcp --domains`, padrão `all`), ASGI HTTP/REST + Streamable HTTP no Google Cloud Run (`--max-instances=2`, WIF restrito a `main`/`v*`, catálogo Saúde opt-in `CLOUDRUN_ENABLE_SAUDE_CATALOG` / `INSTALL_SAUDE_DADOS` e limpeza automática de revisões/imagens), OpenAPI 3.1 (`49` rotas em `/openapi.json`, `/docs`), Bot Zero-PII (`ChatEngine`), PWA Offline-First `v0.20.0` no [GitHub Pages](https://vstiago.github.io/direitos-br/) com aritmética exata em `BigInt`, sessão compartilhada Zero-PII, link `#fragmento` + QR SVG offline, dossiê A4 imprimível, texto de protocolo, triagem em 5 situações, chips de filtro por categoria `#hub-category-filters` e `web/llms.txt`, auditoria normativa anual automatizada, Dependabot mensal e **0** alertas CodeQL abertos.

---

## 2. Grafo de Dependências dos Pacotes de Trabalho

```mermaid
flowchart TD
  BASE["v0.5.0 -> v0.13.0 Baseline (31 MCP Tools, 22-Card Hub, PWA, Zero-PII)"]
  WP1["WP1 — v0.5.1: Parity, OpenAPI & Cloud Run (#1, #2, #3)"]
  WP2["WP2 — v0.6.0: Offline PWA & SEO (#4, #5)"]
  WP3["WP3 — v0.6.0: PyPI OIDC & MCP Registry (#6 -> #7)"]
  WP4["WP4 — v0.7.0: Rescisão CLT, Férias & 13º (#8, #9 -> #10)"]
  WP5["WP5 — v0.8.0: MEI 2026 & Comparador CLT vs PJ (#11)"]
  WP6["WP6 — v0.9.0: Benefícios INSS & Salário-Família (#12)"]
  WP7["WP7 — Normativa 2027-01: Finalize Official 2027 Tables (#13)"]
  WP8["WP8 — v0.10.0: Educação Superior — ProUni, FIES & Pé-de-Meia Lic. (#14, #15)"]
  WP9["WP9 — v0.11.0: Crédito Produtivo & Campo — PAA, Acredita & Move Brasil (#16, #17, #18)"]
  WP10["WP10 — v0.12.0: Moradia & FGTS — Reforma Casa Brasil & Saque-Aniversário (#19, #20)"]
  WP11["WP11 — v0.13.0: Direitos PcD & Execução Estadual (#21, #22)"]
  WP12["WP12 — v0.14.0: Core Modular & MCP Domain Scoping (#23, #24)"]
  WP13["WP13 — v0.15.0: Domínio Consumidor — CDC, ANAC, ANEEL, ANATEL & ANS (#25, #26 -> #27)"]
  WP14["WP14 — v0.16.0: Domínio Saúde Core — Farmácia Popular, RENAME & SUS (#28 -> #29)"]
  WP15["WP15 — v0.17.0: Saúde Dados — ETL Mensal ANVISA/CNES & Sync SQLite (#30 -> #31)"]
  WP16["WP16 — v0.18.0: UX Cidadã — Dados Compartilhados, Link/QR Offline, Impressão & Triagem (15.1 -> 15.2 -> 15.3, 15.4)"]
  WP17["WP17 — v0.19.0: Distribuição MCP Registry & Catálogo Saúde Opt-in no Cloud Run (16.1, 16.2)"]
  WP18["WP18 — v0.20.0: Domínio Financeiro (Pix MED, Rotativo, Consignado, Superendividamento, Negativação) & UX Hub (#39, #40)"]
  WP19["WP19 — v0.21.0: Tributário (IR Doença Grave, IRPF, Cashback Reforma) & Justiça (Gratuidade, Pensão) (#41–#43)"]
  WP20["WP20 — v0.22.0: Contratos Imobiliários (Inquilinato, Distrato) & Trabalho (Doméstico DAE, Adicionais CLT) (#44–#46)"]
  WP21["WP21 — v0.23.0: Mobilidade (ANTT), Trânsito (CTB) & Prioridades/Meia-Entrada/PAPI (#47, #48)"]

  BASE --> WP1
  BASE --> WP2
  BASE --> WP3
  BASE --> WP4
  BASE --> WP5
  BASE --> WP6
  WP6 --> WP8
  WP8 --> WP7
  WP8 --> WP9
  WP8 --> WP10
  WP8 --> WP11
  WP11 --> WP12
  WP12 --> WP13
  WP12 --> WP14
  WP14 --> WP15
  WP14 --> WP16
  WP15 --> WP17
  WP16 --> WP18
  WP12 --> WP18
  WP18 --> WP19
  WP19 --> WP20
  WP20 --> WP21
```

---

## 3. Milestones de Release

| Versão / Marco | Foco Principal | Tickets | Link no GitHub |
| --- | --- | --- | --- |
| **`v0.5.1`** | Paridade do Bot (`Salário Líquido`), OpenAPI 3.1 (`/openapi.json` + `/docs`) e sincronização Cloud Run | `#1` ✅, `#2` ✅, `#3` ✅ | [Milestone #1](https://github.com/vstiago/direitos-br/milestone/1) |
| **`v0.6.0`** | PWA Offline-First, SEO JSON-LD / `og:image` / deep-links, PyPI OIDC Trusted Publishing e Official MCP Registry (`server.json`) | `#4` ✅, `#5` ✅, `#6` ✅, `#7` ✅ | [Milestone #2](https://github.com/vstiago/direitos-br/milestone/2) |
| **`v0.7.0`** | Rescisão Trabalhista CLT, Férias (+ Abono Pecuniário) e 13º Salário com paridade completa | `#8` ✅, `#9` ✅, `#10` ✅ | [Milestone #3](https://github.com/vstiago/direitos-br/milestone/3) |
| **`v0.8.0`** | MEI 2026 (DAS, teto proporcional, desenquadramento e INSS) + Comparador CLT × PJ (Simples Nacional) | `#11` ✅ | [Milestone #4](https://github.com/vstiago/direitos-br/milestone/4) |
| **`v0.9.0`** | Benefícios INSS (Incapacidade Temporária, Maternidade, Pensão por Morte) e Salário-Família | `#12` ✅ | [Milestone #5](https://github.com/vstiago/direitos-br/milestone/5) |
| **`Normativa 2027-01`** | Substituição dos valores provisórios em `2027-01.toml` após decretos oficiais de dez/2026 e jan/2027 | `#13` | [Milestone #6](https://github.com/vstiago/direitos-br/milestone/6) |
| **`v0.10.0`** | Educação Superior: ProUni (100%/50%), FIES / FIES Social e Pé-de-Meia Licenciaturas (CAPES/MEC) | `#14` ✅, `#15` ✅ | [Milestone #7](https://github.com/vstiago/direitos-br/milestone/7) |
| **`v0.11.0`** | Crédito Produtivo, Campo & Mobilidade: PAA (CAF), Programa Acredita (Primeiro Passo / ProCred 360) e Move Brasil | `#16` ✅, `#17` ✅, `#18` ✅ | [Milestone #8](https://github.com/vstiago/direitos-br/milestone/8) |
| **`v0.12.0`** | Moradia & Patrimônio Trabalhista: Reforma Casa Brasil (MCID/Fundo Social) e Saque-Aniversário FGTS vs. Rescisão | `#19` ✅, `#20` ✅ | [Milestone #9](https://github.com/vstiago/direitos-br/milestone/9) |
| **`v0.13.0`** | Direitos PcD (Passe Livre Digital & IPI / LC nº 214/2025) e Programas com Execução Estadual (CNH Social & Seguro-Defeso) | `#21` ✅, `#22` ✅ | [Milestone #10](https://github.com/vstiago/direitos-br/milestone/10) |
| **`v0.14.0`** | Arquitetura Modular por Domínios (`core/` + `domains/social/`) e MCP Domain Scoping (`--domains`, `/mcp/{domain}`, padrão `all`) | `#23` ✅, `#24` ✅ | [Milestone #11](https://github.com/vstiago/direitos-br/milestone/11) |
| **`v0.15.0`** ✅ | Domínio Consumidor: regras determinísticas (CDC, ANAC Res. 400, ANEEL REN 1.000, ANATEL RGC, ANS RN 566) e paridade full-stack | `#25` ✅, `#26` ✅, `#27` ✅ | [Milestone #12](https://github.com/vstiago/direitos-br/milestone/12) |
| **`v0.16.0`** ✅ | Domínio Saúde Core: Farmácia Popular (41 itens + Dignidade Menstrual), RENAME (CBAF/CESAF/CEAF) e falta no SUS / Defensoria | `#28` ✅, `#29` ✅ | [Milestone #13](https://github.com/vstiago/direitos-br/milestone/13) |
| **`v0.17.0`** ✅ | Dados Opcionais de Saúde: ETL mensal isolado ANVISA/CNES -> SQLite e extra `direitos-br[saude-dados]` (`platformdirs` + `rapidfuzz`) | `#30` ✅, `#31` ✅ | [Milestone #14](https://github.com/vstiago/direitos-br/milestone/14) |
| **`v0.18.0`** ✅ | Experiência do Cidadão (Web Zero-PII): Dados Compartilhados na Sessão, Link (`#`) & QR Code SVG Offline, Dossiê Imprimível A4 + Texto para Protocolo e Triagem Guiada | `#33` ✅, `#34` ✅, `#35` ✅, `#36` ✅ | [Milestone #15](https://github.com/vstiago/direitos-br/milestone/15) |
| **`v0.19.0`** ✅ | Distribuição & Escala: Publicação automatizada no Official MCP Registry (`registry.modelcontextprotocol.io`), `glama.json` e Catálogo Saúde (`saude-dados`) Opt-in no Docker / Cloud Run | `#37` ✅, `#38` ✅ | [Milestone #16](https://github.com/vstiago/direitos-br/milestone/16) |
| **`v0.20.0`** ✅ | **Domínio Financeiro (Bancos, Dívidas & Golpes):** Pix MED 2.0, Pacote Essencial gratuito, Teto do Rotativo 100%, Margem Consignável, Superendividamento e Negativação (SPC/Serasa) + Filtros no Hub | `#39` ✅, `#40` ✅ | [Milestone #17](https://github.com/vstiago/direitos-br/milestone/17) |
| **`v0.21.0`** | **Tributário & Justiça:** Isenção IRPF por Doença Grave (Lei 7.713/88), IRPF Anual, Cashback Reforma Tributária (LC 214/2025), Gratuidade de Justiça (DPE/DPU/JEC/JEF) e Pensão Alimentícia | `#41`, `#42`, `#43` | [Milestone #18](https://github.com/vstiago/direitos-br/milestone/18) |
| **`v0.22.0`** | **Contratos & Trabalho Complementar:** Lei do Inquilinato (Lei 8.245/91), Distrato Imobiliário (Lei 13.786/18), Empregado Doméstico (LC 150/2015 DAE) e Adicionais/Estabilidades CLT | `#44`, `#45`, `#46` | [Milestone #19](https://github.com/vstiago/direitos-br/milestone/19) |
| **`v0.23.0`** | **Mobilidade, Trânsito & Cidadania:** Ônibus Interestadual (ANTT), Multas/Pontos CNH/SNE (CTB) e Prioridades/Meia-Entrada/PAPI | `#47`, `#48` | [Milestone #20](https://github.com/vstiago/direitos-br/milestone/20) |

---

## 4. Estrutura Analítica (WBS 1.1 – 20.2)

| WBS ID | Pacote / Tarefa | Milestone | Prioridade | Área | Issue | Dependências | Entregáveis Principais |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **1.1** | Fluxo `Salário Líquido & IRPF 2026` no `ChatEngine` | `v0.5.1` ✅ | Alta | `area:bot` | [#1](https://github.com/vstiago/direitos-br/issues/1) ✅ | — | Novo fluxo guiado em `bot/engine.py`, botões `<= 20` chars, guardrails Zero-PII e testes em `tests/test_bots.py` (`v0.5.1`). |
| **1.2** | Schema OpenAPI 3.1 (`/openapi.json`) + UI interativa (`/docs`) | `v0.5.1` ✅ | Alta | `area:api-mcp` | [#2](https://github.com/vstiago/direitos-br/issues/2) ✅ | — | Geração automática via modelos Pydantic v2 no Starlette (`openapi_spec.py`), UI Zero-CDN, testes e docs (`v0.5.1`). |
| **1.3** | Sincronização Cloud Run `v0.5.0+` + guia WIF / Telegram webhook | `v0.5.1` ✅ | Alta | `area:release`, `area:bot` | [#3](https://github.com/vstiago/direitos-br/issues/3) ✅ | Opcional após `#1`/`#2` | Runbook entregue (`docs/CLOUD_RUN_AND_TELEGRAM.md`); Cloud Run sincronizado em `v0.9.0` (`20` tools MCP / OpenAPI `3.1`) e webhook Telegram (`t.me/direitos_br_bot`) ativo e validado. |
| **2.1** | Web App instalável como PWA Offline-First | `v0.6.0` ✅ | Alta | `area:web` | [#4](https://github.com/vstiago/direitos-br/issues/4) ✅ | — | `web/manifest.webmanifest`, ícones SVG/PNG (`192`/`512`/maskable) e Service Worker `web/sw.js` (`v0.6.0`). |
| **2.2** | SEO JSON-LD, `og:image`, deep-link por hash de aba e presets por aba | `v0.6.0` ✅ | Média | `area:web` | [#5](https://github.com/vstiago/direitos-br/issues/5) ✅ | Coordena com `#4` | `WebApplication` + `FAQPage` JSON-LD, `web/og-image.png`, navegação `#irrf`/`#mcmv`/etc. e presets em todas as abas (`v0.6.0`). |
| **3.1** | Publicação no PyPI via OIDC Trusted Publishing + Releases automáticos | `v0.6.0` ✅ | Alta | `area:release` | [#6](https://github.com/vstiago/direitos-br/issues/6) ✅ | — | `.github/workflows/publish.yml` em tags `v*`, validação wheel (`.toml` + `py.typed`), release automática e marcador MCP (`v0.6.0`). |
| **3.2** | `server.json` no Official MCP Registry + diretórios (Smithery, Glama) | `v0.6.0` ✅ | Média | `area:api-mcp`, `area:release` | [#7](https://github.com/vstiago/direitos-br/issues/7) ✅ | `#6` | `server.json`, `scripts/check_versions.py` no CI e guia de submissão em `docs/MCP_REGISTRY.md` (`v0.6.0`). |
| **4.1** | Núcleo: Calculadora de **Rescisão Trabalhista CLT** | `v0.7.0` ✅ | Alta | `area:rules` | [#8](https://github.com/vstiago/direitos-br/issues/8) ✅ | — | `RescisaoCltInput`/`Result`, 5 modalidades (sem/com justa causa, pedido, acordo art. 484-A, prazo), aviso prévio Lei nº 12.506/2011, férias/13º proporcionais, multa FGTS e `test_rescisao_clt.py` (`v0.7.0`). |
| **4.2** | Núcleo: Calculadoras isoladas de **Férias (+ Abono)** & **13º Salário** | `v0.7.0` ✅ | Média | `area:rules` | [#9](https://github.com/vstiago/direitos-br/issues/9) ✅ | — | Isenção de INSS/IRRF no abono pecuniário (até 1/3), adiantamento 1ª parcela 13º e tributação exclusiva da 2ª parcela via Lei nº 15.270/2025 (`v0.7.0`). |
| **4.3** | Paridade Full-Stack para Rescisão CLT, Férias & 13º | `v0.7.0` ✅ | Alta | `area:web`, `area:api-mcp`, `area:bot` | [#10](https://github.com/vstiago/direitos-br/issues/10) ✅ | `#8`, `#9` | `engine.py`, subcomandos CLI, ferramentas MCP `read_only`, rotas `/api/v1/*`, JS `BigInt` (`test_web_parity.py`), UI Web (`#clt`), `ChatEngine` e docs (`v0.7.0`). |
| **5.1** | **MEI 2026** (DAS, Teto, Desenquadramento & INSS) + **Comparador CLT × PJ** | `v0.8.0` ✅ | Média | `area:rules`, `area:web`, `area:api-mcp` | [#11](https://github.com/vstiago/direitos-br/issues/11) ✅ | — | Tabelas `[mei]` e `[simples_nacional]` (Anexo III/V + Fator R 28%), DAS mensal, alerta de excesso `<= 20%` vs `> 20%` e comparador CLT × PJ com paridade Web/MCP/REST (`v0.8.0`). |
| **5.2** | **Benefícios INSS** (Incapacidade, Maternidade, Pensão) & **Salário-Família** | `v0.9.0` ✅ | Média | `area:rules`, `area:web`, `area:api-mcp` | [#12](https://github.com/vstiago/direitos-br/issues/12) ✅ | — | Auxílio por Incapacidade Temporária, Salário-Maternidade (120d / MEI 1m ADI 2.110), Pensão por Morte (EC nº 103/2019) e cota de Salário-Família integrada ao `irpf_clt.py` (`v0.9.0`). |
| **6.1** | Consolidação oficial da tabela `2027-01.toml` pós-decretos de 2027 | `Normativa 2027-01` | Média | `area:rules`, `documentation` | [#13](https://github.com/vstiago/direitos-br/issues/13) | Normas DOU 2027 | Remoção de `provisional = true` e `TODO`s com SM 2027 oficial, Portaria MPS/MF 2027 e MTE 2027 + atualização de `params.json` e testes. |
| **7.1** | **ProUni & FIES / FIES Social 2026** (Renda per capita e notas ENEM) | `v0.10.0` ✅ | Alta | `area:rules`, `area:web`, `area:api-mcp` | [#14](https://github.com/vstiago/direitos-br/issues/14) ✅ | — | Faixas `1,5 SM` (100%) e `3,0 SM` (50%) do ProUni; FIES regular (`<= 3,0 SM`) e FIES Social (`<= 0,5 SM` + CadÚnico até 100%, ENEM `>= 450` e redação `> 0`) com paridade Web/CLI/MCP/REST (`v0.10.0`). |
| **7.2** | **Pé-de-Meia Licenciaturas** (CAPES / MEC) | `v0.10.0` ✅ | Média | `area:rules`, `area:web`, `area:api-mcp` | [#15](https://github.com/vstiago/direitos-br/issues/15) ✅ | Coordena com `#14` | Portaria CAPES nº 6/2025 & Edital nº 2/2026: R$ 1.050/mês por até 48 meses em licenciatura presencial via Sisu/ProUni/FIES (ENEM `>= 650`) + aviso do compromisso de 5 anos na rede pública (`v0.10.0`). |
| **8.1** | **Programa de Aquisição de Alimentos — PAA** (Agricultura Familiar / CAF) | `v0.11.0` ✅ | Alta | `area:rules`, `area:web`, `area:api-mcp` | [#16](https://github.com/vstiago/direitos-br/issues/16) ✅ | Companheiro ao `PRONAF` | Lei nº 14.628/2023, Decreto nº 11.802/2023 (redação Dec. 13.099/2026) e Res. GGPAA nº 20/2025: CAF/DAP e dispensa indígena coletiva, 5 modalidades, dupla CDS (R$ 30 mil), emergência (R$ 30 mil/R$ 6 mi), `+30%` orgânicos e 50% mulheres (`v0.11.0`). |
| **8.2** | **Programa Acredita** (Primeiro Passo CadÚnico & ProCred 360 MEI/ME) | `v0.11.0` ✅ | Alta | `area:rules`, `area:web`, `area:api-mcp` | [#17](https://github.com/vstiago/direitos-br/issues/17) ✅ | Companheiro ao `MEI` | Lei nº 14.995/2024: roteamento duplo entre 1º Passo (CadÚnico, 100% FGO, 18–65a) e ProCred 360 (MEI/ME <= R$ 360 mil/ano, 30%/50% mulher até R$ 150 mil, SELIC + 5% a.a.) com ressalva bancária (`v0.11.0`). |
| **8.3** | **Move Brasil** — Checklist de Elegibilidade e Modalidades de Frota/Veículos | `v0.11.0` ✅ | Média | `area:rules`, `area:web`, `area:api-mcp` | [#18](https://github.com/vstiago/direitos-br/issues/18) ✅ | — | Modalidades *Caminhões/Ônibus BNDES*, *Apps & Taxistas* (versionamento MP 1.359 -> Lei 15.503/2026) e *Entregadores 2 rodas* com checklist, prazo gov.br 10d úteis e ressalva bancária (`v0.11.0`). |
| **9.1** | **Reforma Casa Brasil** (Fundo Social / MCID — Melhoria Habitacional) | `v0.12.0` ✅ | Média | `area:rules`, `area:web`, `area:api-mcp` | [#19](https://github.com/vstiago/direitos-br/issues/19) ✅ | Companheiro ao `MCMV` | Portaria MCID nº 499/2026 & Res. CMN nº 5.301/2026 vs. lançamento (`2026-01`): 0,99% a.m. até R$ 50 mil (72m), Price/SAC `1e-18`, 90%/10% 55d, FGHab e trava `idade + prazo <= 80` (`v0.12.0`). |
| **9.2** | **Saque-Aniversário FGTS vs. Saque-Rescisão** (Tabela 7 faixas & carência) | `v0.12.0` ✅ | Alta | `area:rules`, `area:web`, `area:api-mcp` | [#20](https://github.com/vstiago/direitos-br/issues/20) ✅ | Companheiro à `Rescisão CLT` | Tabela oficial 7 faixas (Lei nº 8.036/1990), janela trimestral, comparativo na demissão (`40%` / acordo `80%`), retorno no 25º mês, trava por antecipação e transição CCFGTS nº 1.130/2025 (`v0.12.0`). |
| **10.1** | **Direitos PcD:** Passe Livre Interestadual Digital & Isenção de IPI / LC nº 214/2025 | `v0.13.0` ✅ | Média | `area:rules`, `area:web`, `area:api-mcp`, `accessibility` | [#21](https://github.com/vstiago/direitos-br/issues/21) ✅ | — | Passe Livre Digital (Portarias 2026, `<= 1 SM`, CadÚnico/INSS API, 5 acompanhantes); Veículo PcD (IPI 2026 vs. LC 214/2025 CBS/IBS R$ 100k + IS R$ 200k, STF ADIs 7779/7790, IOF 127 cv) + separação UF ICMS/IPVA (`v0.13.0`). |
| **10.2** | Programas Federais com Execução Estadual/Regional: **CNH Social** & **Seguro-Defeso** | `v0.13.0` ✅ | Média | `area:rules`, `area:web`, `area:api-mcp` | [#22](https://github.com/vstiago/direitos-br/issues/22) ✅ | — | CNH Social (`Lei nº 15.153/2025`, CadÚnico + toxicológico CTB 148-A §10 + ressalva Detran UF); Seguro-Defeso (`Lei nº 15.265/2025` MTE, `Lei nº 15.399/2026` 5 parcelas, CadÚnico s/ teto + alerta piracema) (`v0.13.0`). |
| **11.1** | Pacote `core/` compartilhado e wrapper `domains/social/` retrocompatível | `v0.14.0` ✅ | Alta | `area:rules`, `area:api-mcp` | [#23](https://github.com/vstiago/direitos-br/issues/23) ✅ | — | `core/` (`zero_pii`, `money`, `citations`, `params_loader`, `registry`) + `domains/social/` preservando 100% de retrocompatibilidade para imports, CLI, REST, MCP e testes existentes (`v0.14.0`). |
| **11.2** | MCP Domain Scoping (`--domains`, `DIREITOS_BR_DOMAINS`, padrão `all` e `/mcp/{domain}`) | `v0.14.0` ✅ | Alta | `area:api-mcp` | [#24](https://github.com/vstiago/direitos-br/issues/24) ✅ | `#23` | `create_mcp_server(domains=...)`, flags `--domains` e `--list-domains` em `direitos-br-mcp` e `direitos-br serve`, partição `social` (18) + `trabalho` (13) e endpoints `/mcp/{domain}` com `AsyncExitStack` (`v0.14.0`). |
| **12.1** | Domínio `consumidor`: Regras + TOML para **CDC** e **ANAC Res. 400** | `v0.15.0` ✅ | Alta | `area:rules` | [#25](https://github.com/vstiago/direitos-br/issues/25) ✅ | `#23` | Verificação primária, TOML e avaliadores puros com `LegalCitation`, `StatutoryDeadline` e checklists Consumidor.gov.br/Procon/JEC para CDC (arts. 18, 20, 26, 42, 49) e ANAC Res. 400/2016 + Res. 813/819-2026 (`v0.15.0`). |
| **12.2** | Domínio `consumidor`: Regras para **ANEEL REN 1.000**, **ANATEL RGC** e **ANS RN 566** | `v0.15.0` ✅ | Alta | `area:rules` | [#26](https://github.com/vstiago/direitos-br/issues/26) ✅ | `#23` | Avaliadores determinísticos para ANEEL (PID/DIC/FIC/DMIC/corte), ANATEL (Novo RGC Res. 765/2023) e ANS (RN 566/2022 + RN 623/2024 + Lei 14.454/2022 / STF ADI 7.265) (`v0.15.0`). |
| **12.3** | Paridade Full-Stack do Domínio **`consumidor`** (CLI, MCP, REST & Web `BigInt`) | `v0.15.0` ✅ | Alta | `area:web`, `area:api-mcp` | [#27](https://github.com/vstiago/direitos-br/issues/27) ✅ | `#24`, `#25`, `#26` | Subgrupo CLI `consumidor`, 5 ferramentas MCP + `/mcp/consumidor`, 6 rotas REST `/api/v1/consumidor/*`, `web/engines/consumidor.js`, `web/data/consumidor.json`, 5 cards no Hub Web, paridade Python×Node (`31` casos) e E2E Firefox (`v0.15.0`). |
| **13.1** | Domínio `saude` Core: **Farmácia Popular** (41 itens), **RENAME** e **Falta no SUS** | `v0.16.0` ✅ | Alta | `area:rules` | [#28](https://github.com/vstiago/direitos-br/issues/28) ✅ | `#23` | Regras puras em `domains/saude/` (Farmácia Popular unificada com `direitos_extras.py`, roteamento CBAF/CESAF/CEAF e protocolo Ouvidoria SUS 136 / Defensoria / STF Temas 6, 500 e 1234) (`v0.16.0`). |
| **13.2** | Paridade Full-Stack do Domínio **`saude`** Core (CLI, MCP, REST & Web `BigInt`) | `v0.16.0` ✅ | Alta | `area:web`, `area:api-mcp` | [#29](https://github.com/vstiago/direitos-br/issues/29) ✅ | `#24`, `#28` | Subgrupo CLI `saude`, 3 ferramentas MCP + `/mcp/saude`, 4 rotas REST `/api/v1/saude/*`, `web/engines/saude.js`, `web/data/saude.json`, 3 cards no Hub Web, paridade Python×Node e E2E Firefox (`v0.16.0`). |
| **14.1** | Pipeline ETL isolado `etl/saude/` (**ANVISA + CNES -> SQLite**) e workflow mensal | `v0.17.0` ✅ | Média | `area:data`, `area:release` | [#30](https://github.com/vstiago/direitos-br/issues/30) ✅ | `#28` | ETL fora de `src/` (nunca na wheel PyPI nem no CI core) + `.github/workflows/etl-saude-monthly.yml` publicando `saude.sqlite.gz` + `manifest.json` (SHA-256) em releases `data-saude-YYYY-MM` (`v0.17.0`). |
| **14.2** | Extra opcional `direitos-br[saude-dados]` (`platformdirs` + `rapidfuzz`) e consultas offline | `v0.17.0` ✅ | Média | `area:data`, `area:api-mcp` | [#31](https://github.com/vstiago/direitos-br/issues/31) ✅ | `#29`, `#30` | `direitos-br data sync saude`, consultas offline Zero-PII (`AnvisaGenericosInput`/`CnesUnidadesInput` via UF/IBGE ou grade `0,01°`), MCP condicional (41 tools) e HTTP self-hosted (`44` rotas) (`v0.17.0`). |
| **15.1** | **Perfil Compartilhado de Sessão Zero-PII** entre calculadoras | `v0.18.0` ✅ | Alta | `area:web` | [#33](https://github.com/vstiago/direitos-br/issues/33) ✅ | `#29` | Módulo `web/shared-state.js` (`sessionStorage` + memória, zero cookies e botão *Novo atendimento (limpar tudo)*), sincronizando **Família/Renda** e **Trabalho/INSS** sem sobrescrever *presets* nem campos editados manualmente (`v0.18.0`). |
| **15.2** | **Compartilhamento por Link (`#`) & QR Code SVG 100% Offline** | `v0.18.0` ✅ | Alta | `area:web` | [#34](https://github.com/vstiago/direitos-br/issues/34) ✅ | `#33` | Módulo `web/share-state.js` (`v2` compacto com *allowlist* + `PII_FIELD_DENYLIST_RE`) gravada somente em `#<aba>&s=...`, e encoder QR Code ISO 18004 SVG (`web/qrcode.js`) zero-CDN (`v0.18.0`). |
| **15.3** | **Dossiê Imprimível A4 (`@media print`), Cópia de Resumo & Texto para Protocolo** | `v0.18.0` ✅ | Alta | `area:web` | [#35](https://github.com/vstiago/direitos-br/issues/35) ✅ | `#34` | Módulo `web/report-tools.js` + CSS `@media print` A4 com QR Code SVG opcional (`#chk-print-qr`), barra de ações e cache SW (`v0.18.0`). |
| **15.4** | **Triagem Guiada por Situações Reais** & **Promessa Anti-Golpe** | `v0.18.0` ✅ | Média | `area:web`, `accessibility` | [#36](https://github.com/vstiago/direitos-br/issues/36) ✅ | — | Painel `#hub-triage` com atalhos diretos em 1 clique, reforço da promessa gratuita anti-golpe e botão *"Novo atendimento (limpar tudo)"* (`v0.18.0`). |
| **16.1** | **Publicação no Official MCP Registry** (`registry.modelcontextprotocol.io`) & Diretórios | `v0.19.0` ✅ | Alta | `area:api-mcp`, `area:release` | [#37](https://github.com/vstiago/direitos-br/issues/37) ✅ | `#7` | `server.json` com `packages` (PyPI `uvx`) + `remotes` (`streamable-http` `/mcp`), [`glama.json`](../glama.json) na raiz, validação ampliada em `scripts/check_versions.py` e job `publish-mcp-registry` em `publish.yml` via GitHub OIDC + Cosign (`v0.19.0`). |
| **16.2** | **Catálogo Saúde (`saude-dados`) Opt-in no Docker / Cloud Run** | `v0.19.0` ✅ | Média | `area:data`, `area:release` | [#38](https://github.com/vstiago/direitos-br/issues/38) ✅ | `#30`, `#31` | Suporte opt-in via `ARG INSTALL_SAUDE_DADOS` no `Dockerfile`, [`deploy/cloudbuild.yaml`](../deploy/cloudbuild.yaml), `ENABLE_SAUDE_CATALOG` e `CLOUDRUN_ENABLE_SAUDE_CATALOG` (`256Mi` padrão; `512Mi` opt-in) (`v0.19.0`). |
| **17.1** | **Domínio Financeiro Core:** Pix MED 2.0, Pacote Essencial, Rotativo 100%, Consignado, Superendividamento & Negativação | `v0.20.0` ✅ | Alta | `area:rules` | [#39](https://github.com/vstiago/direitos-br/issues/39) ✅ | `#23` | Tabelas TOML (`2026-01`, `2026-10`, `2027-01`), bloqueio Zero-PII financeiro em `core/zero_pii.py` & `share-state.js` e 4 avaliadores puros em `Decimal` (`domains/financeiro/`) (`v0.20.0`). |
| **17.2** | **Paridade Full-Stack `financeiro`** (CLI, MCP, REST, Web `BigInt`) & **Filtros por Categoria no Hub** | `v0.20.0` ✅ | Alta | `area:web`, `area:api-mcp` | [#40](https://github.com/vstiago/direitos-br/issues/40) ✅ | `#39` | Subgrupo CLI `financeiro`, 4 tools MCP + `/mcp/financeiro`, 5 rotas REST + OpenAPI (`49`), `web/engines/financeiro.js`, `web/data/financeiro.json`, painel `#panel-financeiro` (4 cards), 5ª triagem e chips `#hub-category-filters` (`v0.20.0`). |
| **18.1** | **Domínio Tributário:** IRPF Doença Grave (Lei nº 7.713/88), Declaração Simplificada × Completa & Cashback Reforma (LC nº 214/25) | `v0.21.0` | Alta | `area:rules` | [#41](https://github.com/vstiago/direitos-br/issues/41) | `#23` | Tabelas TOML versionadas (`2026`/`2027`), rol de 16 moléstias graves + Súmula 627 STJ + 5 anos retroativos, comparativo IRPF e simulação de Cashback CBS/IBS no CadÚnico. |
| **18.2** | **Domínio Justiça:** Gratuidade de Justiça (CPC 98–99 / DPE / DPU / JEF / JEC) & Pensão Alimentícia (Execução e Reajuste) | `v0.21.0` | Alta | `area:rules` | [#42](https://github.com/vstiago/direitos-br/issues/42) | `#23` | Roteamento DPE/DPU/JEC/JEF (20/40/60 SM), checklist de hipossuficiência e rito de execução das 3 parcelas (CPC 528 / Súmula 309 STJ), reajuste e Súmula 358 STJ. |
| **18.3** | **Paridade Full-Stack `tributario` & `justica`** (CLI, MCP, REST, Web `BigInt`) | `v0.21.0` | Alta | `area:web`, `area:api-mcp` | [#43](https://github.com/vstiago/direitos-br/issues/43) | `#41`, `#42` | Subgrupos CLI, endpoints MCP com `--domains`, rotas REST/OpenAPI, motores JS `BigInt`, submodos/painéis integrados ao Hub filtrado e paridade Python×Node. |
| **19.1** | **Contratos Imobiliários:** Lei do Inquilinato (Lei nº 8.245/91) & Distrato de Imóvel na Planta (Lei nº 13.786/18) | `v0.22.0` | Média | `area:rules` | [#44](https://github.com/vstiago/direitos-br/issues/44) | — | Multa rescisória proporcional (art. 4º), garantia única (art. 37), ordinárias × extraordinárias, tolerância 180d e retenção máx. 25%/50% no distrato. |
| **19.2** | **Trabalho Complementar:** Empregado Doméstico (LC nº 150 / DAE eSocial) & Adicionais/Estabilidades CLT | `v0.22.0` | Média | `area:rules` | [#45](https://github.com/vstiago/direitos-br/issues/45) | — | Guia DAE (INSS 8%, GILRAT 0,8%, FGTS 8%, reserva 3,2%), HE 50%/100%, adicional noturno (`52m30s`), insalubridade/periculosidade e estabilidades legais. |
| **19.3** | **Paridade Full-Stack Contratos & Trabalho Complementar** (submodos integrados no Hub) | `v0.22.0` | Média | `area:web`, `area:api-mcp` | [#46](https://github.com/vstiago/direitos-br/issues/46) | `#44`, `#45` | Integração limpa em `#panel-mcmv` (contratos imobiliários) e `#panel-clt`/`#panel-irrf`, CLI, MCP, REST, OpenAPI e paridade Python×Node. |
| **20.1** | **Mobilidade & Cidadania:** Ônibus Interestadual (ANTT), Pontos/Multas CNH (CTB) & Prioridades/Meia-Entrada/PAPI | `v0.23.0` | Média | `area:rules` | [#47](https://github.com/vstiago/direitos-br/issues/47) | — | Gratuidade/50% idoso e ID Jovem ANTT, remarcação 3h/5%, atraso/bagagem rodoviária; teto 20/30/40 CTB, SNE 20%/40%, art. 267, decadência 30d; atendimento prioritário/meia-entrada/PAPI. |
| **20.2** | **Paridade Full-Stack Mobilidade, Trânsito & Prioridades** (submodos integrados no Hub) | `v0.23.0` | Média | `area:web`, `area:api-mcp` | [#48](https://github.com/vstiago/direitos-br/issues/48) | `#47` | Submodos integrados no Hub com filtro de categoria, CLI, MCP, REST, OpenAPI e paridade Python×Node. |

---

## 5. Definition of Done (DoD) Padrão

Todo ticket de regra ou superfície só é considerado concluído quando atender aos requisitos abaixo:

1. **Zero-PII estrutural:** Todos os inputs herdam `StrictZeroPIIModel` (`extra="forbid"`) e possuem testes rejeitando CPF, NIS, nome, endereço, RG e e-mail.
2. **Aritmética Exata:** Zero `float` em dinheiro ou limites; uso exclusivo de `Decimal` (`ROUND_HALF_UP` em `0.01`) no Python e `BigInt` em `web/engine.js`.
3. **Paridade Web Automatizada:** `uv run python scripts/export_web_params.py --check` e `tests/test_web_parity.py` validando igualdade centavo-a-centavo entre Python e Node.js para `2026-01`, `2026-10` e `2027-01`.
4. **Qualidade & Tipagem Estática:**
   - `uv run ruff check .`
   - `uv run ruff format --check .`
   - `uv run mypy --strict src tests scripts etl`
   - `uv run pytest -v` (zero falhas)
5. **Documentação & Release Hygiene:** Atualização sincronizada de [CHANGELOG.md](../CHANGELOG.md), [README.md](../README.md) e [web/llms.txt](../web/llms.txt).
6. **Segurança Web, Impressão & Compartilhamento Zero-PII (`web/`):** Toda serialização de configuração compartilhada usa *allowlist* estrita Zero-PII apenas em fragmento URL (`#`, jamais query string `?`); geração de QR Code em SVG 100% offline sem requisições a terceiros; verificação E2E headless em Firefox incluindo `emulate_media("print")` e `0` alertas CodeQL.
