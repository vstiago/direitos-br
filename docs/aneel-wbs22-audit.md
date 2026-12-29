# Auditoria Regulatória e de Dados — WBS 22.0 (ANEEL)

> **Issue:** #85 (Epic #84) | **Data da auditoria:** 2026-12-29 | **Status:** Gate documental concluído com pendências explícitas de conferência literal no PDF oficial e no primeiro run do GitHub Actions (#86).

Este documento consolida a auditoria primária e secundária exigida pelo gate **WBS 22.0** antes do congelamento de:
- constantes normativas `[aneel.prodist]` e correções em `src/direitos_br/domains/consumidor/` e `src/direitos_br/rules/tarifas_sociais.py` (**WBS 22.3 / #88**);
- filtros de extração e schema `postos_ponta.json` / `aneel-tarifas-v1` em `etl/aneel/` (**WBS 22.1 / #86**).

Regra de rigor aplicada em todo o documento: cada afirmação distingue explicitamente o que foi **confirmado** (em código local ou em fontes públicas consultadas pelo coordenador) do que permanece **pendente de validação** no PDF oficial da ANEEL ou no ambiente com acesso direto à API CKAN (GitHub Actions). Nenhum parâmetro tarifário ou constante normativa foi fabricado.

---

## 1. Conectividade e Limitações de Rede na VM

Testes sancionados executados diretamente desta VM (requisições HTTP `GET` simples, `timeout=30s`, `User-Agent: direitos-br-audit/0.1`, sem retries e sem qualquer tentativa de contorno de controles de acesso/Cloudflare):

| Endpoint testado | Método | Resultado exato | Observação |
| --- | --- | --- | --- |
| `https://dadosabertos.aneel.gov.br/api/3/action/package_show?id=5a583f3e-1646-4f67-bf0f-69db4203e89e` | `GET` (30s) | `URL_ERROR: TimeoutError: timed out` | Sem resposta HTTP/JSON |
| `https://dadosabertos.aneel.gov.br/api/3/action/package_show?id=613e6b74-1a4b-4c48-a231-096815e96bd5` | `GET` (30s) | `URL_ERROR: TimeoutError: timed out` | Sem resposta HTTP/JSON |
| `https://dadosabertos.aneel.gov.br/api/3/action/package_show?id=indqual-municipio` | `GET` (30s) | `URL_ERROR: TimeoutError: timed out` | Sem resposta HTTP/JSON |
| `https://www2.aneel.gov.br/` (referência CEDOC / PDF PRODIST Mód. 8 v14) | Consulta do coordenador | `HTTP 403` (Cloudflare) | Não contornado; pendências listadas na Seção 3.4 |

**Consequência operacional:**
- A leitura ao vivo do JSON CKAN e de amostras CSV/Parquet (cabeçalhos literais, `last_modified`, variantes de `DscComponenteTarifario` e `DscUnidade`) **não pôde ser feita desta VM** e fica alocada como verificação obrigatória no primeiro run de `etl-aneel-biweekly.yml` / GitHub Actions (**#86**).
- A conferência literal do PDF oficial **PRODIST Módulo 8 Versão 14** (Seção 8.2, itens 214–227, Equações 44–52) fica pendente de acesso externo/humano sancionado; o que já foi confirmado via fontes técnicas e oficiais alternativas está registrado na Seção 3.

---

## 2. Estado Exato Pré-WBS 22 no Repositório

Base inspecionada: `main` em `89e27ad717908a2fe0298a08dc0e165f0963746d`.

### 2.1 `src/direitos_br/domains/consumidor/rules/aneel.py` (330 linhas)
- Única função exportada: `evaluate_aneel_energia(inp, params, *, salario_minimo) -> AneelEnergiaResult`.
- URLs oficiais hardcoded: `https://www2.aneel.gov.br/cedoc/ren20211000.html`, `https://www.gov.br/aneel/pt-br/canais_atendimento/ouvidoria` e `https://www.consumidor.gov.br/`.
- Citação legal única em `citacoes`: `Resolução Normativa ANEEL nº 1.000/2021` (`Arts. 362 e 599 a 622 (esp. art. 620)`).
- Comportamento por `tipo_ocorrencia`:
  - `dano_eletrico_pid`: vistoria (`1 dia útil` refrigeração/medicamento; `10 dias corridos` geral), resposta (`15d` até `90d`; `30d` após `90d` até `5 anos / 1.825d`), pagamento (`20d`), máximo de `2` orçamentos não credenciada. **Divergência localizada na linha 119:** cita `REN ANEEL nº 1.000/2021, art. 600` (ver correção para `art. 602` na Seção 4). Na **linha 137**, já cita `REN ANEEL nº 1.000/2021, art. 618` para prazo de pagamento — falta apenas explicitar vedação à depreciação por idade e atualização pelo IPCA em atraso.
  - `interrupcao_continuidade`: realiza apenas checagem booleana/gatilho (`horas_sem_energia > Decimal(gatilho_emerg)` com `24h` urbana / `48h` rural ou `violou_limite_dic_fic_dmic`, expurgando se `origem_externa_distribuicao`). **Não calcula valor monetário** de compensação (`DIC`/`FIC`/`DMIC`/`DICRI`/`DISE`), não possui `Kei`, `EUSDBmédio`, piso nem teto de `18×`. Nas **linhas 218–219**, a ressalva refere-se genericamente a `EUSD` (sem especificar `EUSDB`/`TUSD Fio B`) e omite `DISE`.
  - `corte_indevido`: religação gratuita em `4h` e `compensacao_fatura_cabivel = True` (sem valor em R$).
  - `religacao_atrasada`: prazo `24h` urbana / `48h` rural; ultrapassado o prazo, marca `compensacao_fatura_cabivel = True` (sem valor em R$).
- Roteia `valor_estimado_dano > 0` para `evaluate_jec_routing`. Implementação pura, `Decimal` (`quantize_brl`), Zero-PII, sem I/O de rede.

### 2.2 `src/direitos_br/domains/consumidor/data/{2026-01,2026-10,2027-01}.toml` (107 linhas cada)
- Metadados de vigência: `2026-01.toml` (`effective_from = 2026-01-01`, `provisional = false`), `2026-10.toml` (`effective_from = 2026-10-26`, `provisional = false`), `2027-01.toml` (`effective_from = 2027-01-01`, `provisional = true`, SM 2027 R$ 1.743,00 — Decreto nº 13.219/2026).
- Bloco `[aneel]` (linhas 56–72) é **idêntico nas 3 versões**:
  - `pid_prazo_solicitacao_anos = 5`, `pid_prazo_solicitacao_dias = 1825`, `pid_trilha_rapida_dias = 90`
  - `pid_vistoria_refrigeracao_dias_uteis = 1`, `pid_vistoria_geral_dias_corridos = 10`
  - `pid_resposta_ate_90d_dias_corridos = 15`, `pid_resposta_apos_90d_dias_corridos = 30`
  - `pid_pagamento_apos_deferimento_dias_corridos = 20`, `pid_max_orcamentos_nao_credenciada = 2`
  - `emergencia_compensacao_urbana_horas = 24`, `emergencia_compensacao_rural_horas = 48`
  - `compensacao_fatura_meses = 2`, `religacao_corte_indevido_horas = 4`
  - `religacao_normal_urbana_horas = 24`, `religacao_normal_rural_horas = 48`
  - `legal_basis`: `"Resolução Normativa ANEEL nº 1.000/2021 (arts. 362, 599-622, esp. art. 620) e PRODIST Módulo 8 (gatilho de emergência 24h/48h vigente desde 01/01/2026)"`
- **Ausente:** seção `[aneel.prodist]` em todas as versões.

### 2.3 `src/direitos_br/domains/consumidor/params.py` (189 linhas)
- `AneelParams` (linhas 73–94) usa `ConfigDict(frozen=True, extra="forbid")` com os 15 campos acima + `legal_basis`. Não possui submodelo `prodist`.

### 2.4 `src/direitos_br/domains/consumidor/models.py` (603 linhas, bloco `Aneel*` nas linhas 278–357)
- `AneelEnergiaInput(StrictZeroPIIModel)` (linhas 278–327): `tipo_ocorrencia`, `zona`, `dias_desde_dano`, `equipamento_refrigeracao_ou_medicamento`, `valor_estimado_dano`, `horas_sem_energia`, `origem_externa_distribuicao`, `violou_limite_dic_fic_dmic`, `horas_desde_pedido_religacao`. Sem campos para `EUSDB`, subgrupo (`B1`/`B2`/`A4`), `DIC`/`FIC`/`DMIC`/`DICRI`/`DISE` ou tarifa.
- `AneelEnergiaResult(BaseModel, extra="forbid")` (linhas 330–357): prazos, flags booleanas (`compensacao_fatura_cabivel`, `religacao_gratuita`), listas de orientação e roteamento JEC. Sem campo de memória/valor monetário de compensação.

### 2.5 `src/direitos_br/rules/tarifas_sociais.py` (205 linhas) e `src/direitos_br/data/*.toml`
- `evaluate_tarifa_social_energia(profile, params)` (linhas 16–130) avalia elegibilidade qualitativa com `valor_mensal_estimado = None` e `valor_anual_estimado = None`:
  - `faixa_1_tsee_80kwh`: 100% gratuita até `80 kWh/mês` (renda pc `<= 1/2 SM`, BPC/LOAS, **indígena ou quilombola no CadÚnico**, ou aparelho médico elétrico com renda familiar `<= 3 SM`).
  - `faixa_2_desconto_social_120kwh`: isenção de CDE até `120 kWh/mês` (`1/2 SM < renda pc <= 1 SM`, CadÚnico atualizado).
- Parâmetros `[tarifa_social_energia]` em `src/direitos_br/data/`:
  - `2026-01.toml` e `2026-10.toml` (linhas 73–81): limites `"810.50"` / `"4863.00"` / `"1621.00"`, `80` / `120` kWh, `24` meses, base `Lei nº 15.235/2025 (Programa Luz do Povo)`.
  - `2027-01.toml` (linhas 70–78): limites `"871.50"` / `"5229.00"` / `"1743.00"` (SM 2027 — Decreto nº 13.219/2026).

---

## 3. PRODIST Módulo 8 Versão 14 (REN nº 956/2021 + REN nº 1.137/2025)

### 3.1 Base monetária, fórmulas dimensionais e coeficientes (oficial/acadêmico + secundários a confirmar no PDF v14)

A tabela abaixo combina parâmetros **confirmados** em fonte oficial ANEEL ou artigo acadêmico revisado por pares com **referências secundárias** que permanecem sujeitas à conferência literal no PDF oficial do PRODIST Módulo 8 v14 / CEDOC (Seção 3.4).

| Item | Valor / Estrutura | Escopo / Observação | Fonte e status epistêmico |
| --- | --- | --- | --- |
| Base monetária | `EUSDBmédio` (parcela **`TUSD Fio B`**, não TUSD cheia) | Encargo de uso médio referente ao Fio B (distinto do `EUSDB` mensal de entrada) | *Confirmado:* *Energies* 2023, 16(15), 5588 (UFSM/CPFL, `https://doi.org/10.3390/en16155588`); `https://www.sijur.com.br/ferramentas/modelo-de-acao-por-falta-de-energia-prolongada/` (29/10/2026) |
| `Kei` (`DIC`/`FIC`/`DMIC`) | **`34`** (BT), **`40`** (MT), **`108`** (AT) | Pós-REN ANEEL nº 956/2021 (`kei_dicri`: pendente na Seção 3.4) | *Confirmado:* *Energies* 2023, 16(15), 5588; `sijur.com.br` (29/10/2026) |
| Divisores `T` de janela | mensal **`730` h**, trimestral **`2190` h**, anual **`8760` h** | Denominador `T` em `DIC`/`DMIC` e na razão `(DICp / T)` de `FIC` | *Confirmado (estrutura dimensional):* *Energies* 2023, 16(15), 5588; CIRED 2017 (`https://doi.org/10.1049/oap-cired.2017.0676`) |
| Fórmulas e numerador vigente (`DIC`/`FIC`/`DMIC`) | **`DIC` e `DMIC`:** `(Iv / T) × EUSDBmédio × kei` (`Iv ∈ {DICv, DMICv}`); **`FIC`:** `(FICv / FICp) × (DICp / T) × EUSDBmédio × kei` | `FIC` é **contagem adimensional de interrupções**, não horas. UFSM/CPFL compara Eqs. 6–8 (regra vigente ANEEL, **valor cheio**) vs. alternativa proposta Eqs. 10–12 (excedente `Iv - Ip`) | *Confirmado:* estrutura dimensional em CIRED 2017 (`https://doi.org/10.1049/oap-cired.2017.0676`); uso de valor cheio e `kei = 34/40/108` pós-REN 956/2021 em *Energies* 2023 (`https://doi.org/10.3390/en16155588`) |
| `Kei2` (`DISE`, Eq. 52) | **`14`** (BT), **`20`** (MT), **AT pendente** | Mód. 8 v14, item 225 (denominador `T` da Eq. 52 pendente no PDF) | *Secundário (validar no PDF v14):* `sijur.com.br` (29/10/2026) |
| Limites `DISE` por evento | **`24h`** (urbana) / **`48h`** (rural) | Situação de emergência (REN nº 1.137/2025) | *Confirmado (oficial):* FAQ REN 1.137/2025 (`gov.br/aneel`) |
| Limites `DICRI` / `DMIC` (BT) | `DICRI`: **`13h`** (urbana) / **`26h`** (rural) em BT; `DMIC`: **`3–12h`** (urbana BT) / **`8–24h`** (rural BT) | Variam por conjunto/faixa/tensão; `DICRI` é apurado por evento, independentemente de `max(DIC, FIC, DMIC)` | *Secundário (pendente PDF v14 Anexo 8.B):* `https://www.sijur.com.br/ferramentas/modelo-de-acao-por-falta-de-energia-prolongada/` (29/10/2026) |
| Precedência `DIC`/`FIC`/`DMIC` | Prevalece **apenas a maior compensação** na janela | `DISE` e `DICRI` têm apuração independente (FAQ item 3.5) | *Confirmado (oficial):* FAQ REN 1.137/2025, item 3.5 |
| Teto multiplicador | **`18×`** `EUSDBmédio` | Item 227 (escopo exato pendente na Seção 3.4) | *Secundário (validar no PDF v14):* `sijur.com.br` (29/10/2026) |
| Prazo de crédito automático | Até **`2` meses** | Item 219 | *Secundário (validar no PDF v14):* `sijur.com.br` (29/10/2026) |
| Memória de cálculo / histórico | Até **`30` dias** (histórico de 10 anos, indicadores e compensações) | `art. 433, § 1º` (direito à compensação na fatura) e `art. 435` (resposta em até 30d) da REN 1.000/2021 | *Secundário (pendente conferência literal no CEDOC):* `https://www.sijur.com.br/ferramentas/modelo-de-acao-por-falta-de-energia-prolongada/` (29/10/2026); `https://fabianasantos.adv.br/direito-do-consumidor/light` (22/12/2026) |
| Expurgos | Itens **`178`** e **`180-A`** (no bloco `172`, `177 a 181`, `214 a 227`) | Falha interna, corte por inadimplência/defeito técnico, racionamento, alívio de carga ONS, origem externa à distribuição; **exceção:** situação de emergência acima de `24h`/`48h` **não é expurgável no `DISE`** | *Secundário (pendente conferência literal no PDF v14):* `https://www.sijur.com.br/ferramentas/modelo-de-acao-por-falta-de-energia-prolongada/` (29/10/2026) |

### 3.2 Marcos temporais da REN ANEEL nº 1.137/2025 (`DISE` e `PID`)
Fonte oficial: FAQ ANEEL — `https://www.gov.br/aneel/pt-br/acesso-a-informacao/perguntas-frequentes/faq-resolucao-normativa-no-1-137-2025`

- **30/10/2025:** publicação da REN nº 1.137/2025 no DOU (revoga imediatamente o `art. 621, VIII` da REN nº 1.000/2021 — emergência/calamidade deixa de isentar PID).
- **30/12/2025:** marco de 2 meses da publicação — FAQ item 3.1 registra **efeitos retroativos a partir de 31/12/2025**.
- **01/01/2026:** eventos de interrupção em situação de emergência considerados a partir desta data (FAQ item 3.3).
- **28/04/2026:** prazo de até 180 dias para início das apurações pelas distribuidoras (FAQ item 3.2).
- **Nuance documental obrigatória:** manter registrada literalmente a distinção `30/12/2025` (marco de 2 meses) vs. `31/12/2025` (início de efeitos retroativos no item 3.1) vs. `01/01/2026` (eventos abrangidos no item 3.3) ao parametrizar `vigencia` e mensagens explicativas na WBS 22.3.

### 3.3 Nota sobre o `DISE` e independência
Conforme FAQ item 3.5 da REN nº 1.137/2025, a compensação **`DISE`** é apurada por evento e de forma **independente** das compensações normais (`DIC`, `FIC`, `DMIC`), à semelhança do `DICRI`.

### 3.4 Pendências explícitas para conferência literal no PDF oficial PRODIST Módulo 8 v14 e CEDOC
Bloqueadas nesta auditoria devido ao `HTTP 403` (Cloudflare) em `www2.aneel.gov.br`:
1. **`kei_dise_at` (Equação 52 — Alta Tensão):** `BT = 14` e `MT = 20` listados em fonte secundária (`sijur.com.br`); valor para **AT não verificado**. Não assumir nem fabricar constante na WBS 22.3 antes da conferência no PDF.
2. **`kei_dicri` (item 22.0.1 da #85):** omitido nas fontes secundárias acima — **valor literal pendente no PDF v14** antes de congelar em `#88`.
3. **Redação literal das Equações 44–52:** confirmar literalmente a presença de `DICp` na equação de **`FIC`**, o denominador **`T`** da **Eq. 52 (`DISE`)**, e se o numerador é `Iv` cheio ou excedente `Iv - Ip` especificamente em **`DICRI`** e **`DISE`** (o valor cheio foi confirmado para `DIC`/`FIC`/`DMIC` via *Energies* 2023).
4. **Tabela completa de limites `DICRI` por tensão/conjunto (Anexo 8.B):** além da referência BT `13h`/`26h` (`sijur.com.br`), confirmar faixas de MT/AT e variação por conjunto.
5. **Redação literal dos itens `178` e `180-A` (expurgos):** confirmar texto exato e a exceção não expurgável do `DISE` para interrupções acima de `24h` (urbana) / `48h` (rural).
6. **Piso mínimo creditável em R$:** referência histórica é `R$ 0,01`; não foi lido literalmente no PDF v14.
7. **Regra literal de `EUSDBmédio` em unidades TSEE isentas `<= 80 kWh`:** confirmar se a base utiliza valor pré-subsídio CDE ou valor faturado.
8. **Escopo exato do teto `18× EUSDBmédio` (item 227):** confirmar se aplica individualmente por indicador/janela ou se abrange a soma com `DICRI` e `DISE`.
9. **Conferência literal de `art. 435` vs. `art. 433, § 1º` (e demais artigos `602, 618, 186, 291`) da REN nº 1.000/2021 no CEDOC.**

---

## 4. Correções Regulatórias Colaterais e Tarifa Hora Certa

### 4.1 Correções mapeadas para `aneel.py` e `tarifas_sociais.py` (WBS 22.3 / #88)
*Nota: artigos `602`, `618`, `435`, `186` e `291` da REN ANEEL nº 1.000/2021 sem citação primária direta seguem pendentes de conferência literal no CEDOC (`HTTP 403` na VM).*

- **REN ANEEL nº 1.000/2021, `art. 602`:** corrigir citação atual `art. 600` em `src/direitos_br/domains/consumidor/rules/aneel.py` (linha 119) — prazo de `5 anos` e dispensa documental para pedidos `<= 90 dias`.
- **REN ANEEL nº 1.000/2021, `art. 618`:** já citado em `aneel.py:137` apenas para prazo; explicitar ressarcimento sem depreciação por idade do equipamento e atualização pelo IPCA em caso de atraso.
- **REN ANEEL nº 1.000/2021, `art. 435` (vs. `art. 433, § 1º`):** citar prazo de `30 dias` para entrega de memória de cálculo/histórico de 10 anos, indicadores e compensações (fontes secundárias na Seção 3.1).
- **REN ANEEL nº 1.137/2025 (revogação do `art. 621, VIII` da REN 1.000/2021):** emergência ou calamidade pública não isenta a distribuidora do PID desde `30/10/2025`.
- **TSEE / Desconto Social (`src/direitos_br/rules/tarifas_sociais.py`):**
  - **Lei nº 15.235/2025 e REN ANEEL nº 1.147/2025 (`art. 177, §§ 1º e 5º`):** o `§ 1º` exige que famílias `indigena_ou_quilombola` cumpram renda per capita `<= 1/2 SM` (ou BPC) + inscrição no CadÚnico/BPC (atualmente o código concede Faixa 1 independentemente da renda quando `profile.indigena_ou_quilombola` é `True`); o `§ 5º` exige que o endereço do CadÚnico/BPC coincida com o da unidade consumidora ou, havendo divergência, tenha no mínimo o mesmo código IBGE do município. Fonte secundária: `https://www.coopera.com.br/tarifa-social` (conferência literal DOU/CEDOC pendente).
  - **ICMS / COSIP:** adicionar alerta explícito de que tributos/contribuições municipais e estaduais podem incidir mesmo na faixa `<= 80 kWh`.
- **Irrigação (`REN 1.000/2021, art. 186` + `Portaria Normativa MME nº 137/2026`):** `8h30/dia` em até `3` intervalos (múltiplos de `30 min`) fora de `17h–21h30` local; descontos regionais separados por grupo: **Grupo A (`90%` / `80%` / `70%`)** e **Grupo B (`73%` / `67%` / `60%`)** respectivamente para NE + MG Polígono da Seca/Jequitinhonha, N/CO/demais MG e demais regiões. Fontes secundárias: `https://solarprime.com.br/tarifa-irrigante-noturno/` (24/09/2026), `https://pi.equatorialenergia.com.br/portaria-normativa-mme-no-137-2026-irrigacao-e-aquicultura/`, `https://www.neoenergia.com/web/brasilia/seu-negocio/rural-irrigantes-e-aquicultores` (pendente texto literal DOU/CEDOC).
- **Custo de disponibilidade (`REN 1.000/2021, art. 291`):** `30 kWh` (monofásico ou bifásico 2 condutores), `50 kWh` (bifásico 3 condutores) e `100 kWh` (trifásico).

### 4.2 Tarifa Hora Certa (CP nº 46/2025 — aprovada pela Diretoria ANEEL em 11/12/2026)
- **Transição automática para Baixa Tensão (BT):**
  - `>= 1.800 kWh/mês`: **abril/2028**
  - `>= 1.000 kWh/mês`: **abril/2029**
  - `>= 500 kWh/mês`: **abril/2031**
- **Salvaguardas:** notificação prévia com **3 ciclos** de faturas informativas; excluídos **TSEE**, **Desconto Social**, **pré-pago** e **iluminação pública (IP)**; descontos rurais preservados.
- **Geração Distribuída (GD):** unidades **GD I** podem permanecer na tarifa plana temporária até **`31/12/2045`**; demais por `3 anos` por etapa (fontes secundárias: `saewelenergiasolar.com.br` / `solartask.com.br`).
- **Pendências oficiais (DOU):**
  - Número final da Resolução Normativa ainda **não confirmado no DOU**.
  - Divergência secundária sobre marco para novos sistemas GD: **`05/04/2027`** vs. **`90 dias`** após publicação no DOU (ref.: `a3aengenharia.com.br`, 24/12/2026).

---

## 5. Auditoria dos Datasets CKAN da ANEEL

Metadados coletados via portal web pelo coordenador (acesso direto CKAN API da VM deu `TimeoutError` de 30s — ver Seção 1).

### 5.1 Resumo dos conjuntos

| Dataset | Package ID | Autor / Licença | Periodicidade | Recursos principais | Tamanho / Atualização |
| --- | --- | --- | --- | --- | --- |
| `tarifas-distribuidoras-energia-eletrica` | `5a583f3e-1646-4f67-bf0f-69db4203e89e` | ANEEL / ODbL | Semanal | CSV `fcf2906c-7c32-4b9b-a637-054e7a5234f4`; Parquet `9af99ef4-376a-4493-a075-5e48ab4da51b` | CSV **`87.1 MiB`** (28/12/2026); Parquet **`2.4 MiB`** (**defasado: 08/11/2026**) |
| `componentes-tarifarias` | `613e6b74-1a4b-4c48-a231-096815e96bd5` | `STR/ANEEL` / ODbL | Semanal | `componentes-tarifarias-2026.csv` (`e8717aa8-2521-453f-bf16-fbb9a16eea39`); Parquets anuais (`2025.parquet`, `2026.parquet`); Dicionário PDF `cb1d06a8-5b4c-45a0-bb41-9e9546cc578b` | CSV 2026 **`811.2 MiB`** (atualizado 27/12/2026) |
| `indqual-municipio` | `indqual-municipio` | ANEEL / ODbL | Mensal | Conjunto por município | Atualizado 04/12/2026 (extrair apenas array enxuto `ufs` por distribuidora) |

**Implicação arquitetural para `etl/aneel/build.py` (#86):**
- Em `tarifas-distribuidoras-energia-eletrica`, preferir **CSV em streaming** (pois o Parquet de `2.4 MiB` estava defasado em ~50 dias em relação ao CSV de 28/12/2026).
- Em `componentes-tarifarias`, adotar leitura híbrida: Parquet quando congelado (`YYYY-1`) ou com defasagem `<= 7 dias` frente ao CSV; fallback obrigatório para CSV em streaming ao lidar com o arquivo de `811.2 MiB`.

### 5.2 Tabela de-para de colunas (`tarifas-distribuidoras` ↔ `componentes-tarifarias`)

As **17 colunas** de `tarifas-distribuidoras-energia-eletrica` foram confirmadas no portal web. Para `componentes-tarifarias`, os nomes divergentes mapeados no escopo técnico da #86 estão sinalizados abaixo; **a confirmação do cabeçalho literal completo de `componentes-tarifarias` permanece pendente** do primeiro run no GitHub Actions (#86) e da leitura do Dicionário PDF `cb1d06a8-5b4c-45a0-bb41-9e9546cc578b`.

| # | `tarifas-distribuidoras-energia-eletrica` (17 colunas confirmadas) | `componentes-tarifarias` (mapeamento previsto / a validar) | Status de verificação |
| --- | --- | --- | --- |
| 1 | `DatGeracaoConjuntoDados` | *A validar nome literal no header live / PDF* | Pendente (#86) |
| 2 | `DscREH` | *A validar nome literal no header live / PDF* | Pendente (#86) |
| 3 | `SigAgente` | `SigNomeAgente` | Divergência registrada em #86; validar header live |
| 4 | `NumCNPJDistribuidora` | `NumCPFCNPJ` | Divergência registrada em #86; validar header live |
| 5 | `DatInicioVigencia` | *A validar nome literal no header live / PDF* | Pendente (#86) |
| 6 | `DatFimVigencia` | *A validar nome literal no header live / PDF* | Pendente (#86) |
| 7 | `DscBaseTarifaria` | *A validar nome literal no header live / PDF* | Pendente (#86) |
| 8 | `DscSubGrupo` | `DscSubGrupoTarifario` | Divergência registrada em #86; validar header live |
| 9 | `DscModalidadeTarifaria` | *A validar nome literal no header live / PDF* | Pendente (#86) |
| 10 | `DscClasse` | *A validar nome literal no header live / PDF* | Pendente (#86) |
| 11 | `DscSubClasse` | *A validar nome literal no header live / PDF* | Pendente (#86) |
| 12 | `DscDetalhe` | *A validar nome literal no header live / PDF* | Pendente (#86) |
| 13 | `NomPostoTarifario` | `DscPostoTarifario` | Divergência registrada em #86; validar header live |
| 14 | `DscUnidadeTerciaria` | `DscUnidade` (*confirmar se é o nome exato*) | Pendente (#86) |
| 15 | `SigAgenteAcessante` | *A validar se existe/equivalente em componentes* | Pendente (#86) |
| 16 | `VlrTUSD` | `DscComponenteTarifario` + `VlrComponenteTarifario` | Divergência registrada em #86; validar header live |
| 17 | `VlrTE` | *(mesma estrutura longa `DscComponenteTarifario` + `VlrComponenteTarifario`)* | Pendente (#86) |

- **Rótulo literal confirmado em `DscComponenteTarifario`:** **`TUSD_FioB`** (via `gera-sol.com` sobre base `2025`).

### 5.3 Pendências live para o GitHub Actions (`#86`)
1. Lista exata de rótulos `DscComponenteTarifario` para **CDE** (ex.: confirmar se os nomes literais são `TUSD_CDE`, `TE_CDE`, `TUSD_CDE_GD` ou variantes).
2. Valores literais de `DscUnidade` (`R$/MWh` vs. `R$/kW` no subgrupo `A4`).
3. Valores exatos de `DscBaseTarifaria`, `DscSubGrupo` (`B1`, `B2`, `A4`), `DscModalidadeTarifaria` (`Convencional`, `Branca`, `Verde`, `Azul`), `DscClasse`/`DscSubClasse`/`DscDetalhe` e tratamento de REH prorrogada.
4. Defasagem real de `last_modified` entre `2026.parquet` e `componentes-tarifarias-2026.csv`.
5. Chave de vínculo literal (CNPJ/sigla) em `indqual-municipio` e confirmação integral do cabeçalho literal completo (nomes de coluna) de `componentes-tarifarias` via PDF `cb1d06a8-5b4c-45a0-bb41-9e9546cc578b` e header live.

---

## 6. Levantamento Curado de Horários de Ponta

Total mapeado nesta etapa: **35 distribuidoras** (`21` `verificado_oficial`, `9` `verificado_secundario`, `5` `divergencia_a_confirmar`). As demais concessionárias e permissionárias ficam explicitamente como `pendente_reh` (`null` em `etl/aneel/postos_ponta.json` até confirmação da REH — **nunca fabricar horários**).

### 6.1 Achado crítico de schema: horário intermediário assimétrico
Várias distribuidoras adotam posto intermediário **assimétrico** antes e depois da ponta — por exemplo:
- **CPFL Paulista:** ponta `18:00–20:59`, intermediário `16:00–17:59` (**120 min antes**) / `21:00–21:59` (**60 min depois**);
- **RGE:** ponta `18:00–20:59`, intermediário `16:00–17:59` (**120 min antes**) / `21:00–21:59` (**60 min depois**);
- **Energisa MT:** ponta `17:30–20:30`, intermediário `15:30–17:30` (**120 min antes**) / `20:30–21:30` (**60 min depois**).

Portanto, **`etl/aneel/postos_ponta.json` deve usar `inter_antes_min` e `inter_depois_min`** (em vez de um único `inter_min`), preservando também a convenção de intervalo (`20:59` inclusivo vs. `21:00` exclusivo para duração exata de `180 min` de ponta).

### 6.2 Tabela consolidada de postos horários

| Distribuidora | Ponta | Intermediário (antes / depois) | `inter_antes_min` / `inter_depois_min` | Fonte / Ato de referência | Status | Observação / Divergência |
| --- | --- | --- | --- | --- | --- | --- |
| Energisa TO | `18:00–21:00` | `17:00–18:00` / `21:00–22:00` | `60` / `60` | Portal oficial Energisa | `verificado_oficial` | Confirmar nº da REH vigente no ETL |
| Energisa MS | `18:00–21:00` | `17:00–18:00` / `21:00–22:00` | `60` / `60` | Portal oficial Energisa | `verificado_oficial` | Confirmar nº da REH vigente no ETL |
| Energisa Sul-Sudeste | `18:00–21:00` | `17:00–18:00` / `21:00–22:00` | `60` / `60` | Portal oficial Energisa | `verificado_oficial` | Confirmar nº da REH vigente no ETL |
| Energisa AC | `18:30–21:30` | `17:30–18:30` / `21:30–22:30` | `60` / `60` | Portal oficial Energisa | `verificado_oficial` | Confirmar nº da REH vigente no ETL |
| Energisa RO | `18:30–21:30` | `17:30–18:30` / `21:30–22:30` | `60` / `60` | Portal oficial Energisa | `verificado_oficial` | Confirmar nº da REH vigente no ETL |
| Energisa MT | `17:30–20:30` | `15:30–17:30` / `20:30–21:30` | **`120`** / `60` | Portal oficial Energisa | `verificado_oficial` | Intermediário **assimétrico** |
| CPFL Paulista | `18:00–20:59` | `16:00–17:59` / `21:00–21:59` | **`120`** / `60` | Portal oficial CPFL | `verificado_oficial` | Intermediário **assimétrico** |
| RGE | `18:00–20:59` | `16:00–17:59` / `21:00–21:59` | **`120`** / `60` | Portal oficial CPFL/RGE | `verificado_oficial` | Intermediário **assimétrico** |
| CPFL Piratininga | `18:00–20:59` | `17:00–17:59` / `21:00–21:59` | `60` / `60` | Portal oficial CPFL | `verificado_oficial` | — |
| CPFL Santa Cruz | `18:00–20:59` | `17:00–17:59` / `21:00–21:59` | `60` / `60` | Portal oficial CPFL | `verificado_oficial` | — |
| Enel SP | `17:30–20:29` | *Validar na REH* | `null` / `null` | `enel.com.br/pt-saopaulo` + Agência Brasil + Bulbe + EnergySeg | `verificado_oficial` | Ponta confirmada; confirmar inter |
| Enel CE | `17:30–20:29` | *Validar na REH* | `null` / `null` | `enel.com.br/pt-ceara` + Bulbe | `verificado_oficial` | Ponta confirmada; confirmar inter |
| Equatorial AL | `17:30–20:29` | `16:30–17:29` / `20:30–21:29` | `60` / `60` | Portal oficial Equatorial | `verificado_oficial` | — |
| Equatorial PI | `17:30–20:29` | *Validar na REH* | `null` / `null` | REH 3292/2023 | `verificado_oficial` | Ponta via REH; confirmar inter |
| Equatorial PA | `18:30–21:29` | *Validar na REH* | `null` / `null` | REH 3243/2023 | `verificado_oficial` | Ponta via REH; confirmar inter |
| Equatorial MA | `18:00–20:59` | *Validar na REH* | `null` / `null` | Cartilha Equatorial (10/2025) | `verificado_oficial` | Confirmar nº da REH e inter |
| Equatorial GO | `17:30–20:29` | *Validar na REH* | `null` / `null` | `go.equatorialenergia.com.br` | `verificado_oficial` | Confirmar nº da REH e inter |
| Neoenergia Brasília/CEB | `18:00–20:59` | *Validar (fora ponta `22:00–16:59`; inferência matemática: `17:00–17:59` / `21:00–21:59`, `60`/`60`)* | `null` / `null` | Agência Brasil + `neoenergia.com/web/brasilia` | `verificado_oficial` | Manter `null`/`null` até confirmar janelas intermediárias na REH |
| DME Poços de Caldas | `18:00–20:59` | *Validar na REH* | `null` / `null` | `dme-pc.com.br` | `verificado_oficial` | Confirmar inter e nº da REH |
| Ceprag | `18:30–21:29` | *Validar na REH* | `null` / `null` | REH 3.563/2025 | `verificado_oficial` | Permissionária com REH confirmada |
| Cegero | `18:30–21:29` | *Validar na REH* | `null` / `null` | `cegero.coop.br` | `verificado_oficial` | Confirmar nº da REH e inter |
| Energisa SE | `17:30–20:30` (site) vs. `18:00–21:00` (Bulbe) | `17:00–18:00` / `21:00–22:00` (site) | `null` / `null` | Site Energisa vs. Bulbe | `divergencia_a_confirmar` | Site lista inter inconsistente com ponta `17:30–20:30` e Bulbe lista ponta `18:00–21:00` |
| Energisa Minas Rio | `17:30–20:29` | `16:00–18:00` / `21:00–22:00` (site) | `null` / `null` | Site Energisa | `divergencia_a_confirmar` | Sobrepõe `17:30–18:00`, deixa hiato de `30 min` (`20:30–20:59`) antes de `21:00–22:00` e mistura notação inclusiva/exclusiva; confirmar REH |
| Energisa PB | `17:30–20:30` (Bulbe) | `16:30–17:30` / `20:30–21:30` (site) | `null` / `null` | Site Energisa vs. Bulbe | `divergencia_a_confirmar` | Erro de digitação no site Energisa repetindo inter na linha de Ponta |
| CEEE Equatorial | `18:00–20:59` vs. `17:30–20:30` | *Validar na REH* | `null` / `null` | `consumo-na-tarifa-branca` vs. `solicitar-informacoes` | `divergencia_a_confirmar` | Duas páginas oficiais da própria distribuidora divergem |
| Enel RJ | `18:00–20:59` (Bulbe) / `18:00–21:00` (Enel genérica) | `16:00–18:00` / `21:00–22:00` (Enel genérica) | `null` / `null` | Bulbe vs. página genérica Enel Brasil | `divergencia_a_confirmar` | `18:00–20:59` e `18:00–21:00` são equivalentes (`180 min`); divergência real é confirmar em REH específica da Enel RJ a ponta e o intermediário assimétrico `120`/`60` |
| Cemig | `17:00–19:59` | *Validar na REH* | `null` / `null` | Agência Brasil + Bulbe | `verificado_secundario` | Confirmar REH oficial |
| Light | `17:30–20:29` | *Validar na REH* | `null` / `null` | Agência Brasil + Bulbe | `verificado_secundario` | Confirmar REH oficial |
| Copel | `18:00–20:59` | *Validar na REH* | `null` / `null` | Agência Brasil | `verificado_secundario` | Confirmar REH oficial |
| Celesc | `18:00–20:59` | *Validar na REH* | `null` / `null` | Agência Brasil | `verificado_secundario` | Confirmar REH oficial |
| Neoenergia Coelba | `18:00–20:59` | *Validar na REH* | `null` / `null` | Agência Brasil + `neoenergia.com/w/composicao-tarifaria` | `verificado_secundario` | Confirmar REH oficial |
| Neoenergia Elektro | `17:30–20:29` | *Validar na REH* | `null` / `null` | EnergySeg / Canal Solar | `verificado_secundario` | Confirmar REH oficial |
| EDP SP | `17:30–20:29` | *Validar na REH* | `null` / `null` | Bulbe + EnergySeg | `verificado_secundario` | Confirmar REH oficial |
| EDP ES | `18:00–20:59` | *Validar na REH* | `null` / `null` | Bulbe + A Gazeta | `verificado_secundario` | Confirmar REH oficial |
| Amazonas Energia | `20:00–22:59` | *Validar na REH* | `null` / `null` | Bulbe + Mobills | `verificado_secundario` | Confirmar REH oficial e fuso local (`AMT`, UTC-4) |

### 6.3 Distribuidoras pendentes (`pendente_reh` — `null` até conferência da REH)
- **Concessionárias e permissionárias ainda não verificadas:** Energisa Borborema, Equatorial AP/CEA, Roraima Energia, Neoenergia Pernambuco (Celpe), Neoenergia Cosern, Sulgipe, CHESP, Santa Maria, Hidropan, Cocel, CFLO, Pacto Energia PR (Forcel) e demais cooperativas/permissionárias listadas no CKAN.

---

## 7. Recomendações de Schema e Contrato para `#86` e `#88`

### 7.1 Ajustes recomendados para `WBS 22.1` (`#86` — `etl/aneel/`)
1. **Schema de `etl/aneel/postos_ponta.json`:**
   - Substituir o campo único `inter_min in {60, 90}` por **`inter_antes_min: int | null`** e **`inter_depois_min: int | null`** (permitindo `0`, `30`, `60`, `90`, `120` — `0` para inexistência de posto intermediário e `null` para não mapeado/pendente — suportando casos assimétricos como CPFL Paulista, RGE e Energisa MT e eventuais permissionárias).
   - Incluir **`status`** (`"verificado_oficial"`, `"verificado_secundario"`, `"divergencia_a_confirmar"`, `"pendente_reh"`), **`reh_ref: str | null`**, **`fonte_url: str | null`** e manter `ponta_ini`/`ponta_fim` como `null` para registros `pendente_reh` ou não resolvidos.
   - Padronizar duração de ponta como **exatamente 180 minutos** nos testes de integridade (preferencialmente intervalo semiaberto canônico `[ponta_ini, ponta_fim)`, ex.: `"18:00"` e `"21:00"`).
2. **Estratégia de leitura CKAN em `etl/aneel/build.py`:**
   - `tarifas-distribuidoras`: usar CSV em streaming (`fcf2906c-...`, `87.1 MiB`), pois o Parquet estava defasado desde `08/11/2026`.
   - `componentes-tarifarias`: leitura híbrida Parquet (se congelado ou defasagem `<= 7 dias`) com fallback obrigatório para CSV em streaming (`811.2 MiB`).
   - Registrar no log do primeiro run no GitHub Actions o **cabeçalho literal completo** (nomes de coluna) de `componentes-tarifarias`, as variantes encontradas de `DscComponenteTarifario` (CDE e Fio B) e `DscUnidade` (`R$/MWh` vs. `R$/kW`), além da chave de vínculo de `indqual-municipio`, anexando o resultado de volta na `#85` ou em `etl/aneel/README.md`.

### 7.2 Ajustes recomendados para `WBS 22.3` (`#88` — `[aneel.prodist]` e regras)
1. **Gate antes de congelar constantes pendentes:** não fabricar `kei_dise_at`, `kei_dicri`, piso mínimo `R$ 0,01` ou tratamento de `EUSDBmédio` em TSEE `<= 80 kWh` como definitivos sem conferir o PDF oficial do PRODIST Módulo 8 v14 (ou marcar explicitamente o campo com `ressalva`/origem documentada até validação).
2. **Valores já prontos para `[aneel.prodist]`:**
   - `horas_mes_referencia = 730`, `horas_trimestre = 2190`, `horas_ano = 8760`
   - `kei_normal_bt = 34`, `kei_normal_mt = 40`, `kei_normal_at = 108`
   - `kei_dise_bt = 14`, `kei_dise_mt = 20` (`kei_dise_at` e `kei_dicri`: pendentes PDF v14)
   - `teto_multiplicador_eusdb = 18` (escopo exato pendente PDF v14)
   - `pid_revogacao_emergencia_vigencia = "2025-10-30"`
   - `dise_efeitos_retroativos_inicio = "2025-12-31"` e `dise_eventos_inicio = "2026-01-01"` (preservando a nuance do marco `2025-12-30` do FAQ oficial REN 1.137/2025).
3. **Correções regulatórias e touchpoints de código/paridade (WBS 22.3):**
   - `aneel.py` (e espelho JS `web/engines/consumidor.js:1003,1024,1087-1088`): `art. 600` → `art. 602` (`5 anos` e dispensa documental `<= 90d`), `art. 618` (sem depreciação + IPCA), `art. 435` (`30 dias` memória/histórico) e revogação do `art. 621, VIII` pela REN 1.137/2025.
   - `tarifas_sociais.py` (e espelho JS `web/engines/familia_social.js:966` + teste existente `tests/test_tarifas_e_gas.py:35-41`): alinhar `indigena_ou_quilombola` (Lei nº 15.235/2025 / REN 1.147/2025 `art. 177, §§ 1º e 5º`: exige CadÚnico `<= 1/2 SM` ou BPC e endereço/IBGE do mesmo município) e alerta ICMS/COSIP mesmo `<= 80 kWh`.
   - **Invariantes de schema em `#88`:** preservar `ConfigDict(extra="forbid")` em Python (`AneelParams`, `AneelEnergiaInput`, `AneelEnergiaResult`) e `additionalProperties: false` nos schemas MCP/JSON correspondentes.
4. **Tarifa Hora Certa:** aguardar publicação do número final da REN no DOU (e resolução da divergência `05/04/2027` vs. `90 dias` para novos sistemas GD) antes de codificar regras ou datas no domínio `consumidor`.
