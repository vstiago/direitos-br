# ADR: Descontinuação de `direitos_br.domains.saude` em favor de `saude-br`

- **Status:** Aceito (Fase 3 — Wave 3A)
- **Data:** 2026-12-28
- **Sucessor oficial:** [`vstiago/saude-br`](https://github.com/vstiago/saude-br) (`uvx saude-br mcp` | https://vstiago.github.io/saude-br/)
- **Referências:** `vstiago/direitos-br#75`, `vstiago/vstiago.github.io#26`

## Contexto

O pacote dedicado `saude-br` está publicado no PyPI e no GitHub Pages com cobertura ampla e especializada de medicamentos (ANVISA/CMED/RENAME/Farmácia Popular), rede SUS (CNES), planos de saúde (ANS), vacinação (PNI 2026) e direitos do paciente. Manter o domínio `src/direitos_br/domains/saude/` e o ETL `etl/saude/` duplicados em `direitos-br` aumenta custo de manutenção normativa e confunde usuários/agentes MCP.

## Decisão

Adotar uma janela de descontinuação não disruptiva de **1 ciclo de minor release**:

1. **Release atual (aviso — não disruptivo):**
   - `DeprecationWarning` em `run_farmacia_popular`, `run_rename_componente`, `run_falta_sus`, `query_anvisa_genericos`, `query_cnes_unidades` e `sync_saude_catalog`.
   - Aviso conciso em `stderr` no grupo CLI `direitos-br saude` (mantendo `--json` em `stdout` 100% puro).
   - Nota `[Descontinuado: use saude-br / uvx saude-br mcp]` em `SAUDE_DOMAIN_SPEC.description` e nas docstrings das tools MCP de Saúde.
   - Cabeçalhos RFC 8594 (`Deprecation: true` e `Link: <https://vstiago.github.io/saude-br/>; rel="successor-version"`) em todas as respostas `/api/v1/saude/*`.
   - Banner discreto de migração nos 3 painéis web de Saúde (`farmacia_popular`, `rename`, `falta_sus`) sem `target="_blank"`.
2. **Próximo minor release (remoção do código duplicado):**
   - Remover `src/direitos_br/domains/saude/` e `etl/saude/`.
   - Preservar as URLs web de SEO (`/farmacia-popular/`, `/rename/`, `/falta-sus/`) como páginas de triagem/cross-link apontando diretamente para o `saude-br`.
   - Avaliar separadamente qualquer atualização de escopo em `docs/WBS.md` e `README.md`.

## Consequências

- Zero quebra de contratos Python, CLI, MCP, HTTP ou web durante o ciclo de aviso.
- Usuários, scripts e agentes recebem sinalização padronizada (Python `warnings`, `stderr`, MCP descriptions, RFC 8594 e UI web) para migrar ao `saude-br`.
