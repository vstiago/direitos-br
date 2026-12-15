# Changelog

Todas as mudanças notáveis do projeto **direitos-br** são documentadas neste arquivo.

O formato segue a especificação [Keep a Changelog 1.1.0](https://keepachangelog.com/pt-BR/1.1.0/) e o projeto adota [Versionamento Semântico (SemVer)](https://semver.org/lang/pt-BR/).

> **Nota sobre tags Git / PyPI:** Os marcos abaixo (`0.1.0` a `0.5.0`) correspondem às versões lançadas em `pyproject.toml` e `main` via commits diretos. Links apontam para os respectivos commits no GitHub enquanto a automação de tags/releases ([WBS 3.1](docs/WBS.md)) é configurada.

## [Unreleased]

## [0.25.0] - 2026-12-15

### Adicionado & Aprimorado

- **Cards Open Graph em Build (`47` URLs, `#49`):**
  - Novo script [`scripts/generate_og_cards.py`](scripts/generate_og_cards.py) gerando imagens `1200×630` PNG quantizadas (64 cores, `< 35 KB` por cartão) em tempo de build para todas as **46** calculadoras em `_site/og/<slug>.png` no [`build_web_pages.py`](scripts/build_web_pages.py) e no workflow [`pages.yml`](.github/workflows/pages.yml) (sem versionar 46 binários PNG no repositório Git).
  - Regeneração e correção do cartão principal [`web/og-image.png`](web/og-image.png) (eliminação de colisão com o emblema e selo ajustado, refletindo os 7 domínios e 46 calculadoras).
  - Reescrita automática de `og:image`, `twitter:image`, `og:image:alt` e `twitter:image:alt` por página canônica em `/<slug>/`.
- **SEO Estruturado por Subpágina, Links Relacionados & `404.html` (`#50`, `#51`):**
  - `_rewrite_jsonld` agora injeta `@graph` específico por calculadora contendo `WebApplication` com `featureList` próprio, `BreadcrumbList` (`Início` › `<Calculadora>`) e `FAQPage` contextual com regras 2026/2027 (removendo o FAQ genérico duplicado da home).
  - Atualização dos metadados da home (`<title>`, `description`, `og:*`, `twitter:*`, `og:locale`, `og:site_name`), [`web/manifest.webmanifest`](web/manifest.webmanifest), `<meta name="theme-color">` duplo (claro/escuro), `SITEMAP_LASTMOD = "2026-12-15"` e nova página [`web/404.html`](web/404.html) em PT-BR com dark mode e atalhos diretos.
  - Novo bloco **"Calculadoras relacionadas"** (`#calc-related-card`) injetado em build com 3–4 jornadas vizinhas em todas as 46 páginas *single-panel* (mantendo `< 65 KB` raw e `< 16 KB` gzip por página).
- **UX, Acessibilidade & Ecossistema (`#52`):**
  - Seletor rápido `#quick-calc-select` atualizado com todas as **46** calculadoras agrupadas por área, sincronizado em modo SPA e *single-panel*.
  - Breadcrumb clicável (`<a href="../" class="breadcrumb-home">Início</a>`), link invisível de salto (`Pular para o conteúdo principal`), *landmarks* `<nav aria-label="...">`, atalho `/` no Hub para focar a busca com contador ao vivo (`#hub-search-status`, `aria-live="polite"`) e botão 100% cliente-side **"Baixar imagem resumo (PNG)"** via `<canvas>` Zero-PII em [`web/report-tools.js`](web/report-tools.js).
  - Links recíprocos para o projeto irmão [`vstiago/estudante-br`](https://vstiago.github.io/estudante-br/) e todas as suas 14 subpáginas no topo, Hub, rodapé, 10 calculadoras relacionadas, `web/llms.txt` e `README.md`.

## [0.24.0] - 2026-12-08

### Adicionado & Otimizado

- **Arquitetura *Single-Panel*, Minificação em Build & Lazy-Loading Web (`web/`, `scripts/build_web_pages.py`):**
  - Cada uma das **46 páginas canônicas** (`/<slug>/index.html`) agora é compilada em modo *single-panel* (`data-page-mode="single"`): o Hub (`#calc-hub`) e os outros 18 painéis são podados no build, com minificação segura de HTML, CSS (`styles.css`), JSON-LD e `data/*.json` em `_site/`, reduzindo o HTML por calculadora de ~274 KB (~48,8 KB gzip) para **~27–46 KB (~8,8–13,1 KB gzip)** e o pacote completo `_site/` de ~14,6 MiB para **~3,04 MiB**.
  - [`web/app.js`](web/app.js) passou a carregar sob demanda (*dynamic `import()`* + `fetch()`) os 7 módulos de cálculo por domínio (`web/engines/*.js`) e os 5 JSONs complementares (`consumidor.json`, `saude.json`, `financeiro.json`, `tributario.json`, `justica.json`), executando `recomputeAll()` apenas no painel ativo — zerando requisições extras no carregamento inicial do Hub e das calculadoras de `engine.js`.
  - Redirecionamento automático entre páginas *single-panel* (`showHub()`, `activateTab()`, links com `#s=...`) e *fallbacks* seguros para cálculo autônomo em `/emprego/`.
- **Páginas Canônicas para Search (47 URLs) & Cards de Referência 2026/2027:**
  - URLs estáticas individuais para todas as 46 calculadoras com `<link rel="canonical">`, OpenGraph/Twitter/JSON-LD por calculadora, diretório no rodapé e [`web/sitemap.xml`](web/sitemap.xml) sincronizado (`47` URLs).
  - Cards estáticos concisos (`#calc-reference-card`) gerados em build diretamente dos JSONs normativos com valores 2026/2027 e base legal por calculadora para indexação em Google Search / AI Mode, mantendo zero bytes extras na raiz (`/`).
- **WebMCP Zero-PII Sob Demanda (`web/webmcp.js`):**
  - Carregamento *lazy* via `document.modelContext.registerTool` + `AbortSignal` apenas quando o navegador expõe a API WebMCP (**0 bytes** baixados em navegadores comuns; excluído do precache do Service Worker), registrando 3 ferramentas fixas de navegação/triagem + 1–3 ferramentas da calculadora ativa (**51** ferramentas no total em **46** slugs, com proteção Zero-PII).
- **Bot Telegram & WhatsApp Expandido (`53` comandos `/` em `8` categorias + Auto-Sync no Startup):**
  - Adicionados **43** novos fluxos conversacionais declarativos e menu principal em 8 áreas cobrindo todos os 7 domínios normativos (`src/direitos_br/bot/engine.py`).
  - Auto-sync não bloqueante de `setMyCommands` no `lifespan` ASGI (`http_app.py`, configurável via `TELEGRAM_SYNC_COMMANDS_ON_STARTUP`) e novo subcomando seguro `direitos-br telegram set-commands` para atualizar o menu `/` sem tocar no webhook ou no segredo.
- **Acessibilidade Dark Mode, Ecossistema & Empacotamento:**
  - Correção de contraste WCAG >= 4.5:1 em caixas de texto dos modais de compartilhamento/protocolo e suporte completo a `prefers-color-scheme: dark` (`web/styles.css`).
  - Links recíprocos para o projeto irmão [`vstiago/mei-br`](https://vstiago.github.io/mei-br/) no topo, painel MEI (`.sister-callout`), rodapé, `web/llms.txt` e `README.md`.
  - `pyproject.toml` com `[tool.hatch.build.targets.sdist]` enxuto (excluindo `web/` e `docs/` do `.tar.gz` do PyPI) e retenção de 7 dias para artefatos temporários de build no GitHub Actions.

## [0.23.0] - 2026-12-07

### Adicionado

- **Mobilidade, Trânsito & Cidadania (Web, CLI, MCP, REST/OpenAPI) (`#47`, `src/direitos_br/rules/mobilidade_cidadania.py`):**
  - **Ônibus Interestadual ANTT (`onibus-antt` / `avaliar_onibus_antt` / `POST /api/v1/onibus-antt`):** gratuidade e meia-passagem (idoso 60+ até 2 SM no art. 40 Estatuto, ID Jovem 15–29 anos no Decreto nº 8.537/2015, Passe Livre PcD na Lei nº 8.899/1994 e criança até 5 anos no colo), cancelamento até 3h antes com retenção máxima de **5%** (vs. **0%** em compra fora da agência até 7d pelo CDC art. 49) e validade de **12 meses** para remarcação (até **20%** pela Lei nº 11.975/2009), assistência por atraso (`> 1h` reacomodação/reembolso integral; `> 3h` alimentação e hospedagem se pernoite), franquia de bagagem (**30 kg** bagageiro + **5 kg** mão, excesso **0,5%/kg** da tarifa e transporte gratuito de equipamento PcD) e indenizações em UMRP (`3.000` parcial = R$ 876,92; `10.000` extravio = R$ 2.923,08), além das alçadas do JEC (`20/40 SM`).
  - **Trânsito, Multas, Pontos CNH & SNE (CTB) (`transito-ctb` / `avaliar_transito_ctb` / `POST /api/v1/transito-ctb`):** valores base e fatores multiplicadores (`1x`–`60x`) por gravidade, descontos de **20%** até o vencimento e **40% via SNE/CDT** (com alerta explícito sobre renúncia a defesa/recurso no art. 284 § 1º), teto escalonado de pontos (**40 / 30 / 20** pontos conforme gravíssimas em 12 meses e **40 pts EAR** com reciclagem preventiva **30–39 pts** pela Lei nº 14.071/2020), regra rigorosa da CNH Provisória (**PPD** art. 148 § 3º), imposição obrigatória de advertência por escrito (**art. 267 CTB** em leve/média sem infrações nos 12m anteriores) e decadência da NA (**30d**, art. 281 II) e NP (**180d** sem / **360d** com defesa prévia pela Lei nº 14.229/2021).
  - **Atendimento Prioritário, Meia-Entrada & Tramitação (PAPI) (`prioridades-meia-entrada` / `avaliar_prioridades_meia_entrada` / `POST /api/v1/prioridades-meia-entrada`):** prioridade presencial da Lei nº 10.048/2000 (redação **Lei nº 14.626/2023**: PcD, TEA, idosos 60+, gestantes, lactantes, criança de colo, obesos, mobilidade reduzida e **doador de sangue** por **120 dias** após prioridades do caput), superprioridade **80+** (Lei nº 13.466/2017), meia-entrada federal (**50%** pela Lei nº 12.933/2013 com cota de **40%** para estudante CIE, ID Jovem e PcD/TEA + acompanhante vs. idoso 60+ sem cota pelo art. 23 do Estatuto), tramitação prioritária judicial (**CPC art. 1.048**, incluindo doença grave e violência doméstica) e administrativa federal (**Lei nº 9.784/1999 art. 69-A**), credenciais de vaga especial no app CDT (**5%** idoso / **2%** PcD) e gratuidade urbana federal (**65+**).
- **Paridade Full-Stack, Hub UX Limpo & Zero-PII (`#48`):**
  - Integração limpa como submodos dentro dos painéis existentes (`#cons-mode` -> `antt`, `#regionais-mode` -> `transito_ctb`, `#pcd-mode` -> `prioridades_meia_entrada`), mantendo **7** domínios MCP, **8** chips de filtro e **6** cartões de triagem, e ampliando o Hub para **46** cards e **103** *presets*, com Service Worker `direitos-br-v0.23.0`, canais/rascunhos em [`web/report-tools.js`](web/report-tools.js), vínculo compartilhado em [`web/shared-state.js`](web/shared-state.js) e motor offline `BigInt` em [`web/engines/mobilidade_cidadania.js`](web/engines/mobilidade_cidadania.js) verificado em [`tests/test_mobilidade_cidadania_parity.py`](tests/test_mobilidade_cidadania_parity.py).
  - Ampliação da camada Zero-PII (`+10` chaves em `FORBIDDEN_PII_KEYS` e `+13` em `PII_FIELD_DENYLIST_RE`: `cnh`, `registro_cnh`, `ait`, `auto_infracao`, `numero_ait`, `bilhete_onibus`, `localizador_onibus`, `numero_cie`, `numero_ciptea`, `comprovante_doacao_numero`, `chassi`, `renavam`, `numero_cnh`), totalizando **55** ferramentas MCP base (`23` em `social`; **57** com `saude-dados`) e **63** rotas OpenAPI 3.1.

## [0.22.0] - 2026-12-07

### Adicionado

- **Contratos Imobiliários (Web, CLI, MCP, REST/OpenAPI) (`#44`, `src/direitos_br/rules/contratos_imobiliarios.py`):**
  - **Lei do Inquilinato (`inquilinato` / `avaliar_inquilinato` / `POST /api/v1/inquilinato`):** multa rescisória proporcional ao tempo restante (art. 4º, Lei nº 8.245/1991), isenção por transferência do empregador (aviso >= 30d) e contrato por prazo indeterminado (art. 6º), vedação à dupla garantia (art. 37, parágrafo único) e teto da caução em dinheiro de 3 meses (art. 38, § 2º), separação entre despesas condominiais ordinárias/extraordinárias e IPTU (arts. 22 e 23), regras de denúncia vazia (arts. 46 e 47) e alçadas do JEC (`20/40 SM`).
  - **Distrato de Imóvel na Planta / Loteamento (`distrato-imovel` / `avaliar_distrato_imovel` / `POST /api/v1/distrato-imovel`):** direito de arrependimento em 7 dias no estande (art. 67-A, § 10), atraso de obra (tolerância de 180d vs. resolução 100% em 60d ou indenização de 1% a.m. pelo art. 43-A), tetos de retenção na desistência (**25%** sem afetação / **50%** patrimônio de afetação na Lei nº 13.786/2018 vs. **10%** no loteamento Lei nº 6.766/1979 art. 32-A + fruição 0,5%/0,75% a.m. e corretagem destacada Súmula 543 / Tema 938 STJ).
- **Trabalho Complementar (Web, CLI, MCP, REST/OpenAPI) (`#45`, `src/direitos_br/rules/trabalho_complementar.py`):**
  - **Empregado Doméstico & Guia DAE eSocial (`empregado-domestico` / `simular_empregado_domestico` / `POST /api/v1/empregado-domestico`):** distinção de diarista (<= 2 dias/semana, LC nº 150/2015 art. 1º), guia DAE única do Simples Doméstico até o dia 20 (Lei nº 14.438/2022: 8% INSS patronal + 0,8% GILRAT + 8% FGTS + 3,2% reserva indenizatória + INSS/IRRF Lei nº 15.270/2025 - Salário-Família), vale-transporte (até 6%) e provisão mensal de 13º + férias/1/3 + encargos.
  - **Adicionais, DSR & Estabilidades CLT (`adicionais-clt` / `avaliar_adicionais_clt` / `POST /api/v1/adicionais-clt`):** horas extras 50%/100%, adicional noturno urbano (52m30s / fator 8/7 + 20%) e rural (lavoura/pecuária 25%, Lei nº 5.889/1973), regra de não-cumulação entre insalubridade (10%/20%/40% do SM) e periculosidade (30% do salário-base, CLT art. 193 § 2º / Tema 17 IRR TST), reflexo em DSR (Súmula 172 TST), FGTS 8% e estabilidades legais/CCT (gestante, acidente B91, CIPA, dirigente sindical e pré-aposentadoria).
- **Paridade Full-Stack, Zero-PII & Experiência do Cidadão (`#46`):**
  - Integração limpa como submodos dentro dos painéis existentes (`#panel-mcmv` -> `#moradia-mode` e `#panel-clt` -> `#clt-mode`), mantendo **8** chips de filtro e **6** cartões de triagem e expandindo o Hub para **43** cards e **94** *presets*, com Service Worker `direitos-br-v0.22.0`, rascunhos de protocolo em [`web/report-tools.js`](web/report-tools.js) e motor offline `BigInt` em [`web/engines/contratos_trabalho.js`](web/engines/contratos_trabalho.js) com paridade verificada em [`tests/test_contratos_trabalho_parity.py`](tests/test_contratos_trabalho_parity.py).
  - Ampliação da camada Zero-PII (`+12` chaves para matrícula imobiliária, inscrição IPTU, locador/locatário/fiador, CRECI, código eSocial, guia DAE e NIS do empregado), totalizando **52** ferramentas MCP base (`20` em `social`, `15` em `trabalho`; **54** com `saude-dados`) em **7** domínios e **60** rotas OpenAPI 3.1.

## [0.21.0] - 2026-12-07

### Adicionado

- **Domínio `tributario` (Web, CLI, MCP, REST/OpenAPI) (`#41`):**
  - **Isenção de IRPF por Doença Grave (`ir-doenca-grave` / `avaliar_ir_doenca_grave` / `POST /api/v1/tributario/ir-doenca-grave`):** 18 condições do rol taxativo da Lei nº 7.713/1988 (art. 6º, XIV/XXI + fibrose cística do art. 30, § 2º, Lei nº 9.250/1995), distinção aposentadoria/pensão × salário na ativa, dispensa de laudo oficial via Súmula 598 STJ, irrelevância de remissão sem sintomas (Súmula 627 STJ), restituição retroativa de até 60 meses/5 anos (CTN art. 168, I) e enquadramento no JEF até 60 SM.
  - **IRPF Anual Simplificado × Completo + Redutor Lei nº 15.270/2025 (`irpf-anual` / `avaliar_irpf_anual` / `POST /api/v1/tributario/irpf-anual`):** comparativo determinístico em `Decimal`/`BigInt` entre Desconto Simplificado (20% até R$ 17.640,00) e Deduções Legais (INSS, PGBL até 12%, dependentes R$ 2.275,08, educação R$ 3.561,50, saúde integral e pensão homologada), redutor anual da Lei nº 15.270/2025 (até R$ 60.000 e transição até R$ 88.200) e imposto mínimo de altas rendas acima de R$ 600.000/ano.
  - **Cashback da Reforma Tributária (`cashback` / `avaliar_cashback_reforma` / `POST /api/v1/tributario/cashback`):** elegibilidade pelo CadÚnico ativo + renda familiar per capita até 0,5 SM + CPF regular + residência no Brasil, percentuais diferenciados CBS/IBS por serviço essencial (energia, água/esgoto, gás natural, botijão GLP P13, telecomunicações e cesta básica/consumo geral) e transição temporal `2026-01` → `2026-10` → `2027-01` (LC nº 214/2025, LC nº 227/2026, Decreto nº 12.955/2026 e Res. CGIBS nº 6/2026).
- **Domínio `justica` (Web, CLI, MCP, REST/OpenAPI) (`#42`):**
  - **Gratuidade de Justiça, DPU/DPE e Juizados (`gratuidade` / `avaliar_gratuidade_acesso` / `POST /api/v1/justica/gratuidade`):** presunção da DPU (Res. CSDPU nº 240/2025: 2 SM / 0,5 SM per capita geral e 5 SM / 1 SM per capita em saúde), referência DPE (3 SM), presunção CLT até 40% do teto RGPS (art. 790, § 3º), gratuidade judicial do CPC (arts. 98–102) e roteamento JEC (20 SM sem advogado / 40 SM com advogado), JEF/JEFP (60 SM) ou Vara Comum.
  - **Pensão Alimentícia (`pensao` / `avaliar_pensao_alimenticia` / `POST /api/v1/justica/pensao`):** execução pelo rito da prisão civil até 3 parcelas vencidas + vincendas (CPC art. 528; Súmula 309 STJ) e penhora de parcelas anteriores, limite de desconto em folha até 50% (CPC art. 529, § 3º), cálculo proporcional por renda com teto global sugerido de 30% por alimentando, reajuste acumulado e orientação conforme Súmulas 358 e 621 do STJ.
- **Hub UX, Cross-Calc & Qualidade (`#43`):**
  - Integração limpa no Hub web (`v0.21.0`, **39** cards no hub, **85** presets guiados, 6º card de triagem *Imposto, IR & Justiça*, 8º chip de filtro compactado `tributario_justica`, pré-preenchimento compartilhado de renda/membros/saúde e Service Worker `direitos-br-v0.21.0`).
  - Ampliação da camada Zero-PII (`StrictZeroPIIModel`, `FORBIDDEN_PII_KEYS`, `PII_FIELD_DENYLIST_RE`, `web/engine.js`, `web/share-state.js`) bloqueando chaves tributárias/judiciais (`numero_recibo_irpf`, `recibo_irpf`, `oab`, `numero_autos`, `processo_judicial`, `chave_nfe`, `nome_alimentando`, etc.), chegando a **7** domínios, **48** ferramentas MCP base (**50** com `saude-dados`) e **56** rotas OpenAPI.

## [0.20.0] - 2026-12-07

### Adicionado

- **Domínio `financeiro` Core (`#39`, WBS 17.1 — `Pix MED 2.0`, `Rotativo 100%`, `Consignado`, `Superendividamento` & `SPC/Serasa`):**
  - Tabelas normativas versionadas em `src/direitos_br/domains/financeiro/data/` (`2026-01.toml`, `2026-10.toml` ativando rastreamento multicamadas do MED 2.0 e janela de 80 dias ao recebedor pela Res. BCB nº 493/2025 e IN BCB nº 766/2026 desde `26/10/2026`, e `2027-01.toml` provisório).
  - Endurecimento Zero-PII financeiro em [`core/zero_pii.py`](src/direitos_br/core/zero_pii.py), [`web/engine.js`](web/engine.js) e [`web/share-state.js`](web/share-state.js) com +16 chaves bloqueadas (`chave_pix`, `pix`, `conta_bancaria`, `numero_conta`, `agencia`, `numero_cartao`, `cartao_credito`, `cvv`, `codigo_barras`, `linha_digitavel`, `e2e_id`, `id_transacao`, `numero_bo`, `boletim_ocorrencia`, `senha`, `token`).
  - Quatro avaliadores puros em `Decimal` (`domains/financeiro/`):
    1. **Pix MED 2.0, Fraudes & Pacote Essencial (CMN nº 3.919/2010):** janela de 80 dias (vítima e recebedor em `2026-10`), prazos BCB (72h/7d/96h), Súmula 479 STJ (fortuito interno), devolução em dobro (CDC art. 42) e cesta gratuita (4 saques/2 extratos/2 transferências).
    2. **Teto do Rotativo (Lei nº 14.690/2023 & CMN nº 5.112/2023) & Margem Consignável:** trava de 100% (2x principal), margens INSS (`45%` — 35%+5%+5% + tetos 1,85%/2,46% a.m. + bloqueio 90d), BPC/LOAS (`35%`) e CLT Crédito do Trabalhador (`40%`, Lei nº 15.179/2025), além de desconto não autorizado.
    3. **Superendividamento (Lei nº 14.181/2021 & Decreto nº 11.567/2023):** verificação do comprometimento frente ao mínimo existencial (R$ 600,00 com ressalva STF ADPFs 1005/1006/1097), inclusão de consignado (Rec. CNJ 125/2021), plano em até 5 anos (60x / 180d carência) e carência bienal.
    4. **Negativação Indevida & Prescrição SPC/Serasa:** CDC art. 43 e Súmulas 323 (5 anos), 359 (notificação prévia), 385 (inscrição preexistente legítima) e 548 STJ (baixa em 5 dias úteis após quitação).
- **Paridade Full-Stack `financeiro` & Filtros por Categoria no Hub (`#40`, WBS 17.2):**
  - Subgrupo CLI (`direitos-br financeiro {params,pix-med,rotativo-consignado,superendividamento,negativacao}`), 4 ferramentas MCP `read_only` (`avaliar_pix_med_banco`, `avaliar_rotativo_consignado`, `avaliar_superendividamento`, `avaliar_negativacao_spc_serasa` -> **43** ferramentas base / **45** com `saude-dados` em **5** domínios + `/mcp/financeiro`), e 5 endpoints REST (`/api/v1/financeiro/*` -> **49** rotas OpenAPI 3.1).
  - Motor JavaScript `BigInt` (`web/engines/financeiro.js`) + `web/data/financeiro.json`, novo grupo *Bancos, Dívidas e Golpes* (4 cards -> **34** no Hub), painel único `#panel-financeiro` (4 submodos + 6 *presets*), 5ª situação na triagem guiada (`Golpe Pix, banco, dívida ou nome sujo`), chips de filtro por categoria `#hub-category-filters` integrados à busca em tempo real, rascunhos de protocolo em [`web/report-tools.js`](web/report-tools.js), vínculo não-destrutivo em [`web/shared-state.js`](web/shared-state.js), cache PWA `direitos-br-v0.20.0` e suítes `tests/test_financeiro_rules.py` + `tests/test_financeiro_parity.py`.

## [0.19.0] - 2026-12-07

### Adicionado

- **Publicação Automatizada no Official MCP Registry & Diretórios (`#37`, WBS 16.1):**
  - [`server.json`](server.json) atualizado para `0.19.0` expondo simultaneamente o pacote PyPI (`uvx direitos-br serve` / `stdio`) e o endpoint remoto `streamable-http` no Google Cloud Run (`https://direitos-br-osrkci2akq-rj.a.run.app/mcp`), acompanhado de [`glama.json`](glama.json) na raiz para reivindicação no diretório Glama.
  - Validação estendida em [`scripts/check_versions.py`](scripts/check_versions.py) conferindo `server.json.remotes` (HTTPS + `streamable-http`) e `glama.json` (`$schema` e `maintainers`).
  - Novo job `publish-mcp-registry` em [`.github/workflows/publish.yml`](.github/workflows/publish.yml) autenticando via GitHub OIDC (`id-token: write`, zero tokens estáticos), aguardando visibilidade no PyPI (`mcp-name: io.github.vstiago/direitos-br`), baixando `mcp-publisher` (`v1.8.23`) verificado criptograficamente com Sigstore Cosign, validando `server.json`, publicando e confirmando a listagem ativa na API `registry.modelcontextprotocol.io`.
- **Suporte Opt-in ao Catálogo Saúde (`saude-dados`) no Docker & Cloud Run (`#38`, WBS 16.2):**
  - [`Dockerfile`](Dockerfile) atualizado com `ARG INSTALL_SAUDE_DADOS=0`, `ARG SAUDE_DATA_REPO=vstiago/direitos-br` e `ARG SAUDE_DATA_TAG=""`, preservando a imagem padrão leve (`256Mi`, sem SQLite) e permitindo embutir `direitos-br[saude-dados]` + snapshot `data-saude-YYYY-MM` verificado por SHA-256 em `/app/data` (`DIREITOS_BR_DATA_DIR=/app/data`) quando habilitado.
  - Novo [`deploy/cloudbuild.yaml`](deploy/cloudbuild.yaml), atualização de [`deploy/cloudrun-deploy.sh`](deploy/cloudrun-deploy.sh) (`ENABLE_SAUDE_CATALOG=1` / `SAUDE_DATA_TAG`) e [`.github/workflows/cloudrun.yml`](.github/workflows/cloudrun.yml) (`CLOUDRUN_ENABLE_SAUDE_CATALOG`, inputs `enable_saude_catalog` e `saude_data_tag`, usando `--memory=256Mi` no padrão vs. `--memory=512Mi` quando ativo e smoke check automático de `/api/v1/saude/catalogo/status`).
  - Exclusão de `etl/` e `etl_out/` em [`.dockerignore`](.dockerignore) e atualização de documentação em [`docs/MCP_REGISTRY.md`](docs/MCP_REGISTRY.md) e [`docs/CLOUD_RUN_AND_TELEGRAM.md`](docs/CLOUD_RUN_AND_TELEGRAM.md).

## [0.18.0] - 2026-12-07

### Adicionado

- **Sessão Compartilhada Zero-PII Entre Calculadoras (`web/shared-state.js`, #33, WBS 15.1):**
  - Sincronização efêmera (`sessionStorage` + memória) entre as calculadoras do Hub Web (`renda_familiar`, `membros_familia`, `cadunico`, `bolsa_familia`, `pcd`, `salario_bruto`, `idade`, `dependentes`, `saldo_fgts` e `anos_trabalho`), com proteção explícita contra sobrescrita de campos editados manualmente ou preenchidos via *presets* / casos demonstrativos.
  - Barra superior de sessão (`#session-sync-bar`) com chips visíveis dos parâmetros reaproveitados, seletor de ativação (`#chk-session-sync`) e botão `"Novo atendimento (limpar tudo)"` (`#btn-new-session`).
- **Compartilhamento Offline por Link `#fragmento` & QR Code SVG Puro (`web/share-state.js`, `web/qrcode.js`, #34, WBS 15.2):**
  - Serialização estritamente Zero-PII no hash da URL (`#<aba>&s=<base64url>`), garantindo que nenhum parâmetro chegue ao servidor HTTP; filtragem com lista de permissão por calculadora, rejeição de identificadores pessoais (`PII_FIELD_DENYLIST_RE`) e sanitização de membros.
  - Encoder QR Code ISO/IEC 18004 puro em JavaScript offline (`Byte` mode, `ECC L`, versões `1–20`) gerando `<svg>` vetorial sem nenhuma dependência ou requisição externa, com fallback legível quando a configuração exceder o limite do QR.
- **Dossiê Imprimível A4, Cópia de Resumo & Texto para Protocolo (`web/report-tools.js`, `web/styles.css`, #35, WBS 15.3):**
  - Folha de impressão `@media print` em A4 ocultando formulários e navegação, exibindo cabeçalho com vigência e parâmetros aplicados (`#print-dossier-header`), cartões de resultado e rodapé legal com QR Code offline embutido opcional (`#chk-print-qr`) atualizado inclusive via `beforeprint`.
  - Barra de ações em todo resultado com `"Imprimir / Dossiê"`, `"Copiar resumo"`, `"Texto para protocolo"` (rascunhos Zero-PII pré-adaptados para Consumidor.gov.br/Procon/agências, Ouvidoria SUS 136/Defensoria e CRAS/INSS/MTE) e `"Compartilhar Link / QR"`.
- **Triagem Guiada por Situação Real & Promessa Anti-Golpe (`web/index.html`, `web/app.js`, #36, WBS 15.4):**
  - Painel de triagem rápida no topo do Hub organizado em **4 situações reais** (*Fui demitido ou saí do emprego*, *Proposta de emprego ou renda baixa*, *Remédio, SUS ou plano de saúde* e *Compra, voo, conta de luz ou internet*), expandindo atalhos diretos para cada calculadora e submodo.
  - Reforço visível da garantia gratuita anti-golpe no destaque principal e atualização do Service Worker para `direitos-br-v0.18.0` com pré-cache e estratégia *network-first* dos novos módulos.

## [0.17.0] - 2026-12-06

### Adicionado

- **Pipeline ETL Isolado de Saúde (`etl/saude/`, #30, `v0.17.0`):**
  - Pipeline desacoplado fora de `src/` (`etl/saude/{schema,anvisa,cnes,build}.py` e `etl/saude/README.md`) para download em streaming dos dados oficiais ANVISA (`DADOS_ABERTOS_MEDICAMENTOS.csv`) e DATASUS/CNES (`cnes_estabelecimentos_csv.zip` + *fallback* UBS) compilando `saude.sqlite.gz` + `manifest.json` (SHA-256) com travas mínimas (`--min-anvisa-rows` / `--min-cnes-rows`).
  - Workflow mensal automatizado [`.github/workflows/etl-saude-monthly.yml`](.github/workflows/etl-saude-monthly.yml) (dia 5 de cada mês e `workflow_dispatch`) publicando assets em releases `data-saude-YYYY-MM` com `--latest=false` para nunca sobrescrever a release principal do pacote; mantido fora da wheel PyPI (`publish.yml`) e dos testes de rede do CI core.
- **Extra Opcional `direitos-br[saude-dados]` & Catálogo Offline ANVISA/CNES (#31, `v0.17.0`):**
  - Extra opcional leve em `pyproject.toml` (`platformdirs>=4.2` e `rapidfuzz>=3.9`, com *fallbacks* padrão `pathlib` e `difflib`), preservando o núcleo PyPI e a página estática GitHub Pages 100% livres de SQLite pesado.
  - Subgrupo CLI `direitos-br data` (`sync saude` com validação SHA-256 e troca atômica; `status saude`) e subcomandos `direitos-br saude anvisa-genericos` e `direitos-br saude cnes-unidades`.
  - Modelos Zero-PII estritos (`AnvisaGenericosInput`, `CnesUnidadesInput`) restritos a busca textual sem PII, UF/município/IBGE ou grade quantizada em `0.01°` (~1,1 km), rejeitando CPF, CNS, nome, endereço e e-mail.
  - Exposição condicional no MCP (`consultar_genericos_anvisa`, `buscar_unidades_sus_cnes` -> **41** ferramentas / **5** no domínio `saude` e recurso `direitos://saude/catalogo/status` apenas quando sincronizado) e 3 rotas REST self-hosted (`GET /api/v1/saude/catalogo/status`, `POST /api/v1/saude/anvisa/genericos`, `POST /api/v1/saude/cnes/unidades` — **44** rotas OpenAPI 3.1, com `503` seguro quando o catálogo não foi sincronizado).
  - Bateria sintética 100% offline em `tests/test_saude_catalog.py` cobrindo ETL, verificação SHA-256, `rapidfuzz`/`difflib`, Zero-PII, CLI, MCP condicional e API HTTP/OpenAPI.

## [0.16.0] - 2026-12-06

### Adicionado

- **Domínio `saude` Core — Regras Puras & TOML Versionado (`Farmácia Popular`, `RENAME` e `Falta no SUS`, #28, `v0.16.0`):**
  - Tabelas normativas versionadas em `src/direitos_br/domains/saude/data/` (`2026-01.toml` sob Anexo LXXVII + Portaria GM/MS nº 6.613/2025, `2026-10.toml` com `Anexo LXXVII-A` / `Portaria GM/MS nº 12.091/2026`, e `2027-01.toml` provisório alinhado aos tetos de 7/60/210 SM e 1/2 SM).
  - **Farmácia Popular & Dignidade Menstrual:** avaliação de elegibilidade aos **41 itens 100% gratuitos** em **12 indicações** (incluindo dapagliflozina 10 mg para DM2 + DCV), validades distintas (`180` dias receita geral/fralda, `365` dias anticoncepcionais), retirada por terceiro (exigência de procuração/guarda/curatela), fraldas geriátricas (`60+` ou PcD com laudo, até `40` unidades a cada `10` dias) e Dignidade Menstrual (`10–49` anos, CadÚnico `<= R$ 218` ou estudante rede pública `<= 1/2 SM`, isenção em situação de rua, autorização Meu SUS Digital `180` dias / `40` absorventes em `56` dias e dispensa de responsável legal `< 16` anos); delegação unificada a partir de `rules/direitos_extras.py::evaluate_farmacia_popular`.
  - **RENAME (`CBAF` / `CESAF` / `CEAF` / `Oncologia` / `Hospitalar` / `Não Incorporado`):** roteamento determinístico entre Componente Básico (UBS/REMUME + alternativa PFPB), Estratégico (programas endêmicos MS), Especializado/Alto Custo (Grupos `1A`, `1B`, `2`, `3`, LME `90` dias para entrada e vigência `6` meses conforme Portaria GM/MS nº 13/2020, PCDT/exames/TCLE e aceitação de prescrição/LME particular), Oncologia CACON/UNACON (Leis `13.896/2019` 30d e `12.732/2012` 60d), Hospitalar (AIH) e fora da RENAME/CONITEC (`180 + 90` dias).
  - **Falta de Medicamento no SUS, Ouvidoria 136, Defensoria & STF (`Temas 6, 500 e 1.234` / `SVs 60 e 61`):** dossiê acionável e prazos (Disque 136 em `30 + 30` dias e tutela de urgência CPC art. 300), enquadramento automático de competência (**Justiça Federal/DPU** >= `210 SM`/ano ou sem registro Anvisa/Tema 500/CEAF 1A/CESAF vs. **Justiça Estadual/DPE** < `210 SM`/ano com ressarcimento interfederativo da União de `65%` geral / `80%` oncológico entre `7` e `210 SM` / `0%` <= `7 SM`), verificação de Juizado Especial (`<= 60 SM`), **6 requisitos cumulativos** da Súmula Vinculante nº 61 (STF Tema 6) e exceção estrita do Tema 500/STF.
  - Guardrails **Zero-PII** ampliados (`prontuario`, `numero_cns`, `numero_lme`, `numero_receita`, `cid`, `cid10`, `cid11`) sincronizados entre Pydantic e Web Engine.
- **Paridade Full-Stack do Domínio `saude` Core (#29, `v0.16.0`):**
  - Subgrupo CLI `direitos-br saude` (`params`, `farmacia-popular`, `rename`, `falta-sus`), **3** novas ferramentas MCP (`avaliar_farmacia_popular`, `avaliar_rename_sus`, `avaliar_falta_medicamento_sus`, totalizando **39** ferramentas em **4** domínios) + recurso `direitos://saude/parametros/vigente` e endpoint `POST /mcp/saude`, **4** novas rotas REST + OpenAPI 3.1 (`/api/v1/saude/*`, **41** rotas), módulo offline `BigInt` (`web/engines/saude.js` + `web/data/saude.json`), grupo de **3** cards + `#panel-saude` (**7** presets, totalizando **30** cards e **62+** presets no Hub Web), Service Worker `direitos-br-v0.16.0`, paridade Python × Node.js (`tests/test_saude_parity.py`) e validação headless Firefox.

## [0.15.0] - 2026-12-06

### Adicionado

- **Domínio `consumidor` — Regras Determinísticas, Regulatórias e Roteamento JEC (#25, #26, `v0.15.0`):**
  - Tabelas normativas versionadas em `src/direitos_br/domains/consumidor/data/` (`2026-01.toml`, `2026-10.toml` com transição das Resoluções ANAC nº 813/2026 e nº 819/2026 a partir de `26/10/2026`, e `2027-01.toml` provisório alinhado às alçadas do JEC).
  - **CDC (`Lei nº 8.078/1990`):** arrependimento em compras fora do estabelecimento (art. 49, 7d + frete), vícios de produto e serviço (arts. 18, 20, 26 e 50: 30d/90d + garantia contratual, troca imediata para produto essencial ou reparo `> 30d`), produto/serviço não solicitado (art. 39 III) e repetição em dobro (art. 42 + `STJ EAREsp 676.608/RS` / Tema 929).
  - **Passageiro Aéreo (`Resolução ANAC nº 400/2016`, `Res. 813/2026`, `Res. 819/2026` e `Convenção de Montreal`):** assistência material escalonada (revogação da faixa de 1h comunicação em `26/10/2026` + aviso digital art. 20 e ressarcimento excepcional arts. 25-A/25-B), alternativas art. 21 (`>= 4h` / cancelamento / alteração programada), preterição (`250`/`500 DES`), desistência `24h/7d` (art. 11) e bagagem (`7d`/`21d`, protesto `7d`, limites `1.131` / `1.519 DES` com conversão opcional em `Decimal`).
  - **Energia Elétrica (`REN ANEEL nº 1.000/2021` e `PRODIST Módulo 8`):** pedido administrativo de ressarcimento de danos elétricos (`PID`: 5 anos, vistoria `1 dia útil` refrigeração / `10d` geral, resposta `15d` `<= 90d` ou `30d`, pagamento `20d`, teto de 2 orçamentos), compensação automática na fatura (`24h` urbana / `48h` rural / `DIC`/`FIC`/`DMIC`), corte indevido (`4h`, gratuito) e religação atrasada (`24h`/`48h`).
  - **Telecomunicações (`Novo RGC — Resolução Anatel nº 765/2023`, vigente desde `02/09/2025`):** contestação de fatura em até 3 anos com suspensão automática de cobrança não paga e resposta em `30d` (ou devolução em dobro), cancelamento imediato com atendente / `2 dias úteis` sem atendente, multa de fidelidade proporcional (teto `12 meses` PF), desconto por interrupção (`horas / 720`) e corte indevido sem aviso prévio de `15 dias` ou com contestação aberta.
  - **Planos de Saúde (`RN ANS nº 566/2022`, `RN nº 623/2024`, `Lei nº 14.454/2022` e `STF ADI 7.265`):** prazos máximos em dias úteis (`0/3/7/10/14/21`), prazos de resposta conclusiva (`0/5/10/7` dias úteis), negativa dentro/fora do Rol verificando os **5 requisitos cumulativos** + pedido administrativo prévio da `ADI 7.265` e reembolso integral em `30 dias` por indisponibilidade de rede.
  - **Juizados Especiais Cíveis (`Lei nº 9.099/1995`):** cálculo automático das faixas de `20 SM` (sem advogado) e `40 SM` (com advogado/Defensoria) com citações (`LegalCitation`), prazos (`StatutoryDeadline`) e roteiro acionável para `Consumidor.gov.br`, Procon, agências reguladoras e JEC.
- **Paridade Full-Stack do Domínio `consumidor` (#27, `v0.15.0`):**
  - Subgrupo CLI `direitos-br consumidor` (`params`, `cdc`, `anac`, `aneel`, `anatel`, `ans`), **5** novas ferramentas MCP (`avaliar_direito_cdc`, `avaliar_voo_anac`, `avaliar_energia_aneel`, `avaliar_telecom_anatel`, `avaliar_plano_saude_ans`, totalizando **36** ferramentas) + recurso `direitos://consumidor/parametros/vigente` e endpoint `POST /mcp/consumidor`, **6** novas rotas REST + OpenAPI 3.1 (`/api/v1/consumidor/*`, **37** rotas), módulo navegador offline em `BigInt` (`web/engines/consumidor.js` + `web/data/consumidor.json`), novo grupo de 5 cards + `#panel-consumidor` (11 presets) no Hub Web, Service Worker `direitos-br-v0.15.0`, paridade estrita Python × Node.js (`tests/test_consumidor_parity.py`) e cobertura completa em CLI/HTTP/MCP/UI.

## [0.14.0] - 2026-12-05

### Adicionado

- **Arquitetura Modular por Domínios (`core/` + `domains/social/`, #23, `v0.14.0`):**
  - Extraídas as primitivas compartilhadas em `src/direitos_br/core/` (`zero_pii.py`, `money.py`, `citations.py`, `params_loader.py` e `registry.py`), incluindo os novos modelos estruturados `LegalCitation`, `StatutoryDeadline`, `ActionStep` e lista `FORBIDDEN_PII_KEYS` estendida para identificadores de consumidor, saúde e transporte (`cartao_sus`, `numero_carteirinha`, `codigo_reserva`, `localizador`, `pnr`, `unidade_consumidora`, `numero_protocolo`, `placa`, `chassi`, `renavam`, `numero_cnh`, `crm`, `numero_processo`, `passaporte`).
  - Organizadas as `31` ferramentas existentes em `src/direitos_br/domains/social/` (`social`: `18` tools + `trabalho`: `13` tools) com 100% de retrocompatibilidade para imports (`direitos_br.*`), CLI, API REST e suíte de testes existente.
- **Filtragem por Domínios no Servidor MCP (#24, `v0.14.0`):**
  - Refatorado `mcp_server.py` para expor `create_mcp_server(domains=None)` (com padrão `all` quando omitido), `resolve_domains`, flag `--domains` e `--list-domains` em `direitos-br-mcp` e `--domains` em `direitos-br serve`, além da variável de ambiente `DIREITOS_BR_DOMAINS`.
  - Adicionados endpoints Streamable HTTP escopados por domínio (`/mcp`, `/mcp/social` e `/mcp/trabalho`) em `http_app.py` com gerenciamento unificado de ciclo de vida via `AsyncExitStack`, além de `mcp_domains` e `mcp_scoped_endpoints` em `/health` e `/`.

## [0.13.0] - 2026-12-05

### Adicionado

- **Direitos PcD (#21, `v0.13.0`):**
  - **Passe Livre Interestadual Digital PcD:** regras completas pela `Lei nº 8.899/1994`, `Decreto nº 3.691/2000`, `Portarias Interministeriais nº 2 e nº 3/2026` (DOU 04/03/2026) e `Resolução CCGD/MGI nº 21/2024` (Registro de Referência PcD), com teto per capita de `1 SM` (`R$ 1.621,00` em 2026; `R$ 1.744,00` provisório em 2027), comprovação via CadÚnico ou API INSS, mínimo de `2` vagas gratuitas por veículo (`rodoviario`/`ferroviario`/`aquaviario`), reserva com `3h` de antecedência, até `5` acompanhantes cadastráveis (`1` por viagem com atestado CFM via gov.br) e prazo de `15` dias em `passelivre.antt.gov.br`.
  - **Isenção de Veículo PcD (IPI / LC nº 214/2025 + IOF × ICMS/IPVA UF):** transição normativa versionada entre `2026-01`/`2026-10` (`ipi_lei_8989`, IPI zero até `R$ 200.000,00`) e `2027-01` (`reforma_tributaria_lc214`: `LC nº 214/2025` arts. 149–155 e 420 com redação `LC nº 227/2026` — veículo nacional >= 4 portas até `R$ 200.000,00`, alíquota zero de CBS/IBS até `R$ 100.000,00` e Imposto Seletivo zero até `R$ 200.000,00`), abatimento de adaptações do teto, `STF ADIs nº 7.779/7.790` (grau leve e TEA nível 1), dispensa de adaptação/restrição (`LC nº 227/2026`/STJ), carência de `3` anos (exceção por perda total/furto), validade de `180` dias, isenção de IOF (`Lei nº 8.383/1991` art. 72 IV, deficiência física, `<= 127 cv`, `1` vez na vida) e separação explícita da legislação estadual de ICMS (`Convênios ICMS nº 38/2012, 147/2023 e 133/2026` até `31/12/2027`, referência R$ 70k/R$ 120k, alerta `auditiva`/`visual_monocular`) e IPVA.
- **Programas Federais com Execução Estadual/Regional (#22, `v0.13.0`):**
  - **CNH Social:** piso federal pela `Lei nº 15.153/2025` e `CTB` (arts. 140, `148-A § 10` exame toxicológico na 1ª CNH A/B e `320` custeio com multas): `>= 18` anos, alfabetização, CadÚnico (`<= 0,5 SM` per capita ou `<= 3 SM` totais) e trava anti-sobrepromessa (`eligible_pending_documentation` sempre que `edital_detran_uf_aberto=False`).
  - **Seguro-Defeso:** regras pela `Lei nº 10.779/2003`, `Lei nº 15.265/2025` (art. 37 — gestão operacional pelo MTE via Carteira de Trabalho Digital / Emprega Brasil) e `Lei nº 15.399/2026` (conversão MP nº 1.323/2025 — `1 SM/mês`, teto de `5` parcelas anuais, CadÚnico obrigatório **sem teto de renda**, biometria e REAP), RGP `>= 12m`, comprovação de venda/GPS `>= 6/12m`, janela `-30d` a `+90d`, cumulatividade restrita a pensão por morte/auxílio-acidente e alerta regional obrigatório de calendário UF/bacia (`eligible_pending_documentation` quando não confirmado).
- **Paridade completa (`v0.13.0`):** novos subcomandos CLI (`passe-livre-pcd`, `isencao-veiculo-pcd`, `cnh-social`, `seguro-defeso`), servidor MCP com **31** ferramentas `read_only`, OpenAPI 3.1 + REST com **31** rotas (`/api/v1/passe-livre-pcd`, `/api/v1/isencao-veiculo-pcd`, `/api/v1/cnh-social`, `/api/v1/seguro-defeso`), aritmética `BigInt` idêntica em `web/engine.js`, **22** cards no hub Web (**50** presets interativos com `#panel-pcd` e `#panel-regionais`), `sw.js` `direitos-br-v0.13.0` e **213** testes unitários/paridade/HTTP/MCP/UI.

## [0.12.0] - 2026-12-05

### Adicionado

- **Reforma Casa Brasil (#19, `v0.12.0`):** módulo determinístico em ponto fixo (`1e-18`) para reforma habitacional urbana (`Lei nº 14.620/2023`, art. 4º, VI; `Resoluções CMN nº 5.209/2025, 5.254/2025 e 5.301/2026`; `Portarias MCID nº 1.177/2025, 1.192/2025, 1.228/2025 e 499/2026` DOU 11/05/2026). Modela a transição de `2026-01` (2 faixas: até R$ 3.200 a 1,17% a.m. com FGHab e até R$ 9.600 a 1,95% a.m., R$ 5 mil–R$ 30 mil, 24–60m) para `2026-10`/`2027-01` (faixa única até R$ 13.000/mês, 0,99% a.m. equiv. 12,55% a.a., R$ 10 mil–R$ 50 mil, 36–72m, FGHab para todas as faixas), parcelas **Price** e **1ª SAC** com inversão de crédito máximo pelos `25%` da renda, trava `idade + prazo <= 80` anos, limite de 3 dentre 12 serviços, liberação `90%/10%` com fotos em `55` dias, dispensa de matrícula/escritura para moradia própria, bloqueio de uso do FGTS e nota operacional Caixa > R$ 5.000 (`MP nº 1.382/2026`).
- **FGTS Saque-Aniversário vs. Saque-Rescisão (#20, `v0.12.0`):** simulador completo pela `Lei nº 8.036/1990` (arts. 20-A, 20-C, 20-D e Anexo, redação `Lei nº 13.932/2019`) e `Resolução CCFGTS nº 1.130/2025`, cobrindo a tabela progressiva exata de 7 faixas (`50%`–`5%` + parcela adicional), janela trimestral de aniversário (com virada de ano em nov/dez), comparativo lado a lado na demissão (`sem_justa_causa` 40% vs. `acordo_mutuo` CLT art. 484-A 20%/80%), projeção exata do retorno ao Saque-Rescisão no **1º dia do 25º mês**, trava por contrato/saldo bloqueado em antecipação, transição de `5` para `3` parcelas em `01/04/2027` e nota sobre a `MP nº 1.331/2025` (até 23/12/2025).
- **Paridade completa (`v0.12.0`):** novos subcomandos CLI (`reforma-casa-brasil`, `fgts-saque-aniversario`), servidor MCP com **27** ferramentas `read_only`, OpenAPI 3.1 + REST com **27** rotas (`/api/v1/reforma-casa-brasil`, `/api/v1/fgts-saque-aniversario`), aritmética `BigInt` idêntica em `web/engine.js`, **18** cards no hub Web (`#reforma-casa-brasil` sob Moradia e `#fgts-saque-aniversario` sob CLT) e testes unitários/paridade/HTTP/MCP/UI (`190+` casos).

## [0.11.0] - 2026-12-05

### Adicionado

- **Programa de Aquisição de Alimentos — PAA (#16, `v0.11.0`):** módulo completo com CAF/DAP e dispensa coletiva indígena/tradicional, todas as 5 modalidades (`compra_doacao_simultanea`, `compra_direta`, `formacao_estoques`, `paa_leite`, `compra_institucional`), participação dupla CDS (R$ 30 mil), tetos emergenciais (R$ 30 mil / R$ 6 milhões), 1ª operação estoques (R$ 500 mil), multiórgão institucional, `+30%` orgânicos/agroecológicos e cota de 50% para mulheres (`Lei nº 14.628/2023`, `Decreto nº 11.802/2023`, `Decreto nº 13.099/2026`).
- **Programa Acredita (#17, `v0.11.0`):** avaliação dupla de **Acredita no Primeiro Passo** (CadÚnico 18–65 anos, microcrédito R$ 500–R$ 21.000 com 100% FGO, 16–17 anos qualificação, cota de 50% mulheres) e **ProCred 360** (MEI/ME `<= R$ 360 mil/ano`, 30% geral / 50% mulheres até R$ 150 mil/CNPJ, `SELIC + até 5,00% a.a.`, 48m / 6m carência), com ressalva explícita de análise bancária (`Lei nº 14.995/2024`, `Lei nº 13.999/2020`).
- **Move Brasil (#18, `v0.11.0`):** suporte completo a *Caminhões, Ônibus & Implementos BNDES* (teto R$ 50 mi, 120m, carência 12m, ref. 11,30% a.a., FGI), *Aplicativos & Taxistas* com versionamento por data (`2026-01` MP 1.359: R$ 150 mil / 72m / 12m vs. `2026-10` Lei nº 15.503/2026: R$ 200 mil / 84m / 6m, `>= 100` corridas, juros 12,60% geral × 11,50% mulher + até 10% itens de segurança, PEAC-FGI 80%) e *Entregadores 2 rodas* (0 km até 165cc/7,5kW ou bike 1kW sem CNH A, 48m, 100% FGO), com checklist documental, prazo gov.br de 10 dias úteis e ressalva de análise bancária.
- **Superfícies unificadas:** CLI (`paa`, `acredita`, `move-brasil`), servidor MCP (**25** ferramentas `read_only`), API REST + OpenAPI 3.1 (**25** rotas), calculadora Web Offline (`#paa` no grupo Campo e nova aba `#credito` com Acredita & Move Brasil em `BigInt`) e cobertura estendida em testes unitários, HTTP, MCP stdio e paridade Python × Node.js.

## [0.10.0] - 2026-12-05

- Issues fechadas: [#14](https://github.com/vstiago/direitos-br/issues/14) (`[WBS 7.1]`), [#15](https://github.com/vstiago/direitos-br/issues/15) (`[WBS 7.2]`) — Milestone `v0.10.0`

### Added

- **ProUni & FIES / FIES Social 2026** ([`src/direitos_br/rules/educacao_superior.py`](src/direitos_br/rules/educacao_superior.py), [#14](https://github.com/vstiago/direitos-br/issues/14)):
  - Parâmetros `[educacao_superior]` em `2026-01.toml`, `2026-10.toml` e *scaffold* provisório `2027-01.toml` com faixas per capita de **1,5 SM** (R$ 2.431,50 — bolsa integral 100%) e **3,0 SM** (R$ 4.863,00 — bolsa parcial 50%) para ProUni, nota ENEM `>= 450,00` e redação `> 0`, além da via de **professor da rede pública** em licenciatura/Pedagogia sem limite de renda.
  - Avaliação simultânea para **FIES regular** (`<= 3,0 SM` e mínimo familiar de 1 SM) e **FIES Social** (`<= 0,5 SM` per capita = R$ 810,50 + CadÚnico ativo, liberando até **100%** de financiamento, reserva de 50% das vagas e dispensa de comprovação na CPSA), além de sinalização para combinação ProUni 50% + FIES.
- **Pé-de-Meia Licenciaturas (CAPES / MEC)** ([`src/direitos_br/rules/educacao_superior.py`](src/direitos_br/rules/educacao_superior.py), [#15](https://github.com/vstiago/direitos-br/issues/15)):
  - Implementação da Portaria CAPES nº 6/2025 e Edital CAPES nº 2/2026: ingresso presencial via Sisu, ProUni ou FIES com média ENEM `>= 650,00`, totalizando **R$ 1.050,00/mês** (**R$ 700,00** bolsa livre + **R$ 350,00** poupança) por até **48 meses** (até **R$ 50.400,00** no curso), com alerta explícito sobre o ingresso na rede pública básica em até **5 anos**.
- **Paridade Full-Stack: CLI, 22 Ferramentas MCP, REST, OpenAPI 3.1 & 5º Grupo Web (`Educação e Faculdade`)**:
  - Novos subcomandos CLI (`prouni-fies`, `pe-de-meia-licenciaturas`), novas ferramentas MCP somente leitura (`avaliar_prouni_fies`, `simular_pe_de_meia_licenciaturas` — totalizando **22** tools) e endpoints REST + OpenAPI 3.1 (`/api/v1/prouni-fies`, `/api/v1/pe-de-meia-licenciaturas` — totalizando **22** paths).
  - Paridade centavo-a-centavo em JavaScript `BigInt` (`web/engine.js`) e novos cards no Hub Web (**Educação e Faculdade**: `#educacao`, `#prouni`, `#fies`, `#licenciaturas`) com 4 presets.

## [0.9.0] - 2026-12-05

- Commits: [`bc13dd9`](https://github.com/vstiago/direitos-br/commit/bc13dd9) (Refs [#12](https://github.com/vstiago/direitos-br/issues/12)), [`5fa5521`](https://github.com/vstiago/direitos-br/commit/5fa5521) (Refs [#12](https://github.com/vstiago/direitos-br/issues/12)), [`eaa7d58`](https://github.com/vstiago/direitos-br/commit/eaa7d58) (Closes [#12](https://github.com/vstiago/direitos-br/issues/12))

### Added

- **Salário-Família Integrado ao Salário Líquido CLT** ([`src/direitos_br/rules/irpf_clt.py`](src/direitos_br/rules/irpf_clt.py), [#12](https://github.com/vstiago/direitos-br/issues/12)):
  - Parâmetros `[inss_beneficios]` nas tabelas `2026-01.toml`, `2026-10.toml` e `2027-01.toml` com limite de remuneração de **R$ 1.980,38** e cota de **R$ 67,54/dependente** (Portaria Interministerial MPS/MF nº 13/2026), somados ao líquido CLT via `dependentes_salario_familia` / `--dependentes-sf` sem integrar a base de INSS ou IRRF.
- **Benefícios Previdenciários INSS (RGPS)** ([`src/direitos_br/rules/inss_beneficios.py`](src/direitos_br/rules/inss_beneficios.py), [#12](https://github.com/vstiago/direitos-br/issues/12)):
  - **Auxílio por Incapacidade Temporária** (`IncapacidadeTemporariaInput`/`Result`): cálculo de 91% do salário de benefício com trava na média dos 12 últimos salários (art. 29 § 10), piso/teto RGPS, carência de 12 meses ou isenção por acidente/doença grave e rateio de 15 dias pelo empregador na CLT.
  - **Salário-Maternidade** (`SalarioMaternidadeInput`/`Result`): 120 dias (180 dias na Empresa Cidadã CLT; 14 dias em aborto não criminoso), carência zero para CLT/doméstica/avulsa e **1 contribuição** para MEI/CI/facultativa pós-STF ADI 2.110 (IN PRES/INSS nº 188/2025).
  - **Pensão por Morte** (`PensaoMorteInput`/`Result`): cota EC nº 103/2019 de **50% + 10%/dependente** (ou 100% com dependente inválido/PcD grave), piso de 1 SM quando única fonte formal de renda e tabela completa de duração do cônjuge por idade (Portaria ME nº 424/2020).
- **Paridade Full-Stack: CLI, 20 Ferramentas MCP, REST, OpenAPI 3.1 & Aba INSS Unificada**:
  - Novos subcomandos CLI (`incapacidade`, `salario-maternidade`, `pensao-morte`), novas ferramentas MCP somente leitura (`simular_auxilio_incapacidade`, `simular_salario_maternidade`, `simular_pensao_morte` — totalizando **20** tools) e endpoints REST + OpenAPI 3.1 (`/api/v1/inss-incapacidade`, `/api/v1/inss-maternidade`, `/api/v1/inss-pensao-morte` — totalizando **20** paths).
  - Paridade centavo-a-centavo em JavaScript `BigInt` (`web/engine.js`, validada em `2026-06-15`, `2026-10-15` e `2027-01-15` via `tests/test_web_parity.py`) e submodos na aba **INSS & Benefícios** (`#inss`, `#incapacidade`, `#maternidade`, `#pensao-morte`) + Salário-Família na aba Salário/IRPF (`#salario-familia`).

## [0.8.0] - 2026-12-05

- Commits: [`d50fc64`](https://github.com/vstiago/direitos-br/commit/d50fc64) (Refs [#11](https://github.com/vstiago/direitos-br/issues/11)), [`1b34503`](https://github.com/vstiago/direitos-br/commit/1b34503) (Refs [#11](https://github.com/vstiago/direitos-br/issues/11)), [`ab31c7d`](https://github.com/vstiago/direitos-br/commit/ab31c7d) (Closes [#11](https://github.com/vstiago/direitos-br/issues/11))

### Added

- **Simulador MEI 2026/2027 (LC nº 238/2026) & Comparador CLT × PJ (Simples Nacional)** ([`src/direitos_br/rules/mei_clt_pj.py`](src/direitos_br/rules/mei_clt_pj.py), [#11](https://github.com/vstiago/direitos-br/issues/11)):
  - Parâmetros normativos `[mei]` e `[simples_nacional]` (Anexos III e V com Fator R de 28%, sublimite R$ 3,6M e teto R$ 4,8M; *scaffold* provisório 2027 com teto MEI da LC nº 238/2026 de **R$ 110 mil** e 2 empregados) em `2026-01.toml`, `2026-10.toml` e `2027-01.toml`.
  - Modelos Zero-PII `MeiInput`/`MeiResult` cobrindo as 6 categorias MEI (comércio/indústria, serviços, misto e caminhoneiro ICMS/ISS/ambos), DAS mensal exato, limite anual proporcional, regras de excesso `<= 20%` vs. desenquadramento retroativo, parcela isenta no IRPF (`32%`/`8%`) e cobertura previdenciária.
  - Modelos Zero-PII `ComparadorCltPjInput`/`ComparadorCltPjResult` comparando pacote anual CLT (11 salários + férias com 1/3 + 13º + FGTS 8% + benefícios) contra PJ (Simples Nacional Fator R `>= 28%` Anexo III, Anexo V ou MEI, pró-labore, INSS 11% e IRRF Lei nº 15.270/2025).
- **Paridade Full-Stack: CLI, 17 Ferramentas MCP, REST, OpenAPI 3.1 & 10ª Aba Web (`#mei`)**:
  - Novos subcomandos CLI (`mei`, `clt-vs-pj`), novas ferramentas MCP somente leitura (`simular_mei`, `comparar_clt_pj` — totalizando **17** tools) e endpoints REST + OpenAPI 3.1 (`/api/v1/mei`, `/api/v1/clt-vs-pj` — totalizando **17** paths).
  - Paridade centavo-a-centavo em JavaScript `BigInt` (`web/engine.js`, validada em `2026-06-15`, `2026-10-15` e `2027-01-15` via `tests/test_web_parity.py`) e 10ª aba Web (`#mei` / `#pj` / `#simples` / `#clt-vs-pj`) com 4 presets em 1 clique.

## [0.7.0] - 2026-12-05

- Commits: [`bb002fd`](https://github.com/vstiago/direitos-br/commit/bb002fd) ([#8](https://github.com/vstiago/direitos-br/issues/8)), [`ec2dc1c`](https://github.com/vstiago/direitos-br/commit/ec2dc1c) ([#9](https://github.com/vstiago/direitos-br/issues/9)), [`9e0c39f`](https://github.com/vstiago/direitos-br/commit/9e0c39f) (Refs [#10](https://github.com/vstiago/direitos-br/issues/10)), [`e8140c6`](https://github.com/vstiago/direitos-br/commit/e8140c6) ([#10](https://github.com/vstiago/direitos-br/issues/10))

### Added

- **Calculadora de Rescisão Trabalhista CLT (TRCT)** ([`src/direitos_br/rules/rescisao_clt.py`](src/direitos_br/rules/rescisao_clt.py), [#8](https://github.com/vstiago/direitos-br/issues/8)):
  - Modelos Zero-PII `RescisaoCltInput`/`RescisaoCltResult` cobrindo 5 modalidades (`sem_justa_causa`, `acordo_mutuo` art. 484-A CLT, `pedido_demissao`, `justa_causa`, `termino_contrato_prazo`).
  - Aviso prévio proporcional da Lei nº 12.506/2011 (30d + 3d/ano até o teto de 90d), projeção em avos de 13º e férias (OJ 82 SDI-1 TST), tributação separada INSS/IRRF (saldo de salário vs. 13º proporcional; férias e aviso indenizados isentos), multa rescisória de 40%/20% e cálculo de saque do FGTS + elegibilidade ao Seguro-Desemprego.
- **Calculadoras Isoladas de Férias (+ Abono Pecuniário) & 13º Salário** ([`src/direitos_br/rules/ferias_decimo_terceiro.py`](src/direitos_br/rules/ferias_decimo_terceiro.py), [#9](https://github.com/vstiago/direitos-br/issues/9)):
  - Recibo completo de férias (`5`–`30` dias) com terço constitucional, conversão de até `10` dias em abono pecuniário isento de INSS e IRRF (art. 143 CLT) e adiantamento opcional da 1ª parcela do 13º sem encargos imediatos.
  - Cálculo da 1ª e 2ª parcelas do 13º salário com tributação exclusiva na fonte (INSS + IRRF 2026 com redução da Lei nº 15.270/2025, art. 3º-A § 3º) e depósito mensal FGTS 8%.
- **Paridade Full-Stack: CLI, 15 Ferramentas MCP, API REST, OpenAPI 3.1, Web App & Bot** ([#10](https://github.com/vstiago/direitos-br/issues/10)):
  - Novos subcomandos CLI (`rescisao`, `ferias`, `decimo-terceiro`), novas ferramentas MCP somente leitura (`simular_rescisao_clt`, `calcular_ferias_clt`, `calcular_decimo_terceiro` — totalizando **15** tools) e endpoints REST + OpenAPI 3.1 (`/api/v1/rescisao-clt`, `/api/v1/ferias`, `/api/v1/decimo-terceiro` — totalizando **15** paths).
  - Paridade centavo-a-centavo em JavaScript `BigInt` (`web/engine.js` validado em `tests/test_web_parity.py` em `2026-06-15`, `2026-10-15` e `2027-01-15`), 9ª aba Web (`#clt`, `#rescisao`, `#ferias`, `#decimo-terceiro`) com presets em 1 clique e fluxo `/rescisao` no `ChatEngine` Zero-PII (8 botões no menu principal).

## [0.6.0] - 2026-12-05

- Commits: [`8826b00`](https://github.com/vstiago/direitos-br/commit/8826b00) ([#4](https://github.com/vstiago/direitos-br/issues/4)), [`2a7cae2`](https://github.com/vstiago/direitos-br/commit/2a7cae2) ([#5](https://github.com/vstiago/direitos-br/issues/5)), [`5184b8b`](https://github.com/vstiago/direitos-br/commit/5184b8b) ([#6](https://github.com/vstiago/direitos-br/issues/6)), [`43a9d26`](https://github.com/vstiago/direitos-br/commit/43a9d26) ([#7](https://github.com/vstiago/direitos-br/issues/7))

### Added

- **PWA Offline-First Instalável** ([`web/manifest.webmanifest`](web/manifest.webmanifest), [`web/sw.js`](web/sw.js), [`web/icons/`](web/icons/), [#4](https://github.com/vstiago/direitos-br/issues/4)):
  - Service Worker versionado com pré-cache do shell e `web/data/params.json` (sem interceptar rotas dinâmicas ou CDNs externas), ícones SVG + PNG (`192x192`, `512x512` e *maskable*) e testes estáticos em `tests/test_web_assets.py`.
- **SEO JSON-LD, Preview Social (`og:image`), Deep-Linking & Presets por Aba** ([`web/index.html`](web/index.html), [`web/app.js`](web/app.js), [`web/og-image.png`](web/og-image.png), [#5](https://github.com/vstiago/direitos-br/issues/5)):
  - Dados estruturados `schema.org` (`WebApplication` + `FAQPage`), banner social `1200x630` (`og:image` / Twitter Card), navegação direta por hash (`#familia`, `#emprego`, `#irrf`/`#salario`, `#mcmv`, `#seguro`, `#abono`, `#inss`, `#pronaf`) e exemplos anônimos em 1 clique em todas as abas.
- **Publicação PyPI OIDC & GitHub Releases Automáticos** ([`.github/workflows/publish.yml`](.github/workflows/publish.yml), [#6](https://github.com/vstiago/direitos-br/issues/6)):
  - Workflow em tags `v*` validando suíte completa e conteúdo da wheel (`.toml` + `py.typed`), gerando release no GitHub com notas do `CHANGELOG.md` e pronto para OIDC Trusted Publishing (`ENABLE_PYPI_PUBLISH`).
- **Official MCP Registry (`server.json`) & Check de Versão** ([`server.json`](server.json), [`scripts/check_versions.py`](scripts/check_versions.py), [`docs/MCP_REGISTRY.md`](docs/MCP_REGISTRY.md), [#7](https://github.com/vstiago/direitos-br/issues/7)):
  - Manifesto `io.github.vstiago/direitos-br`, marcador de propriedade `mcp-name:` no `README.md` e verificação automática em CI (`ci.yml` e `publish.yml`).

## [0.5.1] - 2026-12-05

- Commits: [`c9bad32`](https://github.com/vstiago/direitos-br/commit/c9bad32) ([#1](https://github.com/vstiago/direitos-br/issues/1)), [`3c2f37c`](https://github.com/vstiago/direitos-br/commit/3c2f37c) ([#2](https://github.com/vstiago/direitos-br/issues/2)), [`4048b7a`](https://github.com/vstiago/direitos-br/commit/4048b7a) (Refs [#3](https://github.com/vstiago/direitos-br/issues/3))

### Added

- **Fluxo `Salário Líquido & IRPF 2026` no Bot Zero-PII** ([`src/direitos_br/bot/engine.py`](src/direitos_br/bot/engine.py), [#1](https://github.com/vstiago/direitos-br/issues/1)):
  - Novo botão principal (`Salário & IRPF`), comandos `/salario` e `/irrf`, fluxo guiado de 4 perguntas com `run_salario_liquido`, redução da Lei nº 15.270/2025 e FGTS 8%, além de guardrails anti-PII e testes em `tests/test_bots.py`.
- **OpenAPI 3.1 (`/openapi.json`) & Documentação Zero-CDN (`/docs`)** ([`src/direitos_br/openapi_spec.py`](src/direitos_br/openapi_spec.py), [#2](https://github.com/vstiago/direitos-br/issues/2)):
  - Schema OpenAPI `3.1.0` gerado dinamicamente dos modelos Pydantic v2 (`additionalProperties: false` preservado), explorador HTML leve Zero-CDN em `/docs` e listagem em `/`, `README.md` e `web/llms.txt`.
- **Runbook Cloud Run, WIF & Telegram Webhook** ([`docs/CLOUD_RUN_AND_TELEGRAM.md`](docs/CLOUD_RUN_AND_TELEGRAM.md), Refs [#3](https://github.com/vstiago/direitos-br/issues/3)):
  - Guia operacional passo a passo para sincronização segura no Cloud Run (`--min-instances=0`), Workload Identity Federation e registro de webhook `@BotFather` no Telegram.

## [0.5.0] - 2026-12-05

- Commit principal: [`9eead1a`](https://github.com/vstiago/direitos-br/commit/9eead1a02a5194a1492f277feeb0bbef2014b345)

### Added

- **Salário Líquido CLT, INSS Progressivo & IRPF 2026** (`src/direitos_br/rules/irpf_clt.py`):
  - Tabelas `[inss_contribuicao]` (Portaria Interministerial MPS/MF nº 13/2026: faixas de 7,5% a 14%, teto de R$ 8.475,55, desconto máximo de R$ 988,09) e `[irrf]` (Lei nº 15.270/2025: isenção até R$ 5.000,00/mês e redução gradual até R$ 7.350,00/mês; desconto simplificado mensal de R$ 607,20 vs. deduções legais) adicionadas a `2026-01.toml`, `2026-10.toml` e `2027-01.toml`.
  - Modelos Zero-PII `SalarioLiquidoInput`, `InssFaixaDetalhe` e `SalarioLiquidoResult`, além do depósito patronal de FGTS (8%).
  - Subcomando CLI `direitos-br salario-liquido`.
  - 12ª ferramenta MCP somente leitura: `calcular_salario_liquido_irrf`.
  - Endpoint REST Zero-PII `POST /api/v1/salario-liquido`.
  - Aba **Salário & IRPF 2026** (`panel-irrf`) na Calculadora Web Zero-PII com paridade `BigInt` exata em `web/engine.js` e `web/data/params.json`.
- **Descoberta para Agentes de IA (`web/llms.txt`):** Guia estruturado em Markdown com parâmetros normativos, todas as 12 ferramentas MCP, endpoints REST e tag `<link rel="alternate" type="text/plain" href="llms.txt" title="LLMs Guide" />` em `web/index.html`.
- Suíte de testes em `tests/test_irpf_clt.py` e extensão de `tests/test_web_parity.py`, `tests/test_http_app.py` e `tests/test_mcp_stdio.py`.

## [0.4.0] - 2026-12-05

- Commits: [`b4c4903`](https://github.com/vstiago/direitos-br/commit/b4c4903af8a40bd629b563cb0174fbf66be055ec), [`b9a3c07`](https://github.com/vstiago/direitos-br/commit/b9a3c07) (SEO), [`1727406`](https://github.com/vstiago/direitos-br/commit/1727406) (Google Search Console)

### Added

- **Minha Casa, Minha Vida (MCMV) 2026** (`src/direitos_br/rules/mcmv.py`):
  - Enquadramento nas Faixas Urbanas 1–4 (R$ 3.200 / R$ 5.000 / R$ 9.600 / R$ 13.000 em `2026-10` via Portaria MCID nº 333/2026; ou limites iniciais em `2026-01`) e Faixas Rurais 1–3, tetos de imóvel (R$ 275 mil / R$ 400 mil / R$ 600 mil), subsídio FGTS regional (até R$ 65 mil no Norte / R$ 55 mil nas demais regiões), isenção de 100% na Faixa 1 subsidiada para BF/BPC, juros FGTS (4,0%–10,0% a.a.) e simulação de parcelas SAC e Price.
  - CLI (`direitos-br mcmv`), 11ª ferramenta MCP (`simular_minha_casa_minha_vida`), endpoint REST `POST /api/v1/mcmv`, aba Web e testes em `tests/test_mcmv.py`.
- **Bots Zero-PII (Telegram & WhatsApp Cloud API)** (`src/direitos_br/bot/`):
  - Máquina de estados `ChatEngine` com sessões efêmeras em RAM (expiração de 15 minutos, limite de 5.000 sessões), HMAC-SHA256 com chave aleatória em memória e detecção/descarte automático de possível PII (`contains_possible_pii`).
  - Cliente Telegram (`polling` via `direitos-br telegram poll` e webhook `POST /webhooks/telegram` validando `X-Telegram-Bot-Api-Secret-Token`).
  - Adaptador WhatsApp Business Cloud API (`GET`/`POST /webhooks/whatsapp` com validação HMAC-SHA256 `X-Hub-Signature-256`) e 525 linhas de testes em `tests/test_bots.py`.
- **SEO & Indexação:** Adicionados `web/robots.txt`, `web/sitemap.xml`, link canônico e verificação Google Search Console (`web/google92b539d17b95fd22.html`) para o GitHub Pages, além de cabeçalho `X-Robots-Tag: noindex, nofollow` para rotas dinâmicas/espelho no Cloud Run (`src/direitos_br/http_app.py`).

## [0.3.0] - 2026-12-05

- Commit: [`fec74dc`](https://github.com/vstiago/direitos-br/commit/fec74dca57d713f5e1478e99a662d8689e846f8d)

### Added

- **Servidor HTTP ASGI de Produção (Cloud Run):** `src/direitos_br/http_app.py` com transporte MCP Streamable HTTP stateless (`POST /mcp`), endpoints REST Zero-PII (`/health`, `/api/v1/params`, `/api/v1/checkup`, `/api/v1/bolsa-familia`, `/api/v1/bpc-loas`, `/api/v1/simular-emprego-bf`, `/api/v1/seguro-desemprego`, `/api/v1/abono-salarial`, `/api/v1/inss-aposentadoria`, `/api/v1/pronaf`), `Dockerfile`, `deploy/cloudrun-deploy.sh` e workflow `.github/workflows/cloudrun.yml`.
- **Calculadora Web Estática Zero-PII (GitHub Pages):** Interface em Vanilla HTML/CSS/ES Modules (`web/index.html`, `web/app.js`, `web/styles.css`), motor `web/engine.js` com aritmética exata em `BigInt`, exportador automático `scripts/export_web_params.py` -> `web/data/params.json` e workflow `.github/workflows/pages.yml`.
- **Testes de Paridade & HTTP:** `tests/test_web_parity.py` (executando Node.js contra `web/engine.js` para garantir igualdade centavo-a-centavo com o motor Python em todas as versões TOML) e `tests/test_http_app.py`.

## [0.2.0] - 2026-12-05

- Commits: [`b84bf26`](https://github.com/vstiago/direitos-br/commit/b84bf264d0c7ef2743bcd7d5835e4e1d36c1910c), [`ed1e5b4`](https://github.com/vstiago/direitos-br/commit/ed1e5b4) (CI pin)

### Added

- **Módulos Trabalhistas, Previdenciários e Rurais (Fase 2):**
  - `src/direitos_br/rules/seguro_desemprego.py`: cálculo de parcelas e faixas (`clt_formal`, `domestico`, `resgatado`; piso R$ 1.621,00 e teto R$ 2.518,65 em 2026).
  - `src/direitos_br/rules/abono_salarial.py`: PIS/PASEP 2026 (ano-base 2024, limite R$ 2.766,00/mês, 1/12 avos com arredondamento oficial para cima).
  - `src/direitos_br/rules/inss_aposentadoria.py`: 6 regras do RGPS (Urbana, Pontos `93F/103M`, Idade Progressiva `59a6m/64a6m`, Pedágio 50%, Pedágio 100% e Rural/Segurado Especial) com estimativa de RMI.
  - `src/direitos_br/rules/pronaf.py`: enquadramento CAF e linhas do Plano Safra 2026/2027 (PRONAF B, A/A-C, Custeio Alimentos, Mais Alimentos, Jovem, Mulher).
- ***Scaffold* normativo `2027-01.toml`:** `provisional = true` com escalonamento constitucional da EC nº 103/2019 (`94/104` pontos, `60/65` anos na idade progressiva) e projeção provisória marcada com `TODO`.
- Subcomandos CLI, ferramentas MCP (`7` a `10`) e suítes `tests/test_seguro_desemprego.py`, `tests/test_abono_salarial.py`, `tests/test_inss_aposentadoria.py` e `tests/test_pronaf.py`.

## [0.1.0] - 2026-12-05

- Commit: [`e774598`](https://github.com/vstiago/direitos-br/commit/e7745985cddbb4a0c7c7e9077ef4900dcaa34a1e)

### Added

- **Núcleo Determinístico Zero-PII:** Modelos Pydantic v2 `StrictZeroPIIModel` (`extra="forbid"`), aritmética exata em `Decimal` (`src/direitos_br/rules/common.py`) e carregamento de tabelas normativas versionadas (`2026-01.toml` e `2026-10.toml` com reajuste do Bolsa Família via Decreto nº 13.120/2026).
- **11 Programas Sociais Federais:**
  - Bolsa Família (`bolsa_familia.py`): BRC, piso, BPI, BVF, Regra de Proteção (`post_2025_07` 18 meses vs. `pre_2025_07` 24 meses), Retorno Garantido (36 meses) e simulador de transição para emprego formal.
  - BPC/LOAS & Auxílio-Inclusão (`bpc_loas.py`): auditoria em trilha dupla (INSS administrativa `<= 1/4 SM` vs. judicial excluindo Bolsa Família e deduzindo gastos médicos contínuos -> `potentially_eligible_judicial`).
  - Tarifas Sociais & Gás do Povo (`tarifas_sociais.py`, `gas_do_povo.py`): Luz do Povo (TSEE Faixa 1 gratuita até 80 kWh/mês e Desconto Social Faixa 2 até 120 kWh/mês), Tarifa Social de Água e Gás do Povo (4 ou 6 recargas/ano).
  - Educação & Direitos Extras (`pe_de_meia.py`, `direitos_extras.py`): Pé-de-Meia (Regular e EJA), Farmácia Popular, Dignidade Menstrual, ID Jovem, Carteira do Idoso e Isenção ENEM/Concursos.
- **CLI (`direitos-br`) e Servidor MCP SDK v2 (`direitos-br-mcp`, `stdio`):** Primeiras 6 ferramentas somente leitura + recurso `direitos://parametros/vigente`.
- Workflow CI (`.github/workflows/ci.yml`) com `ruff`, `mypy --strict` e `pytest`.
