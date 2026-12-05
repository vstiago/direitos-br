# direitos-br

> **Deterministic, zero-PII Brazilian federal citizen-benefits rule engine, CLI, and MCP server (Official Python SDK v2).**
> Built so cheap/local AI agents and community assistants can evaluate Brazilian social rights locally, accurately, and at zero runtime cost—without ever collecting CPF, NIS, names, or addresses.

Motor determinístico em Python 3.12 (`Decimal` exato + tabelas normativas versionadas em TOML), CLI (`click`) e servidor **Model Context Protocol (MCP)** (`mcp>=2.0.0`, `MCPServer`) para auditoria e simulação de **11 programas e direitos sociais federais do Brasil** com parâmetros vigentes de **2026** (`2026-01` e `2026-10`).

---

## Princípios de Arquitetura

1. **Zero-PII por construção (`extra="forbid"`)**: os modelos de entrada (`HouseholdProfile` e `PersonProfile`) aceitam apenas idades, valores numéricos (`Decimal`) e flags booleanas. Chaves como `cpf`, `nis`, `nome`, `name`, `endereco`, `address`, `rg`, `telefone` ou `email` e quaisquer campos extras desconhecidos são rejeitados antes do cálculo.
2. **Aritmética exata em `Decimal`**: zero `float` em valores monetários ou limites per capita (`renda_total <= limite_per_capita * membros`).
3. **Versionamento normativo por data (`TOML`)**: seleção automática da tabela vigente conforme `data_referencia` (`2026-01.toml` a partir de `2026-01-01`; `2026-10.toml` a partir de `2026-10-01`).
4. **100% offline e somente leitura**: ferramentas MCP marcadas com `read_only_hint=True` e `open_world_hint=False`, sem chamadas de rede em tempo de execução.

---

## Cobertura Normativa Verificada (2026)

| Programa / Direito | Base Legal Principal | Regra / Valor 2026 |
| --- | --- | --- |
| **Salário Mínimo 2026** | Decreto nº 12.797/2025 | **R$ 1.621,00** (`1/4 SM = R$ 405,25`, `1/2 SM = R$ 810,50`, `2 SM = R$ 3.242,00`, `3 SM = R$ 4.863,00`) |
| **Bolsa Família** | Lei nº 14.601/2023; Decreto nº 13.120/2026; Portaria MDS nº 1.191/2026 | Entrada até **R$ 218,00/capita**. Pré-out/2026 (`2026-01`): BRC **R$ 142**, piso **R$ 600**, BPI **R$ 150**, BVF **R$ 50**. Pós-out/2026 (`2026-10`): BRC **R$ 164**, piso **R$ 691**, BPI **R$ 173**, BVF **R$ 58**. |
| **Regra de Proteção & Retorno Garantido** | Lei nº 14.601/2023; Portaria MDS nº 1.191/2026 | Coorte atual (`post_2025_07`): até **R$ 706,00/capita** por **18 meses** (50%). Legada (`pre_2025_07`): até **R$ 759,00** por **24 meses**. Retorno Garantido: **36 meses**. Inclui simulador de emprego formal (`simulate_bolsa_familia_job_transition`). |
| **BPC / LOAS** | Lei nº 8.742/1993; Lei nº 15.077/2024; Decreto nº 12.534/2025 | **1 SM (R$ 1.621,00)**, 12x/ano. Auditoria em **trilha dupla**: INSS administrativa (`<= 1/4 SM`, inclui Bolsa Família, exclui outro BPC/aposentadoria 1 SM art. 20 §14, aprendiz/estágio §9º e Auxílio-Inclusão) vs. judicial (exclui Bolsa Família + deduz gastos médicos contínuos -> `potentially_eligible_judicial`). |
| **Auxílio-Inclusão** | Lei nº 14.176/2021 | **1/2 SM (R$ 810,50/mês)** para titular de BPC PcD que ingressa em trabalho formal com salário `<= 2 SM (R$ 3.242,00)`. |
| **Tarifa Social de Energia + Desconto Social (Luz do Povo)** | Lei nº 15.235/2025 | **Faixa 1 (TSEE):** 100% gratuita até **80 kWh/mês** (CadÚnico `<= 1/2 SM`, BPC, indígena/quilombola ou `<= 3 SM` familiar com aparelho médico elétrico). **Faixa 2 (Desconto Social):** isenção de CDE até **120 kWh/mês** (CadÚnico `> 1/2 SM` e `<= 1 SM`). |
| **Tarifa Social de Água e Esgoto** | Lei nº 14.898/2024 | **50% de desconto** até **15 m³/mês** (CadÚnico `<= 1/2 SM` ou BPC). |
| **Programa Gás do Povo** | Lei nº 15.348/2026; Decreto nº 12.649/2025; Portaria MDS nº 1.124/2025 | CadÚnico atualizado `<= 24m`, renda `<= 1/2 SM/capita`, CPF regular, mínimo 2 membros: **4 recargas/ano** (2-3 pessoas) ou **6 recargas/ano** (4+ pessoas). |
| **Pé-de-Meia** | Lei nº 14.818/2024; Portaria MEC nº 169/2026 | CadÚnico `<= 1/2 SM/capita`. **Regular (14-24 anos):** R$ 200 matrícula + 9x R$ 200 + R$ 1.000 conclusão + R$ 200 ENEM (3º ano). **EJA (19-24 anos):** R$ 200 matrícula + 4x R$ 225/semestre + R$ 1.000 conclusão + R$ 200 ENEM. |
| **Farmácia Popular & Dignidade Menstrual** | Decreto nº 5.090/2004; Portarias GM/MS | **41 itens gratuitos** universais (CPF + receita SUS/particular), fraldas geriátricas (60+/PcD) e absorventes gratuitos (10-49 anos em situação de rua, CadÚnico `<= R$ 218/capita` ou estudante EM público `<= 1/2 SM/capita`). |
| **ID Jovem / Carteira do Idoso / Isenção Concursos & ENEM** | Lei nº 12.852/2013; Lei nº 10.741/2003; Lei nº 13.656/2018 | **ID Jovem:** 15-29 anos, renda familiar total `<= 2 SM`. **Carteira do Idoso:** 60+, renda individual `<= 2 SM`. **Isenção Concursos/ENEM:** CadÚnico `<= 1/2 SM` ou doador de medula óssea (REDOME). |

---

## Instalação e Uso (CLI)

```bash
# Clonar e sincronizar com uv
git clone https://github.com/vstiago/direitos-br.git
cd direitos-br
uv sync

# Listar tabelas normativas disponíveis
uv run direitos-br params --list

# Ver parâmetros vigentes em uma data específica
uv run direitos-br params --date 2026-10-01

# Executar cenários demonstrativos anônimos
uv run direitos-br demo --date 2026-10-01

# Avaliar um arquivo JSON anônimo (ou via stdin com --input -)
uv run direitos-br checkup --input familia.json --date 2026-10-01 --json
```

Exemplo mínimo de `familia.json` (zero-PII):

```json
{
  "membros": [
    {"idade": 31, "renda_mensal": "400.00", "pessoa_que_menstrua": true},
    {
      "idade": 17,
      "estudante_ensino_medio_publico": true,
      "modalidade_ensino_medio": "regular",
      "ano_ensino_medio": 3
    },
    {"idade": 4}
  ],
  "cadunico_inscrito": true,
  "cadunico_meses_desde_atualizacao": 6
}
```

---

## Servidor MCP (SDK v2 / stdio)

O servidor utiliza `mcp.server.MCPServer` (`mcp>=2.0.0`) sobre transporte `stdio`.

### Ferramentas Expostas (6 ferramentas somente leitura)

1. `checkup_direitos_familia` — check-up completo nos 11 programas sociais federais.
2. `calcular_bolsa_familia` — cálculo detalhado (BRC, BCO, BPI, BVF, Regra de Proteção e Retorno Garantido).
3. `simular_transicao_emprego_bolsa_familia` — simulação de ganho líquido na Regra de Proteção ao aceitar emprego formal e alertas de cruzamento de faixas em outros programas.
4. `auditar_bpc_loas` — auditoria de renda em trilha dupla (INSS administrativa vs. judicial) e elegibilidade ao Auxílio-Inclusão.
5. `verificar_tarifas_e_gas` — Tarifa Social de Energia / Desconto Social, Água Social e Gás do Povo.
6. `verificar_educacao_e_direitos_extras` — Pé-de-Meia, Farmácia Popular, ID Jovem, Carteira do Idoso e Isenção ENEM/Concursos.

### Recurso Exposto

- `direitos://parametros/vigente` (`application/json`) — parâmetros legais vigentes e lista de versões embarcadas.

### Configuração em Clientes MCP (Claude Desktop / Cursor / Windsurf)

```json
{
  "mcpServers": {
    "direitos-br": {
      "command": "uv",
      "args": ["run", "--directory", "/caminho/para/direitos-br", "direitos-br-mcp"]
    }
  }
}
```

Ou via `uvx` diretamente do GitHub:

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

---

## Desenvolvimento e Testes

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy --strict src tests
uv run pytest -v
```

---

## Aviso Legal

Este projeto tem caráter exclusivamente informativo e educacional de **civic tech**, traduzindo critérios públicos federais em regras determinísticas auditáveis. Os resultados **não substituem** a análise oficial dos órgãos gestores (CRAS, MDS, INSS, MEC, distribuidoras de energia/saneamento) nem constituem aconselhamento ou parecer jurídico.

Licença: [MIT](LICENSE).
