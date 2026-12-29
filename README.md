# direitos-br

> **Deterministic, zero-PII Brazilian federal benefits, labor, pension, payroll/IRRF, family-farming, consumer-rights, banking/Pix, SUS/health, citizen tax/IRPF & access-to-justice rule engine, CLI, and MCP server (Official Python SDK v2).**
> Built so cheap/local AI agents and community assistants can evaluate Brazilian social, labor, INSS, housing, payroll/IRRF 2026, rural, consumer, financial/banking, public health (SUS), IRPF/Cashback, and access-to-justice/alimony rights locally, accurately, and at zero runtime cost—without ever collecting CPF, CNS, NIS, PIS/PASEP, NIT, PNR, UC, CID, Pix keys, bank accounts, card numbers, IRPF receipts, OAB/case numbers, names, or addresses.

Motor determinístico em Python 3.12 (`Decimal` exato + tabelas normativas versionadas em TOML), CLI (`click`), Web App estático zero-PII (**46** cards no hub com filtros por categoria), catálogo offline opcional ANVISA/CNES (`direitos-br[saude-dados]`) e servidor **Model Context Protocol (MCP)** (`mcp>=2.0.0`, `MCPServer`, **55** ferramentas base `read_only` — ou **57** com `saude-dados` sincronizado — em **7** domínios com escopo `--domains`) cobrindo **direitos sociais, mobilidade rodoviária (Ônibus ANTT), trânsito (multas, SNE 40%, CNH 20/30/40 e decadência CTB), prioridades e meia-entrada federal (PAPI), contratos imobiliários (Inquilinato & Distrato), PcD, programas com execução regional (CNH Social e Seguro-Defeso), trabalhistas e trabalho complementar (Empregado Doméstico / Guia DAE & Adicionais CLT), previdenciários, habitacionais, salário líquido CLT/IRPF, MEI & comparador CLT × PJ, agricultura familiar, direitos do consumidor (CDC, ANAC, ANEEL, ANATEL, ANS & JEC), financeiros/bancários (Pix MED 2.0, Serviços Essenciais CMN 3.919, Rotativo 100%, Consignado INSS/BPC/CLT, Superendividamento e SPC/Serasa), saúde pública / SUS (Farmácia Popular, RENAME CBAF/CESAF/CEAF e Falta no SUS / Ouvidoria 136 / Defensoria), tributários cidadãos (IRPF Doença Grave Lei 7.713, IRPF Anual Simplificado × Completo + Redutor Lei 15.270/2025 e Cashback da Reforma Tributária) e acesso à justiça / pensão alimentícia (Gratuidade CPC, DPU/DPE, Juizados e Execução/Reajuste de Alimentos)** do Brasil (`2026-01`, `2026-10` e *scaffold* provisório `2027-01`).

### Acesso Rápido

- **Calculadora Web Gratuita (100% no navegador, Zero-PII):** https://vstiago.github.io/direitos-br/
- **Projeto Irmão para Empreendedores (`mei-br`, MEI & transição para ME):** [Web App](https://vstiago.github.io/mei-br/) · [GitHub (`vstiago/mei-br`)](https://github.com/vstiago/mei-br) — buscador de 471 ocupações Anexo XI (CNAE), desenquadramento LC 238/2026, perdão de dívidas, custo de 1–2 funcionários, preço/NFS-e e compras públicas (`Contrata+Brasil`)
- **Projeto Irmão para Estudantes (`estudante-br`, Educação Básica, Técnica & Superior):** [Web App](https://vstiago.github.io/estudante-br/) · [GitHub (`vstiago/estudante-br`)](https://github.com/vstiago/estudante-br) — 14 módulos Zero-PII para SISU Multi-ENEM 2027, Cotas (Lei nº 14.723/2023), FIES, PNAES/acúmulo de bolsas, Técnico/IF/ETEC & Catálogo CNCT, EJA/ENCCEJA, Frequência (60%/75%/80%), Educação Básica/AEE/Escolas (181 mil escolas + IDEB), Material Escolar/Escola Privada, Estágio, Jovem Aprendiz e Meia-Entrada/Passe Livre
- **Projeto Irmão para Saúde, SUS & Planos (`saude-br`, Zero-PII):** [Web App](https://vstiago.github.io/saude-br/) · [GitHub (`vstiago/saude-br`)](https://github.com/vstiago/saude-br) — hub dedicado (`v0.9.0`, 32 módulos PWA offline em 5 categorias, 30 tools MCP) para medicamentos (ANVISA/CMED/RENAME/Farmácia Popular + farmácias credenciadas, cesta, receitas/controlados, importação PF, CONITEC/PCDTs e checklists LME), rede SUS e prevenção (CNES, PNI 2026, gestante/neonatal, RAPS/CAPS, TFD, OPM/SIGTAP e doação de sangue/REDOME), auditoria ANS (reajuste/faixa etária/RN 566/623/Rol TUSS/DUT/ADI 7.265, operadoras, carências, reembolso, coparticipação, arts. 30–31, inadimplência, cancelamento, RN/adotivo, urgência e descredenciamento) e Direitos do Paciente & Ouvidoria (Oncologia 30/60d, acompanhante, filas de regulação, prontuário LGPD/20 anos e minutas de requerimentos). **Aviso de descontinuação (1 minor release):** `direitos_br.domains.saude` e `/api/v1/saude/*` seguem funcionais nesta versão, mas emitem avisos de migração para `saude-br` (`uvx saude-br mcp`); veja [docs/ADR-saude-deprecation.md](docs/ADR-saude-deprecation.md).
- **Projeto Irmão para o Produtor Rural (`campo-br`, Zero-PII):** [Web App](https://vstiago.github.io/campo-br/) · [GitHub (`vstiago/campo-br`)](https://github.com/vstiago/campo-br) — hub offline dedicado para o campo brasileiro: Raio-X do Produtor, ZARC 2026/27, FUNRURAL 2027, Reforma Tributária no Campo (LC nº 214/2025), Plano Safra/PROAGRO/Garantia-Safra, ITR/VTN, IRPF/LCDPR, Segurado Especial, Trabalho Rural e PNAE/PAA.
- **Projeto Irmão para Risco Climático & Desastres (`atlas-risco-br`, Zero-PII):** [Web Map](https://vstiago.github.io/atlas-risco-br/) · [GitHub (`vstiago/atlas-risco-br`)](https://github.com/vstiago/atlas-risco-br) — motor local-first nos 5.573 municípios (`GeoParquet 1.1` / `DuckDB-Wasm` / `PMTiles`) com histórico S2iD/DOU e alertas CEMADEN/INMET a cada 3h.
- **Guia Estruturado para Agentes de IA (`llms.txt`):** https://vstiago.github.io/direitos-br/llms.txt
- **Official MCP Registry & Diretórios (`io.github.vstiago/direitos-br`):** [Registry](https://registry.modelcontextprotocol.io/?search=io.github.vstiago/direitos-br) · [`server.json`](server.json) (`uvx` PyPI `stdio` + remoto `streamable-http`) · [`glama.json`](glama.json) · [Guia de publicação](docs/MCP_REGISTRY.md)
- **Servidor MCP Local (55 ferramentas base / 57 com catálogo opcional ANVISA+CNES, custo zero):** `uvx direitos-br serve` *(ou direto do Git: `uvx --from git+https://github.com/vstiago/direitos-br direitos-br-mcp`; extra dados: `pip install "direitos-br[saude-dados]"`)*
- **API REST Zero-PII + Endpoint Remoto MCP (`/mcp` e `/mcp/{domain}`):** `uv run direitos-br serve --transport http` (inclui `Dockerfile`, opt-in `INSTALL_SAUDE_DADOS=1` e `./deploy/cloudrun-deploy.sh`)
- **Roadmap & WBS (Backlog):** [docs/WBS.md](docs/WBS.md) · [GitHub Issues](https://github.com/vstiago/direitos-br/issues)
- **Histórico de Versões (Release Log):** [CHANGELOG.md](CHANGELOG.md)

---

## Princípios de Arquitetura

1. **Zero-PII por construção (`extra="forbid"`)**: todos os modelos de entrada (`HouseholdProfile`, `PersonProfile`, `McmvInput`, `ReformaCasaBrasilInput`, `InquilinatoInput`, `DistratoImovelInput`, `SalarioLiquidoInput`, `RescisaoCltInput`, `FgtsSaqueAniversarioInput`, `FeriasInput`, `DecimoTerceiroInput`, `EmpregadoDomesticoInput`, `AdicionaisCltInput`, `MeiInput`, `ComparadorCltPjInput`, `IncapacidadeTemporariaInput`, `SalarioMaternidadeInput`, `PensaoMorteInput`, `ProuniFiesInput`, `PeDeMeiaLicenciaturasInput`, `PaaInput`, `AcreditaInput`, `MoveBrasilInput`, `PasseLivrePcdInput`, `IsencaoVeiculoPcdInput`, `CnhSocialInput`, `SeguroDefesoInput`, `OnibusAnttInput`, `TransitoCtbInput`, `PrioridadesMeiaEntradaInput`, `CdcInput`, `AnacVooInput`, `AneelEnergiaInput`, `AnatelTelecomInput`, `AnsPlanoSaudeInput`, `FarmaciaPopularInput`, `RenameInput`, `FaltaSusInput`, `PixMedBancoInput`, `RotativoConsignadoInput`, `SuperendividamentoInput`, `NegativacaoInput`, `IrDoencaGraveInput`, `IrpfAnualInput`, `CashbackReformaInput`, `GratuidadeAcessoInput`, `PensaoAlimenticiaInput`, `AnvisaGenericosInput`, `CnesUnidadesInput`, `SeguroDesempregoInput`, `AbonoSalarialInput`, `InssProfile`, `PronafProfile`) aceitam apenas idades, prazos, valores numéricos (`Decimal`), termos genéricos, UF/IBGE (ou grade geográfica quantizada em `0,01°`) e flags booleanas. Chaves como `cpf`, `nis`, `pis`, `pasep`, `nit`, `cnpj`, `nome`, `name`, `endereco`, `address`, `rg`, `telefone`, `email`, `localizador`, `pnr`, `localizador_pnr`, `codigo_reserva`, `unidade_consumidora`, `numero_uc`, `numero_carteirinha`, `cartao_sus`, `numero_cns`, `prontuario`, `numero_lme`, `numero_receita`, `cid`, `cid10`, `cid11`, `placa`, `chave_pix`, `pix`, `conta_bancaria`, `numero_conta`, `agencia`, `numero_cartao`, `cartao_credito`, `cvv`, `codigo_barras`, `linha_digitavel`, `e2e_id`, `id_transacao`, `numero_bo`, `boletim_ocorrencia`, `numero_recibo_irpf`, `recibo_irpf`, `titulo_eleitoral`, `oab`, `numero_oab`, `numero_autos`, `processo_judicial`, `numero_vara`, `certidao_nascimento`, `certidao_casamento`, `nome_alimentando`, `laudo_numero`, `chave_nfe`, `numero_nfe`, `matricula_imovel`, `inscricao_imobiliaria`, `iptu_numero`, `nome_locador`, `nome_locatario`, `nome_fiador`, `creci`, `numero_creci`, `esocial_codigo`, `codigo_acesso_esocial`, `numero_dae`, `nis_empregado`, `cnh`, `registro_cnh`, `ait`, `auto_infracao`, `numero_ait`, `bilhete_onibus`, `localizador_onibus`, `numero_cie`, `numero_ciptea`, `comprovante_doacao_numero`, `senha`, `token` e quaisquer campos extras desconhecidos são rejeitados antes do cálculo.
2. **Aritmética exata em `Decimal`**: zero `float` em valores monetários ou limites per capita (`renda_total <= limite_per_capita * membros`).
3. **Versionamento normativo por data (`TOML`)**: seleção automática da tabela vigente conforme `data_referencia`:
   - `2026-01.toml` (`>= 2026-01-01`, vigente até set/2026; inclui Anexo LXXVII / Portaria GM/MS nº 6.613/2025 na Saúde)
   - `2026-10.toml` (`>= 2026-10-01`, vigente com reajuste do Bolsa Família — Decreto nº 13.120/2026, Reforma Casa Brasil — Portaria MCID nº 499/2026, MCMV — Portaria MCID nº 333/2026, Move Brasil — Lei nº 15.503/2026, transição aérea ANAC Res. nº 813/819-2026 e MED 2.0 multicamadas / 80 dias Res. BCB nº 493/2025 + IN nº 766/2026 desde `26/10/2026`, e Anexo LXXVII-A do PFPB — Portaria GM/MS nº 12.091/2026)
   - `2027-01.toml` (`>= 2027-01-01`, `provisional = true` — *scaffold* com escalonamento constitucional automático da EC nº 103/2019 no INSS (`94/104` pontos, `60/65` anos na idade progressiva), transição MEI da LC nº 238/2026 (**R$ 110 mil**, 2 empregados), transição tributária de veículo PcD da LC nº 214/2025 (`CBS/IBS` zerados até R$ 100 mil e IS zero até R$ 200 mil), evolução do Cashback CBS/IBS (`LC nº 214/2025`), alçadas JEC/Juizados/STF atualizadas e SM definitivo de **R$ 1.743,00** (**Decreto nº 13.219, de 23/12/2026**; demais parâmetros como INSS/CBS/LOA seguem provisórios)).
4. **100% offline e somente leitura**: todas as 55 ferramentas base (e as 2 opcionais ANVISA/CNES sobre SQLite local) possuem `read_only_hint=True` e `open_world_hint=False`, sem chamadas de rede em tempo de execução.

---

## Cobertura Normativa Verificada

| Programa / Direito | Base Legal Principal | Regra / Valor 2026 |
| --- | --- | --- |
| **Mobilidade ANTT, Trânsito CTB & Prioridades/Meia-Entrada** | Res. ANTT nº 6.033/2023; Lei nº 11.975/2009; CTB (Lei nº 9.503/1997, Leis nº 14.071/2020 e nº 14.229/2021); Lei nº 10.048/2000 (redação Lei nº 14.626/2023); Estatuto da Pessoa Idosa (Lei nº 10.741/2003 + Lei nº 13.466/2017); Lei nº 12.933/2013; CPC art. 1.048; Lei nº 9.784/1999 art. 69-A | **Ônibus ANTT:** 2 vagas gratuitas + **50%** (Idoso `>= 60a <= 2 SM`, ID Jovem `15–29a <= 2 SM`) / Passe Livre PcD `<= 1 SM` / criança colo `<= 5a`; cancelamento `>= 3h` máx. **5%** (**0%** online 7d CDC); bilhete **12m** (remarcação máx. 20%); atraso `> 1h` (reacomodação/devolução) e `> 3h` (alimentação/pernoite); bagagem **30+5 kg** (excesso 0,5%/kg) e **3.000/10.000 UMRP** (`R$ 876,92` / `R$ 2.923,08`). **Trânsito CTB:** R$ 88,38–R$ 293,47 (× fator até 60x), **20%** / **40% SNE** (c/ alerta renúncia), teto **40/30/20 pts** (+ **40 pts EAR** c/ reciclagem 30–39), PPD, art. 267 obrigatório e decadência **30d/180d/360d**. **Prioridades/Meia:** **80+** superprioridade, caput + **doador 120d**, meia **50%** (cota **40%** exceto 60+), CPC 1.048 / art. 69-A, CDT **5%/2%** e urbano **65+**. |
| **Contratos Imobiliários (Inquilinato & Distrato)** | Lei do Inquilinato (Lei nº 8.245/1991, arts. 4º, 6º, 22, 23, 37, 38, 46 e 47); Lei do Distrato (Lei nº 13.786/2018); Lei nº 4.591/1964 (arts. 43-A e 67-A); Lei nº 6.766/1979 (art. 32-A); STJ Súmula 543 e Tema 938 | **Inquilinato:** multa proporcional ao prazo restante (isento por transferência/aviso 30d ou prazo indeterminado), garantia única e teto da caução em **3 meses**, separação ordinárias × extraordinárias/IPTU e denúncia vazia (>= 30m). **Distrato:** arrependimento em **7d**, tolerância atraso **180d** (ou resolução 100% em 60d / **1% a.m.**), retenção máx. **25%** (s/ afetação), **50%** (c/ afetação) ou **10%** (loteamento) + fruição e corretagem destacada. |
| **Trabalho Complementar (Empregado Doméstico DAE & Adicionais CLT)** | LC nº 150/2015 (Simples Doméstico); Lei nº 14.438/2022 (DAE dia 20); CLT (arts. 59, 73, 165, 192, 193, 391-A e 543); Lei nº 5.889/1973; Lei nº 8.213/1991 art. 118; STJ/TST Súmulas 172, 244, 339 e Tema 17 IRR | **Doméstico & DAE:** distinção diarista (<= 2d/sem), guia DAE até dia 20 (**20%** patronal = **8%** INSS + **0,8%** GILRAT + **8%** FGTS + **3,2%** reserva rescisória + INSS/IRRF 2026 - Salário-Família), VT (até 6%) e provisões 13º/férias. **Adicionais CLT:** HE **50%/100%**, noturno urbano (**52m30s + 20%**) e rural (**25%**), escolha automática do maior entre insalubridade (10/20/40% SM) × periculosidade (30% salário-base), DSR e estabilidades (gestante, B91, CIPA, sindical, pré-aposentadoria). |
| **Direitos Tributários Cidadãos (`tributario`: IR Doença Grave, IRPF Anual & Cashback Reforma)** | Lei nº 7.713/1988 (art. 6º, XIV/XXI); Lei nº 9.250/1995 (art. 30 § 2º, arts. 8º, 10, 11-A, 16-A); Lei nº 15.191/2025 & Lei nº 15.270/2025; CTN art. 168 I; Súmulas 598 e 627 STJ; STF ADI 6.025; LC nº 214/2025, LC nº 227/2026 & Dec. nº 12.955/2026 | **IR Doença Grave:** **18 condições** taxativas para aposentado/pensionista/reserva (não ativa), laudo particular válido (Súmula 598), remissão sem sintomas (Súmula 627), restituição até **60 meses/5 anos** e JEF até `60 SM`. **IRPF Anual:** Simplificado (**20% até R$ 17.640**) × Completo (INSS, dependente **R$ 2.275,08**, educação **R$ 3.561,50**, PGBL **12%**, saúde/pensão), redutor anual **Lei 15.270/2025** (`<= R$ 60k` / `<= R$ 88,2k`) e imposto mínimo `> R$ 600k`. **Cashback CBS/IBS:** CadÚnico `<= 0,5 SM`/capita + CPF regular, alíquotas por serviço essencial e transição `2026-01` → `2026-10` → `2027-01`. |
| **Acesso à Justiça & Pensão (`justica`: Gratuidade CPC/DPU/DPE/Juizados & Alimentos)** | CPC (Lei nº 13.105/2015, arts. 98–102, 523, 528, 529 § 3º, 833 § 2º); Res. CSDPU nº 240/2025; CLT art. 790 § 3º; Leis nº 9.099/1995, 10.259/2001 e 12.153/2009; Código Civil arts. 198, 206 § 2º e 1.694–1.699; Súmulas 309, 358 e 621 STJ | **Gratuidade & DPU/DPE/Juizados:** presunção **DPU** (`<= 2 SM` familiar ou `<= 0,5 SM`/capita; saúde `<= 5 SM` ou `<= 1 SM`/capita), referência **DPE** (`<= 3 SM`), **CLT** objetivo (`<= 40%` teto RGPS), CPC arts. 98–102 e roteamento **JEC** (`20 SM` s/ adv. / `40 SM` c/ adv.), **JEF/JEFP** (`60 SM`) ou Vara Comum. **Pensão Alimentícia:** prisão civil até **3 parcelas** vencidas + vincendas (Súmula 309) vs. penhora, desconto máx. **50%** em folha, teto sugerido **30%** por renda, reajuste e Súmulas 358/621. |
| **Bancos, Dívidas & Golpes (`financeiro`: Pix MED 2.0, Rotativo, Consignado, Superendividamento & SPC/Serasa)** | Res. BCB nº 1/2020, Res. BCB nº 493/2025 & IN BCB nº 766/2026; Res. CMN nº 3.919/2010; Lei nº 14.690/2023 & Res. CMN nº 5.112/2023; Lei nº 10.820/2003, Lei nº 14.601/2023 & Lei nº 15.179/2025; Lei nº 14.181/2021 & Decreto nº 11.567/2023; CDC arts. 14, 27, 42 e 43; Súmulas 323, 359, 385, 479 e 548 STJ | **Pix MED 2.0:** `80d` para vítima (e `80d` recebedor em `2026-10` vs. `30d` antes), `72h/7d/96h`, rastreamento multicamadas (`26/10/2026+`), Súmula 479 STJ e Pacote Essencial gratuito (`4/2/2`). **Rotativo & Consignado:** teto **100%** (máx. 2x principal); margens **INSS 45%** (`35%+5%+5%`, teto `1,85%/2,46%` a.m., 90d), **BPC 35%** e **CLT 40%** (Crédito do Trabalhador). **Superendividamento:** mínimo existencial R$ 600,00 (com ressalva STF), plano `<= 5` anos (`180d` carência / `2` anos). **SPC/Serasa:** baixa em **5d úteis** (548), notificação prévia (359), teto **5 anos** (323) e Súmula 385. |
| **Saúde & Medicamentos no SUS (Farmácia Popular, RENAME & Falta no SUS)** | Decreto nº 5.090/2004; Portarias GM/MS nº 6.613/2025 e nº 12.091/2026; Lei nº 14.214/2021 & Decreto nº 11.432/2023; Lei nº 8.080/1990 (arts. 19-M–19-U); PRC GM/MS nº 2/2017 & Portaria nº 13/2020; Lei nº 12.732/2012 & nº 13.896/2019; STF Temas 6 (SV 61), 500 e 1.234 (SV 60) | **Farmácia Popular:** **41 itens 100% gratuitos** em **12 indicações** (incl. dapagliflozina; receita `180d` / anticoncepcional `365d` / fralda `60+` ou PcD até `40/10d` + procura p/ terceiro); **Dignidade Menstrual** (`10–49` anos, CadÚnico `<= R$ 218` ou estudante público `<= 1/2 SM`, isenção rua, autorização `180d` / `40` abs. em `56d`). **RENAME:** roteamento **CBAF**, **CESAF**, **CEAF (1A/1B/2/3)** com LME `90d`/`6` meses, **CACON/UNACON** (`30d`/`60d`), **Hospitalar** e não incorporado (`180+90d` CONITEC). **Falta no SUS:** protocolo Disque `136`, competência **Federal/DPU** (`>= 210 SM`/ano, Tema 500 ou CEAF 1A/CESAF) vs. **Estadual/DPE** (`< 210 SM`, ressarcimento `65%`/`80%` onco ou `0% <= 7 SM`), **6 requisitos SV 61** e Juizados (`<= 60 SM`). |
| **Direitos do Consumidor (CDC, ANAC, ANEEL, ANATEL, ANS & JEC)** | Lei nº 8.078/1990 (CDC); STJ EAREsp 676.608/RS (Tema 929); Lei nº 9.099/1995; Res. ANAC nº 400/2016 + Res. 813/819-2026; Convenção de Montreal; REN ANEEL nº 1.000/2021 + PRODIST; Novo RGC Anatel Res. nº 765/2023; RN ANS nº 566/2022 + RN 623/2024 + Lei nº 14.454/2022 + STF ADI 7.265 | **CDC:** arrependimento **7d** + frete, defeitos **30d/90d** + contratual (troca imediata essencial ou **> 30d**), **dobro** em cobrança paga s/ engano justificável. **ANAC:** assistência (com transição em **26/10/2026**), art. 21 (`>= 4h`/cancelamento), preterição **250/500 DES**, 24h/7d e bagagem **1.131/1.519 DES**. **ANEEL:** PID (`1d útil`/`10d`, resp. `15/30d`, pgto `20d`, 5a), continuidade **24h/48h/DIC/FIC/DMIC**, corte **4h** gratuito. **ANATEL:** fatura **3a/30d** (suspende valor contestado), cancelamento **imediato/2d úteis**, fidelidade **12m** proporcional, aviso corte **15d**. **ANS:** prazos **`0/3/7/10/14/21`d úteis**, resp. **`0/5/10/7`d úteis**, reembolso **30d**, **5 requisitos ADI 7.265**. **JEC:** **20 SM** (R$ 32.420) s/ advogado / **40 SM** (R$ 64.840) c/ advogado. |
| **Direitos PcD (Passe Livre Digital & Veículo PcD)** | Lei nº 8.899/1994; Portarias Interministeriais nº 2 e nº 3/2026; Lei nº 8.989/1995; LC nº 214/2025 (redação LC nº 227/2026); Lei nº 8.383/1991 art. 72 IV; STF ADIs 7.779/7.790; Convênios ICMS 38/2012 e 133/2026 | **Passe Livre Digital (`passelivre.antt.gov.br`):** PcD + CadÚnico ou API renda INSS `<= 1 SM/capita` (**R$ 1.621**), `>= 2` vagas, reserva `3h` antes, até **5 acompanhantes** (1/trecho com atestado CFM gov.br), análise `15d`. **Veículo PcD:** teto **R$ 200 mil** descontando adaptações; **IPI** zero integral até 31/12/2026 e **CBS/IBS** zero até **R$ 100 mil** + **IS** zero até **R$ 200 mil** em `2027-01`, grau leve/TEA 1 incluídos, dispensa de adaptação, IOF (`<= 127 cv`, 1x/vida) e **separação explícita de ICMS/IPVA por UF**. |
| **Programas Regionais (CNH Social & Seguro-Defeso)** | Lei nº 15.153/2025; CTB arts. 140, 148-A (§ 10) e 320; Lei nº 10.779/2003; Lei nº 15.265/2025 (art. 37); Lei nº 15.399/2026 | **CNH Social:** `>= 18a`, alfabetizado, CadÚnico `<= 0,5 SM/capita` ou `<= 3 SM` totais, custeio com multas, exame toxicológico obrigatório na 1ª A/B e alerta de **edital aberto no Detran da UF**. **Seguro-Defeso (MTE):** **1 SM/mês** até **5 parcelas/ano**, pescador exclusivo, RGP `>= 12m`, venda/GPS `>= 6/12m`, CadÚnico obrigatório **sem teto de renda**, biometria, REAP e alerta regional de **calendário de piracema/defeso**. |
| **Salário Mínimo 2026** | Decreto nº 12.797/2025 | **R$ 1.621,00** (`1/4 SM = R$ 405,25`, `1/2 SM = R$ 810,50`, `2 SM = R$ 3.242,00`, `3 SM = R$ 4.863,00`) |
| **Salário Líquido CLT, INSS Progressivo, Salário-Família & IRPF 2026** | Lei nº 15.270/2025; Lei nº 15.191/2025; Portaria Interministerial MPS/MF nº 13/2026 | **INSS progressivo** (7,5%–14%, teto **R$ 8.475,55**, desconto máx. **R$ 988,09**), **Salário-Família** (**R$ 67,54/cota** até **R$ 1.980,38**), escolha automática entre desconto simplificado (**R$ 607,20**) × deduções legais, **isenção total de IRRF até R$ 5.000/mês**, redução gradual até **R$ 7.350/mês** e depósito patronal **FGTS 8%**. |
| **Rescisão CLT, Férias & 13º Salário** | CLT arts. 129–145, 477, 482, 484-A, 487; Lei nº 12.506/2011; Lei nº 4.090/1962; Lei nº 15.270/2025 | **TRCT completo** (5 modalidades), aviso prévio proporcional até **90 dias** + projeção (OJ 82 TST), tributação separada INSS/IRRF (saldo vs. 13º; férias/aviso indenizados isentos), multa **40%/20% FGTS**, **Férias + abono pecuniário isento (até 10d)** e **13º (1ª e 2ª parcelas)**. |
| **FGTS Saque-Aniversário vs. Saque-Rescisão** | Lei nº 8.036/1990 (arts. 20-A a 20-D e Anexo, redação Lei nº 13.932/2019); Res. CCFGTS nº 1.130/2025; MP nº 1.331/2025 | **Tabela 7 faixas** (`50%`–`5%` + parcela adicional), janela trimestral de aniversário, comparação imediata na rescisão (libera apenas multa **40%** ou acordo **20%**, retendo o saldo após 23/12/2025), retorno no **1º dia do 25º mês** (bloqueado com antecipação ativa) e transição de **5 para 3 parcelas** em 01/04/2027. |
| **Reforma Casa Brasil** | Lei nº 14.620/2023 (art. 4º, VI); Res. CMN nº 5.209/2025 e nº 5.301/2026; Portaria MCID nº 499/2026 | Versão lançamento (`2026-01`: Faixa 1 <= R$ 3.200 a **1,17% a.m.** / Faixa 2 <= R$ 9.600 a **1,95% a.m.**, R$ 5 mil–R$ 30 mil, 24–60m) × pós-mai/2026 (`2026-10`: faixa única <= **R$ 13 mil**, **0,99% a.m.**, R$ 10 mil–R$ 50 mil, **36–72m**, FGHab integral). Price/SAC exatos, `parcela <= 25%` da renda, `idade + prazo <= 80`, liberação `90%/10%` em `55` dias e nota Caixa > R$ 5 mil (`MP nº 1.382/2026`). |
| **MEI 2026/2027 & Comparador CLT × PJ** | LC nº 123/2006 (Anexos III/V, Fator R); LC nº 238/2026; RIR art. 145 | **DAS-MEI 2026** (**R$ 82,05** comércio, **R$ 86,05** serviços, **R$ 87,05** misto; caminhoneiro 12% até **R$ 200,52**), teto **R$ 81 mil** / **R$ 251,6 mil** (2027 provisório **R$ 110 mil**), tolerância +20% vs. desenquadramento, isenção IRPF (**32%/8%**) e comparador CLT (13º, férias, FGTS) × PJ (**Fator R >= 28% Anexo III** / Anexo V / MEI). |
| **ProUni, FIES / FIES Social & Pé-de-Meia Licenciaturas** | Lei nº 11.096/2005; Lei nº 10.260/2001; Edital MEC nº 3/2026; Portaria CAPES nº 6/2025 | **ProUni:** 100% até **1,5 SM** (**R$ 2.431,50**) e 50% até **3,0 SM** (**R$ 4.863,00**), ENEM `>= 450` e via professor sem renda. **FIES / FIES Social:** até **3,0 SM** regular (`>= 1 SM` total) ou até **100%** sem comprovação na CPSA no **FIES Social** (`<= 0,5 SM` = **R$ 810,50** + CadÚnico). **Pé-de-Meia Licenciaturas:** **R$ 1.050/mês** (**R$ 700** + **R$ 350** poupança) por até **48 meses** (ENEM `>= 650` presencial via Sisu/ProUni/FIES). |
| **Programa Acredita (1º Passo & ProCred 360)** | Lei nº 14.995/2024; Lei nº 13.999/2020 art. 12-A | **1º Passo (CadÚnico):** 18–65 anos, microcrédito **R$ 500–R$ 21.000** com **100% FGO** e 50% para mulheres (16–17a qualificação). **ProCred 360 (MEI/ME `<= R$ 360 mil`):** limite de **30%** geral ou **50%** para empresas lideradas por mulheres/MEI mulher (teto **R$ 150 mil/CNPJ**), juros **SELIC + até 5% a.a.**, prazo **48m** e carência até **6m** (sujeito à análise bancária). |
| **Move Brasil (Frota, Apps, Táxis & Entregadores)** | MP nº 1.359/2026; Resolução CMN nº 5.304/2026; Lei nº 15.503/2026 | **Apps & Taxistas (R$ 30 bi):** teto **R$ 150 mil / 72m / 12m** (`2026-01`) ou **R$ 200 mil / 84m / 6m** (`2026-10` Lei 15.503), `>= 100` corridas, **12,60% a.a.** geral × **11,50% a.a.** mulheres + até **10%** itens segurança, PEAC-FGI **80%**. **Entregadores 2 rodas:** 0 km <=165cc/7,5kW/bike 1kW sem CNH A, **48m**, **100% FGO**. **Caminhões/Ônibus BNDES (R$ 21,2 bi):** até **R$ 50 mi**, **120m**, carência **12m**, ref. **11,30% a.a.**, FGI. Resposta gov.br em até **10 dias úteis**. |
| **Bolsa Família** | Lei nº 14.601/2023; Decreto nº 13.120/2026; Portaria MDS nº 1.191/2026 | Entrada até **R$ 218,00/capita**. Pré-out/2026 (`2026-01`): BRC **R$ 142**, piso **R$ 600**, BPI **R$ 150**, BVF **R$ 50**. Pós-out/2026 (`2026-10`): BRC **R$ 164**, piso **R$ 691**, BPI **R$ 173**, BVF **R$ 58**. |
| **Regra de Proteção & Retorno Garantido** | Lei nº 14.601/2023; Portaria MDS nº 1.191/2026 | Coorte atual (`post_2025_07`): até **R$ 706,00/capita** por **18 meses** (50%). Legada (`pre_2025_07`): até **R$ 759,00** por **24 meses**. Retorno Garantido: **36 meses**. Inclui simulador de emprego formal. |
| **BPC / LOAS & Auxílio-Inclusão** | Lei nº 8.742/1993; Lei nº 15.077/2024; Decreto nº 12.534/2025; Lei nº 14.176/2021 | **1 SM (R$ 1.621,00)**, 12x/ano. Auditoria em **trilha dupla** (INSS administrativa `<= 1/4 SM` com Bolsa Família vs. judicial excluindo Bolsa Família e deduzindo gastos médicos contínuos -> `potentially_eligible_judicial`). Auxílio-Inclusão: **1/2 SM (R$ 810,50/mês)** para BPC PcD em emprego formal `<= 2 SM`. |
| **Tarifa Social de Energia + Água + Gás do Povo** | Lei nº 15.235/2025 (Luz do Povo); Lei nº 14.898/2024; Lei nº 15.348/2026 | **TSEE Faixa 1:** gratuita até **80 kWh/mês**; **Desconto Social Faixa 2:** isenção CDE até **120 kWh/mês** (`> 1/2 SM` e `<= 1 SM`). **Água:** 50% até **15 m³/mês**. **Gás do Povo:** 4 recargas/ano (2-3 membros) ou 6 recargas/ano (4+ membros). |
| **Pé-de-Meia** | Lei nº 14.818/2024; Portaria MEC nº 169/2026 | CadÚnico `<= 1/2 SM/capita`. **Regular (14-24 anos)** e **EJA (19-24 anos)**: matrícula, frequência, conclusão e bônus ENEM. |
| **Farmácia Popular, ID Jovem, Carteira do Idoso e Isenção ENEM/Concursos** | Decreto nº 5.090/2004; Lei nº 12.852/2013; Lei nº 10.741/2003; Lei nº 13.656/2018 | 41 itens gratuitos + fraldas + Dignidade Menstrual; ID Jovem (15-29y, renda familiar `<= 2 SM`); Carteira do Idoso (60+, individual `<= 2 SM`); isenção por CadÚnico `<= 1/2 SM` ou doador de medula óssea (REDOME). |
| **Minha Casa, Minha Vida (MCMV)** | Lei nº 14.620/2023; Portaria MCID nº 333/2026 | Faixas urbanas até **R$ 3.200 / R$ 5.000 / R$ 9.600 / R$ 13.000** (`2026-10`; ou R$ 2.850 / 4.700 / 8.600 / 12.000 em `2026-01`); rurais até **R$ 50 mil / R$ 70,9 mil / R$ 134 mil/ano**. Imóveis até **R$ 275 mil (F1/F2)**, **R$ 400 mil (F3)**, **R$ 600 mil (F4)**. Subsídio FGTS até **R$ 65 mil (Norte)** / **R$ 55 mil (demais)**; isenção de 100% para BF/BPC na Faixa 1 subsidiada; juros FGTS (4,0%–10,0% a.a.) + SAC e Price. |
| **Seguro-Desemprego** | Lei nº 7.998/1990; Lei nº 13.134/2015; LC nº 150/2015; Tabela MTE 2026 | Piso **R$ 1.621,00**, teto **R$ 2.518,65** (`faixa 1 <= R$ 2.222,17` * 0,80; `faixa 2 <= R$ 3.703,99`), 3 a 5 parcelas (`clt_formal`), 3 parcelas de 1 SM (`domestico` e `resgatado`). |
| **Abono Salarial PIS/PASEP** | Lei nº 7.998/1990, art. 9º; EC nº 135/2024; MTE 2026 (ano-base 2024) | Limite de renda média **R$ 2.766,00/mês**, cadastro `>= 5 anos`, `>= 30 dias` trabalhados; valor de **R$ 136,00** (1 mês) até **R$ 1.621,00** (12 meses) com arredondamento oficial para cima. |
| **Regras de Transição do INSS** | EC nº 103/2019; Portaria Interministerial MPS/MF nº 13/2026 | Piso **R$ 1.621,00**, teto **R$ 8.475,55**. Avalia as 6 regras RGPS: Urbana, Pontos (`93F/103M` em 2026; `94F/104M` em 2027), Idade Progressiva (`59a6m/64a6m` em 2026; `60/65` em 2027), Pedágio 50%, Pedágio 100% e Rural (Segurado Especial), com estimativa de RMI. |
| **Benefícios INSS (Incapacidade, Maternidade & Pensão por Morte)** | Lei nº 8.213/1991; EC nº 103/2019; STF ADI 2.110 / IN PRES/INSS nº 188/2025; Portaria ME nº 424/2020 | **Auxílio por Incapacidade:** 91% com trava na média dos 12 últimos salários e 15 dias pelo empregador na CLT (12m ou isenção por acidente). **Salário-Maternidade:** 120d / 180d Empresa Cidadã / 14d aborto; carência de **1 contribuição** para MEI/CI/facultativa pós-ADI 2.110. **Pensão por Morte:** cota de **50% + 10%/dep.** (100% se houver PcD grave) e durações do cônjuge por idade (`44a+` vitalícia). |
| **PRONAF — Agricultura Familiar** | Lei nº 11.326/2006; MCR 10; Plano Safra 2026/2027 | CAF ativo, `<= 4` módulos fiscais, `>= 50%` renda rural, RBAF `<= R$ 500 mil`. Identifica **PRONAF B** (`<= R$ 60 mil`, 0,5% a.a.), **A/A-C**, **Custeio Alimentos** (2,0% a.a.), **Mais Alimentos** (1,5% a.a. máquinas pequenas), **PRONAF Jovem** (2,0% a.a.) e **PRONAF Mulher**. |
| **PAA — Programa de Aquisição de Alimentos** | Lei nº 14.628/2023; Decreto nº 11.802/2023 (redação Dec. 12.089/2024 & 13.099/2026); Res. GGPAA nº 20/2025 | Todas as **5 modalidades** (CDS, Compra Direta, Formação de Estoques, PAA-Leite e Compra Institucional), dupla participação CDS (**R$ 30 mil**), teto emergencial (**R$ 30 mil / R$ 6 mi**), 1ª op. estoques (**R$ 500 mil**), compra institucional multiórgão, `+30%` orgânicos, **50% mulheres** e dispensa coletiva indígena/tradicional. |

---

## Instalação e Uso (CLI)

```bash
# Clonar e sincronizar com uv
git clone https://github.com/vstiago/direitos-br.git
cd direitos-br
uv sync

# Listar tabelas normativas disponíveis (2026-01, 2026-10, 2027-01 [PROVISÓRIO])
uv run direitos-br params --list

# Ver parâmetros vigentes em uma data específica
uv run direitos-br params --date 2026-10-15

# Executar cenários demonstrativos anônimos
uv run direitos-br demo --date 2026-10-15

# Simular Minha Casa, Minha Vida direto por parâmetros (ou --input mcmv.json)
uv run direitos-br mcmv --regiao nordeste --renda 2800 --imovel 220000 --entrada 22000 --cotista --date 2026-10-15

# Calcular Salário Líquido CLT, INSS progressivo, Salário-Família e IRPF 2026 (Lei 15.270/2025)
uv run direitos-br salario-liquido --bruto 6000 --dependentes 1 --date 2026-10-15
uv run direitos-br salario-liquido --bruto 1800 --dependentes-sf 2 --date 2026-10-15

# Simular Rescisão CLT (TRCT), Férias (c/ abono pecuniário) e 13º Salário
uv run direitos-br rescisao --bruto 6000 --anos 5 --saldo-fgts 20000 --date 2026-10-15
uv run direitos-br ferias --bruto 3000 --dias-gozo 20 --abono 10 --date 2026-10-15
uv run direitos-br decimo-terceiro --bruto 5000 --meses 12 --date 2026-10-15

# Simular MEI (DAS, Teto 2026/2027 LC 238, IRPF) e Comparador CLT x PJ (Simples Fator R)
uv run direitos-br mei --categoria servicos --faturamento 80000 --despesas 15000 --date 2026-10-15
uv run direitos-br clt-vs-pj --clt-bruto 12000 --beneficios-clt 1000 --pj-faturamento 25000 --date 2026-10-15

# Simular Benefícios INSS (Incapacidade Temporária, Salário-Maternidade e Pensão por Morte)
uv run direitos-br incapacidade --media 4000 --dias 45 --date 2026-10-15
uv run direitos-br salario-maternidade --categoria mei --contribuicoes 1 --date 2026-10-15
uv run direitos-br pensao-morte --base 5000 --dependentes 1 --idade-conjuge 45 --date 2026-10-15

# Simular Educação Superior (ProUni, FIES / FIES Social e Pé-de-Meia Licenciaturas)
uv run direitos-br prouni-fies --renda-familiar 1500 --membros 3 --media-enem 680 --cadunico --licenciatura --date 2026-10-15
uv run direitos-br pe-de-meia-licenciaturas --media-enem 680 --ingresso sisu --duracao-meses 48 --date 2026-10-15

# Simular PAA, Programa Acredita e Move Brasil
uv run direitos-br paa --modalidade compra_doacao_simultanea --dupla-cds --organico --date 2026-10-15
uv run direitos-br acredita --perfil microempresa --faturamento 360000 --mulher-lideranca --selic 14.75 --date 2026-10-15
uv run direitos-br move-brasil --modalidade aplicativos_taxistas --perfil motorista_aplicativo --meses-atividade 6 --viagens 120 --valor-veiculo 180000 --mulher --date 2026-10-15

# Simular Reforma Casa Brasil (0,99% a.m. até R$ 50 mil) e FGTS Saque-Aniversário vs. Rescisão
uv run direitos-br reforma-casa-brasil --renda 4500 --credito 20000 --prazo 72 --idade 38 --amortizacao price --date 2026-10-15
uv run direitos-br fgts-saque-aniversario --saldo 10000 --mes-aniversario 6 --demissao sem_justa_causa --date 2026-10-15

# Simular Direitos PcD (Passe Livre Digital & Veículo PcD) e Programas Regionais (CNH Social & Seguro-Defeso)
uv run direitos-br passe-livre-pcd --renda-familiar 1621 --membros 1 --modal ferroviario --date 2026-10-15
uv run direitos-br isencao-veiculo-pcd --preco 140000 --financiamento --potencia-cv 116 --date 2027-01-15
uv run direitos-br cnh-social --idade 22 --renda-familiar 1200 --membros 3 --date 2026-10-15
uv run direitos-br seguro-defeso --rgp-meses 24 --meses-vendas 8 --duracao-meses 6 --date 2026-10-15

# Avaliar Direitos do Consumidor (CDC, ANAC, ANEEL, ANATEL, ANS & JEC)
uv run direitos-br consumidor params --date 2026-11-01
uv run direitos-br consumidor cdc --tipo-caso arrependimento --compra-fora-estabelecimento --dias-desde-recebimento 4 --valor-pago 1000 --valor-frete 50
uv run direitos-br consumidor anac --tipo-ocorrencia pretericao --tipo-voo domestico --cotacao-des 7.50 --date 2026-11-01
uv run direitos-br consumidor aneel --tipo-ocorrencia dano_eletrico_pid --dias-desde-dano 15 --refrigeracao --valor-dano 2800
uv run direitos-br consumidor anatel --tipo-ocorrencia contestacao_fatura --valor-contestado 180 --ja-pagou
uv run direitos-br consumidor ans --tipo-demanda prazo_atendimento --categoria consulta_especialidade --dias-espera 18

# Avaliar Saúde & Medicamentos no SUS (Farmácia Popular, RENAME & Falta no SUS)
uv run direitos-br saude params --date 2026-10-15
uv run direitos-br saude farmacia-popular --tipo medicamento_continuo --indicacao hipertensao --idade 58 --date 2026-10-15
uv run direitos-br saude farmacia-popular --tipo dignidade_menstrual --indicacao dignidade_menstrual --idade 17 --sem-receita --menstrua --cadunico --renda-total 1400 --membros 3 --estudante-publica --com-autorizacao --dias-autorizacao 10 --date 2026-10-15
uv run direitos-br saude rename --componente ceaf_especializado --grupo-ceaf grupo_1a --lme --dias-lme 15 --exames-pcdt --tcle --date 2026-10-15
uv run direitos-br saude falta-sus --situacao nao_incorporado_com_anvisa --componente nao_aplica --custo-anual 420000 --negativa --conitec-mora --sem-substituto --evidencia --laudo --incapacidade-financeira --date 2026-10-15

# Extra opcional de dados offline (ANVISA Genéricos + CNES Unidades SUS; nunca entra na wheel base nem no GitHub Pages)
pip install "direitos-br[saude-dados]"
uv run direitos-br data sync saude
uv run direitos-br data status saude --json
uv run direitos-br saude anvisa-genericos --consulta "losartana" --somente-genericos
uv run direitos-br saude cnes-unidades --uf CE --municipio FORTALEZA --tipo-servico ubs

# Simular direitos financeiros / bancários (Pix MED 2.0, rotativo 100%, consignado, superendividamento e SPC/Serasa)
uv run direitos-br financeiro params --date 2026-11-01
uv run direitos-br financeiro pix-med --tipo golpe_pix_vitima --dias-desde-evento 2 --valor-afetado 1500 --falha-seguranca-banco --date 2026-11-01
uv run direitos-br financeiro rotativo-consignado --modalidade rotativo_cartao --valor-divida-original 1000 --total-cobrado 2600 --date 2026-11-01
uv run direitos-br financeiro superendividamento --renda-liquida 2500 --parcelas-consumo 2100 --date 2026-11-01
uv run direitos-br financeiro negativacao --tipo divida_paga_nao_baixada --dias-uteis-apos-quitacao 8 --date 2026-11-01

# Avaliar direitos tributários cidadãos (IR Doença Grave, IRPF Anual e Cashback Reforma)
uv run direitos-br tributario params --date 2026-10-15
uv run direitos-br tributario ir-doenca-grave --condicao neoplasia_maligna --tipo-rendimento aposentadoria_inss_rpps --ir-retido-mensal 657.89 --meses-retroativos 36
uv run direitos-br tributario irpf-anual --rendimentos 96000 --previdencia-oficial 8500 --dependentes 1 --despesas-medicas 4200
uv run direitos-br tributario cashback --renda-familiar 1621 --membros 3 --energia 150 --agua 90 --gas 110 --date 2027-01-15

# Avaliar acesso à justiça (Gratuidade CPC/DPU/DPE/Juizados) e Pensão Alimentícia
uv run direitos-br justica params --date 2026-10-15
uv run direitos-br justica gratuidade --tipo-causa saude_sus_federal --valor-causa 45000 --renda-familiar 4000 --membros 3
uv run direitos-br justica pensao --cenario execucao_atraso --valor-parcela 800 --parcelas-atrasadas 4 --ganhos-liquidos 4000

# Simular Contratos Imobiliários (Inquilinato & Distrato) e Trabalho Complementar (Doméstico DAE & Adicionais CLT)
uv run direitos-br inquilinato --cenario rescisao_multa_proporcional --aluguel 2500 --prazo-meses 30 --meses-cumpridos 12 --date 2026-11-01
uv run direitos-br distrato-imovel --tipo incorporacao_com_afetacao --motivo desistencia_comprador --valor-pago 120000 --multa-pct 50 --date 2026-11-01
uv run direitos-br empregado-domestico --salario 1621 --dias-semana 5 --dependentes-sf 1 --date 2026-11-01
uv run direitos-br adicionais-clt --salario 3300 --he50 15 --horas-noturnas 21 --insalubridade medio_20 --periculosidade --date 2026-11-01

# Simular Ônibus Interestadual (ANTT), Trânsito/Multas/SNE (CTB) e Prioridades/Meia-Entrada
uv run direitos-br onibus-antt --cenario bagagem --tarifa 200 --peso-bagageiro 35 --ocorrencia-bagagem dano_parcial --data-referencia 2026-11-01
uv run direitos-br transito-ctb --gravidade media --sem-outras-12m --data-referencia 2026-11-01
uv run direitos-br prioridades-meia-entrada --idade 82 --doenca-grave --ingresso-inteira 120 --data-referencia 2026-11-01

# Avaliar outros perfis via arquivo JSON anônimo (ou stdin com --input -)
uv run direitos-br checkup --input familia.json --date 2026-10-15 --json
uv run direitos-br seguro-desemprego --input sd.json --date 2026-10-15 --json
uv run direitos-br abono-salarial --input abono.json --date 2026-10-15 --json
uv run direitos-br inss --input inss.json --date 2026-10-15 --json
uv run direitos-br pronaf --input pronaf.json --date 2026-10-15 --json
```

---

## Servidor MCP (SDK v2 / stdio)

O servidor utiliza `mcp.server.MCPServer` (`mcp>=2.0.0`) sobre transporte `stdio`.

### Ferramentas Expostas (55 ferramentas base somente leitura; 57 com catálogo `saude-dados`)

1. `checkup_direitos_familia` — check-up completo nos 11 programas sociais federais.
2. `calcular_bolsa_familia` — cálculo detalhado (BRC, BCO, BPI, BVF, Regra de Proteção e Retorno Garantido).
3. `simular_transicao_emprego_bolsa_familia` — simulação de ganho líquido na Regra de Proteção ao aceitar emprego formal e alertas de cruzamento de faixas em outros programas.
4. `auditar_bpc_loas` — auditoria de renda em trilha dupla (INSS administrativa vs. judicial) e elegibilidade ao Auxílio-Inclusão.
5. `verificar_tarifas_e_gas` — Tarifa Social de Energia / Desconto Social, Água Social e Gás do Povo.
6. `verificar_educacao_e_direitos_extras` — Pé-de-Meia, Farmácia Popular, ID Jovem, Carteira do Idoso e Isenção ENEM/Concursos.
7. `calcular_seguro_desemprego` — cálculo de parcelas, piso/faixas/teto (`clt_formal`, `domestico`, `resgatado`).
8. `verificar_abono_salarial_pis_pasep` — verificação de critérios e valor proporcional (1/12 avos com teto).
9. `simular_aposentadoria_inss` — simulação das 6 regras do RGPS (2026 e transição 2027) com estimativa de RMI.
10. `verificar_pronaf` — enquadramento geral e linhas compatíveis do Plano Safra 2026/2027.
11. `simular_minha_casa_minha_vida` — faixa urbana (1–4) ou rural (1–3), teto do imóvel, subsídio FGTS regional, isenção BF/BPC Faixa 1, juros nominais e parcelas SAC/Price.
12. `calcular_salario_liquido_irrf` — INSS progressivo, cota de Salário-Família (Portaria MPS/MF nº 13/2026), IRRF 2026 (Lei nº 15.270/2025 com isenção até R$ 5 mil e redução gradual até R$ 7.350), depósito FGTS (8%) e salário líquido CLT.
13. `simular_rescisao_clt` — simulação completa de TRCT por modalidade, aviso prévio proporcional (Lei nº 12.506/2011 e projeção OJ 82 TST), INSS/IRRF separados e multa/saque de FGTS.
14. `calcular_ferias_clt` — cálculo de férias proporcionais/integrais (+1/3), abono pecuniário isento (art. 143 CLT), adiantamento da 1ª parcela do 13º, INSS e IRRF 2026.
15. `calcular_decimo_terceiro` — cálculo da 1ª e 2ª parcelas do 13º salário com tributação exclusiva na fonte (INSS/IRRF Lei nº 15.270/2025) e depósito FGTS 8%.
16. `simular_mei` — cálculo do DAS-MEI mensal por atividade, limite proporcional (e transição 2027 LC nº 238/2026), regras de excesso 20% vs. desenquadramento e parcela isenta/tributável no IRPF.
17. `comparar_clt_pj` — comparador de ganho líquido anual CLT (salário, 13º, férias + 1/3, FGTS, benefícios) × PJ (Simples Nacional Anexo III/V por Fator R 28% ou MEI, pró-labore, INSS e IRRF).
18. `simular_auxilio_incapacidade` — cálculo do Auxílio por Incapacidade Temporária INSS (91% do salário de benefício com trava na média dos 12 últimos salários e rateio 15d empregador / INSS).
19. `simular_salario_maternidade` — cálculo do Salário-Maternidade (120d / 180d Empresa Cidadã / 14d aborto) com carência reduzida de 1 contribuição para MEI/CI pós-ADI 2.110.
20. `simular_pensao_morte` — cálculo da Pensão por Morte INSS pelas cotas da EC nº 103/2019 (50% + 10%/dependente ou 100% para PcD grave), piso de 1 SM e tabela de duração do cônjuge (Portaria ME nº 424/2020).
21. `avaliar_prouni_fies` — elegibilidade simultânea ao ProUni (100% até 1,5 SM / 50% até 3,0 SM / via professor) e FIES / FIES Social (CadÚnico <= 0,5 SM até 100% sem comprovação na CPSA).
22. `simular_pe_de_meia_licenciaturas` — simulação do Pé-de-Meia Licenciaturas CAPES/MEC (ENEM >= 650 presencial via Sisu/ProUni/FIES, R$ 1.050/mês = R$ 700 bolsa + R$ 350 poupança até 48m).
23. `simular_paa` — elegibilidade, tetos anuais, dupla participação CDS, emergência/Cozinhas Solidárias, `+30%` orgânico, dispensa coletiva indígena/tradicional e prioridades do PAA.
24. `avaliar_programa_acredita` — avaliação simultânea do Acredita no Primeiro Passo (CadÚnico, 100% FGO) e ProCred 360 (MEI/ME, 30%/50% mulher até R$ 150 mil, SELIC + 5% a.a.) com ressalva bancária.
25. `avaliar_move_brasil` — avaliação nas 3 modalidades do Move Brasil (Apps/Táxis, Entregadores 2 rodas e Caminhões/Ônibus BNDES) com tetos versionados por data, checklist e ressalva bancária.
26. `simular_reforma_casa_brasil` — enquadramento (regras de lançamento vs. Portaria MCID nº 499/2026), taxas, parcelas Price/SAC, teto 25% da renda, `idade + prazo <= 80`, liberação 90%/10% em 55 dias, FGHab e ressalvas operacionais Caixa/FGTS.
27. `simular_saque_aniversario_fgts` — tabela oficial de 7 faixas (Lei nº 8.036/1990), janela trimestral, impacto comparativo na demissão (40% / acordo 80%), retorno ao Saque-Rescisão (25º mês), bloqueio por antecipação e transição CCFGTS nº 1.130/2025.
28. `simular_passe_livre_pcd` — avaliação do Passe Livre Interestadual Digital PcD (Portarias Interministeriais nº 2 e nº 3/2026, `<= 1 SM` per capita via CadÚnico ou API INSS, vagas mínimas, 5 acompanhantes e portal ANTT).
29. `simular_isencao_veiculo_pcd` — simulação federal de isenção veicular PcD (IPI 2026 vs. LC nº 214/2025 em 2027 com teto R$ 200k e CBS/IBS até R$ 100k, STF ADIs 7779/7790 e IOF até 127 cv) com separação explícita de ICMS e IPVA estaduais.
30. `avaliar_cnh_social` — piso federal da CNH Social (Lei nº 15.153/2025, CadÚnico e exame toxicológico CTB art. 148-A § 10) com trava explícita para abertura de edital estadual no Detran/UF.
31. `avaliar_seguro_defeso` — Seguro-Defeso do pescador artesanal exclusivo (Lei nº 10.779/2003, gestão MTE via Lei nº 15.265/2025, teto 5 parcelas e CadÚnico sem teto de renda da Lei nº 15.399/2026) com alerta de calendário regional de piracema.
32. `avaliar_cdc_consumidor` — CDC (arrependimento art. 49 em 7d, vícios produto/serviço arts. 18/20/26/50 e cobrança indevida em dobro art. 42 + STJ Tema 929) com alçadas JEC (20/40 SM).
33. `avaliar_voo_anac` — Passageiro aéreo (Res. ANAC nº 400/2016 + Res. 813/819-2026, assistência material, preterição 250/500 DES, 24h/7d e bagagem 1.131/1.519 DES).
34. `avaliar_energia_aneel` — Energia elétrica (ANEEL REN 1.000/2021 + PRODIST: dano elétrico PID 1d útil/10d/15d/20d, interrupção 24h/48h, corte indevido 4h gratuito e religação).
35. `avaliar_telecom_anatel` — Telecomunicações (Novo RGC Anatel Res. 765/2023: contestação 3 anos/30d, cancelamento imediato/2d úteis, fidelidade proporcional 12m, interrupção e corte 15d).
36. `avaliar_plano_saude_ans` — Planos de saúde (ANS RN 566/2022 `0/3/7/10/14/21` dias úteis, RN 623/2024 `0/5/10/7` dias úteis, reembolso 30d e 5 requisitos cumulativos da STF ADI 7.265).
37. `avaliar_farmacia_popular` — Farmácia Popular (41 itens gratuitos em 12 indicações, validades 180d/365d, procuração p/ terceiro, fraldas 60+/PcD até 40/10d) e Dignidade Menstrual (10–49a, CadÚnico `<= R$ 218` ou estudante público `<= 1/2 SM`, isenção rua, 180d/40 abs.).
38. `avaliar_rename_sus` — Roteamento RENAME (CBAF UBS/REMUME + alternativa PFPB, CESAF, CEAF Grupos 1A/1B/2/3 com LME 90d/6m, Oncologia CACON/UNACON 30d/60d, Hospitalar e não incorporado CONITEC 180+90d).
39. `avaliar_falta_medicamento_sus` — Falta no SUS: Ouvidoria Disque 136 (30+30d), dossiê Defensoria Pública, tutela de urgência CPC art. 300, competência Federal/DPU (`>= 210 SM`/Tema 500/CEAF 1A) vs. Estadual/DPE (`< 210 SM`, ressarcimento 65%/80% onco / 0% <= 7 SM), 6 requisitos STF SV 61 e Juizados (`<= 60 SM`).
40. `avaliar_pix_med_banco` — Pix MED 2.0 (80d vítima e 80d recebedor / rastreamento multicamadas desde 26/10/2026 via Res. BCB nº 493/2025 e IN BCB nº 766/2026), Súmula 479 STJ (fortuito interno) e Pacote Essencial gratuito (Res. CMN nº 3.919/2010: 4 saques, 2 extratos, 2 transferências/mês + devolução em dobro CDC art. 42).
41. `avaliar_rotativo_consignado` — Teto de 100% no rotativo/parcelado do cartão (Lei nº 14.690/2023 & Res. CMN nº 5.112/2023, máx. 2x principal) e margens consignáveis INSS (45%: 35%+5%+5%, tetos 1,85%/2,46% a.m., 90d), BPC/LOAS (35%) e CLT Crédito do Trabalhador (40%, Lei nº 15.179/2025), além de desconto não autorizado.
42. `avaliar_superendividamento` — Superendividamento (Lei nº 14.181/2021 & Decreto nº 11.567/2023): mínimo existencial R$ 600,00 (com ressalva STF), inclusão de consignado (Rec. CNJ 125/2021), plano global em até 5 anos (180d carência) e intervalo bienal.
43. `avaliar_negativacao_spc_serasa` — Negativação indevida/prescrição SPC & Serasa (CDC art. 43 e Súmulas 323, 359, 385 e 548 STJ): baixa em 5 dias úteis pós-pagamento, notificação prévia obrigatória, limite de 5 anos e impacto de inscrição preexistente legítima.
44. `avaliar_ir_doenca_grave` — Isenção de IRPF por doença grave (Lei nº 7.713/1988 art. 6º XIV/XXI + fibrose cística art. 30 § 2º Lei 9.250/1995 em 18 condições): aposentadoria/pensão × ativa, Súmulas 598 e 627 STJ, restituição retroativa 60 meses/5 anos e JEF até 60 SM.
45. `avaliar_irpf_anual` — Comparativo IRPF Anual Simplificado (20% até R$ 17.640,00) × Completo (INSS, dependentes R$ 2.275,08, educação R$ 3.561,50, PGBL 12%, saúde e pensão), redutor anual da Lei nº 15.270/2025 (até R$ 60 mil / R$ 88,2 mil) e imposto mínimo de altas rendas acima de R$ 600 mil/ano.
46. `avaliar_cashback_reforma` — Cashback da Reforma Tributária CBS/IBS (LC nº 214/2025, LC nº 227/2026, Decreto nº 12.955/2026, Res. CGIBS nº 6/2026): CadÚnico `<= 0,5 SM`/capita + CPF regular, alíquotas diferenciadas por serviço e transição `2026-01` → `2026-10` → `2027-01`.
47. `avaliar_gratuidade_acesso` — Gratuidade de Justiça, DPU (Res. CSDPU nº 240/2025: `2 SM` / `0,5 SM` per capita geral e `5 SM` / `1 SM` per capita em saúde), DPE (`3 SM`), CLT (`40%` teto RGPS), CPC arts. 98–102 e roteamento JEC (`20/40 SM`) / JEF-JEFP (`60 SM`).
48. `avaliar_pensao_alimenticia` — Pensão Alimentícia (CPC arts. 523, 528, 529 § 3º e Súmulas 309, 358 e 621 STJ): execução pelo rito da prisão civil (3 parcelas + vincendas) × penhora, teto de desconto em folha `50%`, cálculo proporcional (`~30%`), reajuste e revisão/exoneração.
49. `avaliar_inquilinato` — Lei do Inquilinato (Lei nº 8.245/1991): multa proporcional ao prazo restante (art. 4º), isenção por transferência ou prazo indeterminado (art. 6º), garantia única e teto da caução 3 meses (arts. 37/38), ordinárias × extraordinárias/IPTU (arts. 22/23), denúncia vazia (arts. 46/47) e JEC.
50. `avaliar_distrato_imovel` — Distrato de imóvel na planta / lote (Lei nº 13.786/2018 & Lei nº 6.766/1979): arrependimento 7 dias no estande, atraso > 180d (art. 43-A: 100% em 60d ou 1% a.m.), retenção máxima (`25%` / `50%` afetação / `10%` loteamento), fruição e corretagem destacada.
51. `simular_empregado_domestico` — Empregado Doméstico & Guia DAE eSocial (LC nº 150/2015 & Lei nº 14.438/2022): distinção diarista (`<= 2d/sem`), guia DAE (`20%` patronal + INSS/IRRF 2026 - Salário-Família), VT (6%) e provisão mensal 13º + férias/1/3 + encargos.
52. `avaliar_adicionais_clt` — Adicionais CLT, DSR & Estabilidades: horas extras 50%/100%, noturno urbano (52m30s + 20%) e rural (25%), regra de não-cumulação entre insalubridade (10/20/40% SM) e periculosidade (30% salário-base, Tema 17 IRR TST), DSR (Súmula 172), FGTS 8% e estabilidades legais/CCT.
53. `avaliar_onibus_antt` — Ônibus interestadual (Res. ANTT nº 6.033/2023 & Lei nº 11.975/2009): gratuidade/50% (Idoso 60+, ID Jovem, Passe Livre PcD, criança até 5a), cancelamento 3h/5% (0% online 7d CDC), remarcação 12m (até 20%), atraso (>1h/>3h), bagagem 30+5 kg (excesso 0,5%/kg), 3.000/10.000 UMRP e JEC.
54. `avaliar_transito_ctb` — Trânsito & Multas (CTB Lei nº 9.503/1997, Leis nº 14.071/2020 & 14.229/2021): valores e multiplicadores (1x–60x), descontos 20% e 40% SNE (com alerta de renúncia), teto 40/30/20 pontos e 40 pts EAR (reciclagem 30–39), PPD, advertência obrigatória art. 267 e decadência NA (30d) / NP (180d/360d).
55. `avaliar_prioridades_meia_entrada` — Atendimento prioritário (Lei nº 10.048/2000 / 14.626/2023: superprioridade 80+, caput e doador de sangue 120d), meia-entrada 50% (cota 40% exceto 60+, com acompanhante PcD/TEA), tramitação prioritária (CPC art. 1.048 e Lei 9.784 art. 69-A), CDT 5%/2% e urbano 65+.
56. `consultar_genericos_anvisa` *(condicional — registrada quando o SQLite local `saude-dados` está sincronizado)* — busca offline em `DADOS_ABERTOS_MEDICAMENTOS` (ANVISA) por marca ou princípio ativo (`rapidfuzz` / `difflib`), retornando genéricos e similares equivalentes sob a Lei nº 9.787/1999.
57. `buscar_unidades_sus_cnes` *(condicional — registrada quando o SQLite local `saude-dados` está sincronizado)* — busca offline em estabelecimentos SUS/CNES (UBS, UPA, CAPS, Policlínica, Farmácia) por UF + município/IBGE ou grade grossa quantizada em `0,01°` (~1,1 km, Zero-PII).

### Recursos Expostos

- `direitos://parametros/vigente` (`application/json`) — parâmetros legais sociais/trabalhistas vigentes e índice das versões embarcadas (`2026-01`, `2026-10`, `2027-01`).
- `direitos://consumidor/parametros/vigente` (`application/json`) — parâmetros normativos de consumidor (`2026-01`, `2026-10`, `2027-01`) e transição ANAC de 26/10/2026.
- `direitos://saude/parametros/vigente` (`application/json`) — parâmetros normativos de saúde / SUS (`2026-01`, `2026-10`, `2027-01`, PFPB Anexo LXXVII/LXXVII-A, RENAME e patamares STF/Juizados).
- `direitos://financeiro/parametros/vigente` (`application/json`) — parâmetros normativos financeiros (`2026-01`, `2026-10` com MED 2.0 desde 26/10/2026, `2027-01`).
- `direitos://tributario/parametros/vigente` (`application/json`) — parâmetros normativos tributários (`2026-01`, `2026-10`, `2027-01` com IRPF Lei 15.270 e Cashback Reforma).
- `direitos://justica/parametros/vigente` (`application/json`) — parâmetros normativos de justiça gratuita (`2026-01`, `2026-10`, `2027-01`, DPU Res. 240/2025 e alçadas JEC/JEF).
- `direitos://saude/catalogo/status` (`application/json`, *condicional*) — metadados do snapshot SQLite ANVISA/CNES sincronizado localmente (tag, SHA-256, contagens e engine fuzzy).

### Filtragem por Domínio (Evitar Tool Bloat em Modelos Locais / Pequenos)

Por padrão (`--domains` omitido), o servidor MCP expõe **todos** os domínios registrados (`all`, `55` ferramentas base ou `57` com `saude-dados`). Para reduzir a janela de contexto em LLMs locais/menores, filtre explicitamente por domínio via CLI (`--domains`) ou variável `DIREITOS_BR_DOMAINS`:

```bash
# Listar domínios disponíveis e contagem de ferramentas
uv run direitos-br-mcp --list-domains

# Expor apenas Assistência Social, Mobilidade/Trânsito/Prioridades, Moradia, Educação, Campo, Crédito & PcD (23 tools)
uv run direitos-br-mcp --domains social

# Expor apenas Trabalho CLT, Doméstico DAE, Adicionais, FGTS, IRPF, MEI & Previdência INSS (15 tools)
uv run direitos-br-mcp --domains trabalho

# Expor apenas Direitos do Consumidor: CDC, ANAC, ANEEL, ANATEL & ANS (5 tools)
uv run direitos-br-mcp --domains consumidor

# Expor apenas Saúde & Medicamentos no SUS (3 base / 5 com catálogo SQLite sincronizado)
uv run direitos-br-mcp --domains saude

# Expor apenas Bancos, Pix MED 2.0, Rotativo/Consignado, Superendividamento & SPC/Serasa (4 tools)
uv run direitos-br-mcp --domains financeiro

# Expor apenas Impostos & Reforma Tributária: IR Doença Grave, IRPF Anual & Cashback (3 tools)
uv run direitos-br-mcp --domains tributario

# Expor apenas Acesso à Justiça & Pensão: Gratuidade CPC/DPU/DPE & Alimentos (2 tools)
uv run direitos-br-mcp --domains justica

# Ou via CLI principal (stdio ou http) / variável de ambiente
DIREITOS_BR_DOMAINS=tributario,justica uv run direitos-br serve --transport http
```

### Configuração em Clientes MCP (Claude Desktop / Cursor / Windsurf)

```json
{
  "mcpServers": {
    "direitos-br": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/vstiago/direitos-br", "direitos-br-mcp"]
    }
  }
}
```

> Dica: adicione `"--domains", "social"`, `"--domains", "trabalho"`, `"--domains", "consumidor"`, `"--domains", "saude"`, `"--domains", "financeiro"`, `"--domains", "tributario"` ou `"--domains", "justica"` em `"args"` se quiser carregar apenas um domínio no cliente MCP.

---

## Calculadora Web Zero-PII (GitHub Pages)

A pasta [`web/`](web/) publica uma calculadora estática em Vanilla HTML/CSS/ES Modules (`https://vstiago.github.io/direitos-br/`, com [`web/llms.txt`](web/llms.txt) para agentes) compilada diretamente das tabelas normativas TOML via [`scripts/export_web_params.py`](scripts/export_web_params.py):

- **100% no navegador**: todos os cálculos rodam em `web/engine.js`, `web/engines/consumidor.js`, `web/engines/saude.js`, `web/engines/financeiro.js`, `web/engines/tributario.js`, `web/engines/justica.js`, `web/engines/contratos_trabalho.js` e `web/engines/mobilidade_cidadania.js` com aritmética exata em `BigInt` (centavos e frações decimais sem ponto flutuante) — zero requisições de cálculo, alerta explícito contra golpes e zero coleta de CPF, CNS, NIS, matrícula imobiliária, guia DAE, CNH, AIT, bilhete, chaves Pix ou contas bancárias.
- **Experiência do Cidadão (`v0.25.0` · Zero-PII)**: triagem rápida por situação real em 6 blocos no topo do Hub, 46 cards (103 *presets* guiados) com 8 chips de filtro por área (`#hub-category-filters`, incluindo `tributario_justica`), reaproveitamento de dados comuns na sessão (`sessionStorage`, com botão *"Novo atendimento (limpar tudo)"*), compartilhamento 100% offline em `#fragmento` de URL + QR Code SVG puro (`web/qrcode.js`), dossiê A4 imprimível (`@media print`) e geração em 1 clique de rascunhos sem PII prontos para protocolo (CRAS/INSS, eSocial/MTE, QuintoAndar/Procon/JEC, ANTT 166 / Detran-JARI, Consumidor.gov.br, BCB RDR / CEJUSC, Ouvidoria SUS 136 e e-CAC/DPU/DPE).
- **Paridade automatizada**: `tests/test_web_parity.py`, `tests/test_consumidor_parity.py`, `tests/test_saude_parity.py`, `tests/test_financeiro_parity.py`, `tests/test_tributario_justica_parity.py`, `tests/test_contratos_trabalho_parity.py` e `tests/test_mobilidade_cidadania_parity.py` executam `node` contra `web/engine.js` e `web/engines/*.js`, verificando igualdade centavo-a-centavo com o motor Python em todas as versões normativas (`2026-01`, `2026-10`, `2027-01`).

---

## Servidor Remoto no Google Cloud Run (MCP Streamable HTTP + API REST)

Para disponibilizar o servidor na internet com HTTPS automático e escala a zero (até 2 milhões de requisições/mês gratuitos no Cloud Run):

- **Endpoint MCP remoto (Streamable HTTP, stateless)**: `POST /mcp` (todos os domínios ativos; padrão `all`) e endpoints escopados por domínio `POST /mcp/social`, `POST /mcp/trabalho`, `POST /mcp/consumidor`, `POST /mcp/saude`, `POST /mcp/financeiro`, `POST /mcp/tributario` e `POST /mcp/justica`
- **Endpoints REST zero-PII (63 rotas OpenAPI 3.1)**:
  - `GET /health`
  - `GET /openapi.json` (OpenAPI 3.1 auto-gerado dos modelos Pydantic v2)
  - `GET /docs` (Documentação interativa Zero-CDN)
  - `GET /api/v1/params?data_referencia=YYYY-MM-DD`
  - `POST /api/v1/checkup`
  - `POST /api/v1/bolsa-familia`
  - `POST /api/v1/bpc-loas`
  - `POST /api/v1/simular-emprego-bf`
  - `POST /api/v1/seguro-desemprego`
  - `POST /api/v1/abono-salarial`
  - `POST /api/v1/inss-aposentadoria`
  - `POST /api/v1/pronaf`
  - `POST /api/v1/mcmv`
  - `POST /api/v1/reforma-casa-brasil`
  - `POST /api/v1/inquilinato`
  - `POST /api/v1/distrato-imovel`
  - `POST /api/v1/salario-liquido`
  - `POST /api/v1/rescisao-clt`
  - `POST /api/v1/fgts-saque-aniversario`
  - `POST /api/v1/ferias`
  - `POST /api/v1/decimo-terceiro`
  - `POST /api/v1/empregado-domestico`
  - `POST /api/v1/adicionais-clt`
  - `POST /api/v1/mei`
  - `POST /api/v1/clt-vs-pj`
  - `POST /api/v1/inss-incapacidade`
  - `POST /api/v1/inss-maternidade`
  - `POST /api/v1/inss-pensao-morte`
  - `POST /api/v1/prouni-fies`
  - `POST /api/v1/pe-de-meia-licenciaturas`
  - `POST /api/v1/paa`
  - `POST /api/v1/acredita`
  - `POST /api/v1/move-brasil`
  - `POST /api/v1/passe-livre-pcd`
  - `POST /api/v1/isencao-veiculo-pcd`
  - `POST /api/v1/cnh-social`
  - `POST /api/v1/seguro-defeso`
  - `POST /api/v1/onibus-antt`
  - `POST /api/v1/transito-ctb`
  - `POST /api/v1/prioridades-meia-entrada`
  - `GET /api/v1/consumidor/params?data_referencia=YYYY-MM-DD`
  - `POST /api/v1/consumidor/cdc`
  - `POST /api/v1/consumidor/anac`
  - `POST /api/v1/consumidor/aneel`
  - `POST /api/v1/consumidor/anatel`
  - `POST /api/v1/consumidor/ans`
  - `GET /api/v1/saude/params?data_referencia=YYYY-MM-DD`
  - `POST /api/v1/saude/farmacia-popular`
  - `POST /api/v1/saude/rename`
  - `POST /api/v1/saude/falta-sus`
  - `GET /api/v1/saude/catalogo/status` *(self-hosted; retorna `503` se catálogo não sincronizado)*
  - `POST /api/v1/saude/anvisa/genericos` *(self-hosted; retorna `503` se catálogo não sincronizado)*
  - `POST /api/v1/saude/cnes/unidades` *(self-hosted; retorna `503` se catálogo não sincronizado)*
  - `GET /api/v1/financeiro/params?data_referencia=YYYY-MM-DD`
  - `POST /api/v1/financeiro/pix-med`
  - `POST /api/v1/financeiro/rotativo-consignado`
  - `POST /api/v1/financeiro/superendividamento`
  - `POST /api/v1/financeiro/negativacao`
  - `GET /api/v1/tributario/params?data_referencia=YYYY-MM-DD`
  - `POST /api/v1/tributario/ir-doenca-grave`
  - `POST /api/v1/tributario/irpf-anual`
  - `POST /api/v1/tributario/cashback`
  - `GET /api/v1/justica/params?data_referencia=YYYY-MM-DD`
  - `POST /api/v1/justica/gratuidade`
  - `POST /api/v1/justica/pensao`
- **Webhooks de Mensageria Zero-PII**:
  - `POST /webhooks/telegram` (valida `X-Telegram-Bot-Api-Secret-Token`)
  - `GET` / `POST /webhooks/whatsapp` (handshake `hub.verify_token` + assinatura HMAC-SHA256 `X-Hub-Signature-256`)
- **Calculadora Web estática**: `GET /`

```bash
# Executar servidor HTTP localmente (MCP + REST + Web UI)
uv run direitos-br serve --transport http --host 0.0.0.0 --port 8080

# Construir e testar container Docker localmente (padrão enxuto 256Mi sem SQLite)
docker build -t direitos-br .
docker run --rm -p 8080:8080 -e PORT=8080 direitos-br

# Opt-in: embutir catálogo ANVISA + CNES (saude-dados) no Docker / Cloud Run (512Mi)
docker build --build-arg INSTALL_SAUDE_DADOS=1 -t direitos-br-saude .
ENABLE_SAUDE_CATALOG=1 ./deploy/cloudrun-deploy.sh direitos-br southamerica-east1

# Implantar versão padrão enxuta (256Mi, escala a zero) em 1 comando no Google Cloud Run
./deploy/cloudrun-deploy.sh direitos-br southamerica-east1
```

Também há o workflow automatizado [`.github/workflows/cloudrun.yml`](.github/workflows/cloudrun.yml) via Workload Identity Federation (`workflow_dispatch` + `tags v*` + cron mensal, com variável opt-in `CLOUDRUN_ENABLE_SAUDE_CATALOG=true` para embutir o snapshot `data-saude-YYYY-MM` em `512Mi`).

---

## Catálogo Opcional `saude-dados` & ETL Mensal Isolado (`etl/saude/`)

Os catálogos oficiais de medicamentos registrados da ANVISA (`DADOS_ABERTOS_MEDICAMENTOS.csv`) e estabelecimentos SUS do CNES (`cnes_estabelecimentos_csv.zip`) são compilados fora do pacote PyPI (`etl/saude/`, ver [etl/saude/README.md](etl/saude/README.md)) pelo workflow mensal [`.github/workflows/etl-saude-monthly.yml`](.github/workflows/etl-saude-monthly.yml) em releases `data-saude-YYYY-MM` (`saude.sqlite.gz` + `manifest.json` SHA-256):

- A *wheel* base (`direitos-br`), o CI de regras puras e a página estática no GitHub Pages **nunca** embarcam SQLite pesado nem dependem de rede governamental.
- Em ambiente local ou HTTP *self-hosted*, instale `pip install "direitos-br[saude-dados]"` (`platformdirs` + `rapidfuzz`) e execute `uv run direitos-br data sync saude` para ativar `anvisa-genericos`, `cnes-unidades`, `consultar_genericos_anvisa`, `buscar_unidades_sus_cnes` e `/api/v1/saude/{anvisa/genericos,cnes/unidades}`.

---

## Bots Zero-PII (Telegram 100% Gratuito & WhatsApp Cloud API)

O módulo [`direitos_br.bot`](src/direitos_br/bot/) usa uma única máquina de estados (`ChatEngine`) totalmente livre de PII:
- Identificadores (`chat_id` ou `wa_id`) são transformados em hashes **HMAC-SHA256 com chave aleatória efêmera em memória** (zerada ao reiniciar).
- Cada sessão expira automaticamente após **15 minutos** de inatividade (limite máximo de 5.000 sessões na RAM, zero banco de dados).
- Mensagens contendo possível **CPF, NIS/PIS/telefone (11 dígitos), e-mail ou frases como `"meu cpf"`** são descartadas antes mesmo de atualizar a sessão.

### Telegram Bot (Custo Zero, Polling Local ou Webhook Cloud Run)

1. Crie um bot em `@BotFather` (`/newbot`) e copie `TELEGRAM_BOT_TOKEN`.
2. **Modo local/VM (zero domínio HTTPS necessário):**
   ```bash
   export TELEGRAM_BOT_TOKEN="seu-token"
   uv run direitos-br telegram poll
   ```
3. **Modo Webhook (Cloud Run):**
   ```bash
   # Defina TELEGRAM_BOT_TOKEN e TELEGRAM_WEBHOOK_SECRET no serviço Cloud Run e registre:
   uv run direitos-br telegram set-webhook --url "https://<SEU-CLOUD-RUN>/webhooks/telegram"
   ```

### WhatsApp Business Cloud API (Pronto em Código / Webhook Opcional)

Os endpoints `GET/POST /webhooks/whatsapp` e `WhatsAppCloudClient` já estão implementados com validação criptográfica `X-Hub-Signature-256` (`sha256=` HMAC-SHA256 sobre o corpo bruto) e adaptação automática para Reply Buttons (`<= 3` opções) ou Interactive List (`> 3` opções). Caso decida ativar futuramente na Meta for Developers, configure no ambiente:
- `WHATSAPP_ACCESS_TOKEN`
- `WHATSAPP_PHONE_NUMBER_ID`
- `WHATSAPP_VERIFY_TOKEN`
- `WHATSAPP_APP_SECRET`

Enquanto não configurados, os endpoints `/webhooks/*` retornam `503 Service Unavailable` com segurança.

---

## Desenvolvimento e Testes

```bash
uv run python scripts/export_web_params.py --check
uv run ruff check .
uv run ruff format --check .
uv run mypy --strict src tests scripts etl
uv run pytest -v
```

---

## Aviso Legal

Este projeto tem caráter exclusivamente informativo e educacional de **civic tech**, traduzindo critérios públicos federais em regras determinísticas auditáveis. Os resultados **não substituem** a análise oficial dos órgãos gestores (CRAS, MDS, INSS, MTE, MEC, instituições financeiras, distribuidoras) nem constituem aconselhamento ou parecer jurídico.

Licença: [MIT](LICENSE).

<!-- mcp-name: io.github.vstiago/direitos-br -->

