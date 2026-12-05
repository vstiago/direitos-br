# Work Breakdown Structure (WBS) & Roadmap — direitos-br

Estrutura Analítica do Projeto e backlog oficial rastreado no GitHub (`vstiago/direitos-br`).

## 1. Baseline Atual (`v0.5.0`)

- **Motor Determinístico (`Python 3.12` + `Decimal`):** `StrictZeroPIIModel` (`extra="forbid"`), tabelas normativas versionadas (`2026-01.toml`, `2026-10.toml` e *scaffold* provisório `2027-01.toml`).
- **Cobertura atual (10 módulos / 12 ferramentas MCP `read_only`):**
  - 11 programas sociais familiares (`Bolsa Família + Regra de Proteção + Retorno Garantido`, `BPC/LOAS + Auxílio-Inclusão`, `Luz do Povo / TSEE`, `Tarifa Social de Água`, `Gás do Povo`, `Pé-de-Meia`, `Farmácia Popular`, `Dignidade Menstrual`, `ID Jovem`, `Carteira do Idoso`, `Isenção ENEM/Concursos`).
  - `Minha Casa, Minha Vida (MCMV) 2026`, `Seguro-Desemprego`, `Abono Salarial PIS/PASEP`, `INSS (6 regras de transição)`, `PRONAF Rural` e `Salário Líquido CLT & IRPF 2026 (Lei nº 15.270/2025)`.
- **Interfaces em produção:**
  - CLI (`direitos-br`), MCP SDK v2 `stdio` (`direitos-br-mcp`, 12 ferramentas + 1 resource), ASGI HTTP/REST + Streamable HTTP `/mcp` (`direitos-br-http`), Bots Zero-PII (`Telegram` & `WhatsApp`), Calculadora Web 100% no navegador com aritmética `BigInt` (8 abas em [GitHub Pages](https://vstiago.github.io/direitos-br/)), guia para agentes (`web/llms.txt`) e suíte automatizada (`81 passed` incluindo paridade Node × Python).

---

## 2. Grafo de Dependências dos Pacotes de Trabalho

```mermaid
flowchart TD
  BASE["v0.5.0 Baseline (12 MCP Tools, 8 Web Tabs, Zero-PII)"]
  WP1["WP1 — v0.5.1: Parity, OpenAPI & Cloud Run (#1, #2, #3)"]
  WP2["WP2 — v0.6.0: Offline PWA & SEO (#4, #5)"]
  WP3["WP3 — v0.6.0: PyPI OIDC & MCP Registry (#6 -> #7)"]
  WP4["WP4 — v0.7.0: Rescisão CLT, Férias & 13º (#8, #9 -> #10)"]
  WP5["WP5 — v0.8.0: MEI 2026 & Comparador CLT vs PJ (#11)"]
  WP6["WP6 — v0.9.0: Benefícios INSS & Salário-Família (#12)"]
  WP7["Normativa 2027-01: Finalize Official 2027 Tables (#13)"]

  BASE --> WP1
  BASE --> WP2
  BASE --> WP3
  BASE --> WP4
  BASE --> WP5
  BASE --> WP6
  BASE --> WP7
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

---

## 4. Estrutura Analítica (WBS 1.1 – 6.1)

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

---

## 5. Definition of Done (DoD) Padrão

Todo ticket de regra ou superfície só é considerado concluído quando atender aos requisitos abaixo:

1. **Zero-PII estrutural:** Todos os inputs herdam `StrictZeroPIIModel` (`extra="forbid"`) e possuem testes rejeitando CPF, NIS, nome, endereço, RG e e-mail.
2. **Aritmética Exata:** Zero `float` em dinheiro ou limites; uso exclusivo de `Decimal` (`ROUND_HALF_UP` em `0.01`) no Python e `BigInt` em `web/engine.js`.
3. **Paridade Web Automatizada:** `uv run python scripts/export_web_params.py --check` e `tests/test_web_parity.py` validando igualdade centavo-a-centavo entre Python e Node.js para `2026-01`, `2026-10` e `2027-01`.
4. **Qualidade & Tipagem Estática:**
   - `uv run ruff check .`
   - `uv run ruff format --check .`
   - `uv run mypy --strict src tests scripts`
   - `uv run pytest -v` (zero falhas)
5. **Documentação & Release Hygiene:** Atualização sincronizada de [CHANGELOG.md](../CHANGELOG.md), [README.md](../README.md) e [web/llms.txt](../web/llms.txt).
