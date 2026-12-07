"""Servidor MCP (Official SDK v2 MCPServer) com filtragem modular por domínio."""

from __future__ import annotations

import argparse
import logging
import os
from collections.abc import Sequence

from mcp.server import MCPServer

from direitos_br.domains import DOMAIN_REGISTRY
from direitos_br.domains.saude.catalog import is_saude_catalog_available
from direitos_br.domains.social import (
    READ_ONLY_ANNOTATIONS as READ_ONLY_ANNOTATIONS,
)
from direitos_br.domains.social import (
    register_shared_params_resource,
)

logger = logging.getLogger(__name__)

_DEFAULT_DESCRIPTION = (
    "Motor determinístico, offline e zero-PII de elegibilidade para direitos sociais, "
    "trabalhistas, previdenciários, educacionais, habitacionais, PcD, crédito, consumidor, "
    "financeiros/bancários, saúde/SUS, tributários, acesso à justiça, mobilidade e trânsito no "
    "Brasil (Bolsa Família, BPC/LOAS, CLT/Adicionais/Doméstico DAE, FGTS, INSS, MEI, "
    "MCMV/Inquilinato/Distrato, ProUni/FIES, PRONAF, PAA, Acredita, Move Brasil, PcD, "
    "Ônibus ANTT, Trânsito CTB/CNH, Prioridades/Meia-Entrada, Consumidor CDC..ANS, Pix MED/Bancos, "
    "Saúde, IR Doença Grave/IRPF/Cashback e DPU/DPE/Pensão)."
)

_DEFAULT_INSTRUCTIONS = (
    "Use apenas campos anônimos (idades, rendas/valores numéricos, prazos e flags booleanas). "
    "NUNCA envie CPF, NIS, PIS/PASEP, NIT, nome, RG, endereço, CNS, prontuário, CID, número de "
    "LME/receita, reserva/PNR, UC, protocolo, carteirinha, placa/renavam/cnh/ait, bilhete_onibus, "
    "numero_cie/ciptea, chave_pix, conta_bancaria, cartao_credito, cvv, e2e_id, "
    "numero_recibo_irpf, oab, numero_autos, matricula_imovel ou esocial_codigo — pedidos com PII "
    "serão rejeitados. Use `data_referencia` (YYYY-MM-DD) para simular datas em 2026-01, "
    "2026-10 ou o scaffold provisório 2027-01."
)


def resolve_domains(domains: Sequence[str] | str | None = None) -> tuple[str, ...]:
    """Resolve os domínios ativos (usa `DIREITOS_BR_DOMAINS` e padrão `all` se omitido)."""
    effective = domains if domains is not None else os.environ.get("DIREITOS_BR_DOMAINS")
    return DOMAIN_REGISTRY.resolve(effective)


def create_mcp_server(domains: Sequence[str] | str | None = None) -> MCPServer:
    """Cria uma instância `MCPServer` contendo apenas os domínios selecionados."""
    selected = resolve_domains(domains)
    all_domains = DOMAIN_REGISTRY.names()

    if selected == all_domains:
        title = "Direitos Sociais, Consumidor, Financeiro, Saúde, Tributário e Justiça (2026/2027)"
        description = _DEFAULT_DESCRIPTION
    else:
        domain_labels = ", ".join(selected)
        domain_summaries = "; ".join(f"{dom}: {DOMAIN_REGISTRY.get(dom).title}" for dom in selected)
        title = f"Direitos Brasil ({domain_labels})"
        description = (
            f"Servidor MCP zero-PII de direitos no Brasil escopado para [{domain_labels}] "
            f"({domain_summaries})."
        )

    server = MCPServer(
        name="direitos-br",
        title=title,
        description=description,
        instructions=_DEFAULT_INSTRUCTIONS,
        version="0.23.0",
    )

    for dom in selected:
        DOMAIN_REGISTRY.get(dom).register_mcp(server)

    register_shared_params_resource(server)
    return server


mcp = create_mcp_server(domains="all")


def run_stdio(domains: Sequence[str] | str | None = None) -> None:
    """Inicia o servidor MCP no transporte stdio (sem escrita em stdout fora do JSON-RPC)."""
    logging.basicConfig(level=logging.WARNING)
    server = create_mcp_server(domains=domains)
    server.run(transport="stdio")


def run_stdio_cli(argv: Sequence[str] | None = None) -> None:
    """Ponto de entrada `direitos-br-mcp` com suporte a `--domains` e `--list-domains`."""
    available = ", ".join(DOMAIN_REGISTRY.names())
    parser = argparse.ArgumentParser(
        prog="direitos-br-mcp",
        description="Servidor MCP stdio zero-PII de direitos brasileiros com filtro por domínio.",
    )
    parser.add_argument(
        "--domains",
        default=None,
        help=(
            "Lista separada por vírgulas dos domínios MCP a expor "
            f"(ex.: 'social,trabalho' ou 'all'). Disponíveis: all, {available}. "
            "Pode também ser definido via DIREITOS_BR_DOMAINS. Padrão: all."
        ),
    )
    parser.add_argument(
        "--list-domains",
        action="store_true",
        help="Lista os domínios disponíveis e sai sem iniciar o transporte stdio.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.list_domains:
        catalog_ready = is_saude_catalog_available()
        for spec in DOMAIN_REGISTRY.specs():
            if spec.name == "saude" and catalog_ready:
                print(
                    f"{spec.name} ({len(spec.tool_names)} tools + 2 catálogo offline "
                    f"ANVISA/CNES): {spec.title}"
                )
            else:
                print(f"{spec.name} ({len(spec.tool_names)} tools): {spec.title}")
        return

    try:
        selected = resolve_domains(args.domains)
    except ValueError as exc:
        parser.error(str(exc))

    run_stdio(domains=selected)


if __name__ == "__main__":
    run_stdio_cli()


__all__ = [
    "READ_ONLY_ANNOTATIONS",
    "create_mcp_server",
    "mcp",
    "resolve_domains",
    "run_stdio",
    "run_stdio_cli",
]
