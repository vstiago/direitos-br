"""Registradores de ferramentas MCP (SDK v2) para o domínio `financeiro`."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import ValidationError

from direitos_br.core.registry import DomainSpec
from direitos_br.domains.financeiro.engine import (
    run_negativacao_spc_serasa,
    run_pix_med_banco,
    run_rotativo_consignado,
    run_superendividamento,
)
from direitos_br.domains.financeiro.models import (
    NegativacaoInput,
    PixMedBancoInput,
    RotativoConsignadoInput,
    SuperendividamentoInput,
)
from direitos_br.domains.financeiro.params import (
    list_financeiro_parameter_versions,
    load_financeiro_params,
)

READ_ONLY_ANNOTATIONS = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)

FINANCEIRO_TOOL_NAMES: tuple[str, ...] = (
    "avaliar_pix_med_banco",
    "avaliar_rotativo_consignado",
    "avaliar_superendividamento",
    "avaliar_negativacao_spc_serasa",
)


def _parse_reference_date(data_referencia: str | None) -> date | None:
    if data_referencia is None:
        return None
    try:
        return date.fromisoformat(data_referencia)
    except ValueError as exc:
        raise ToolError(
            f"Data de referência inválida: '{data_referencia}'. Use o formato ISO YYYY-MM-DD."
        ) from exc


def register_financeiro_tools(server: MCPServer) -> int:
    """Registra as 4 ferramentas MCP e o recurso normativo do domínio `financeiro`."""

    @server.tool(
        title="Avaliar Pix MED 2.0, Fraude Bancária e Pacote Essencial",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_pix_med_banco(
        perfil: PixMedBancoInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia Pix MED 2.0 (80d), contestação, Súmula 479 STJ e Res. CMN 3.919."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_pix_med_banco(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
        title="Avaliar Teto do Rotativo (100%) e Margem Consignável",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_rotativo_consignado(
        perfil: RotativoConsignadoInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia limite de 100% do rotativo (Lei 14.690/2023) e margem INSS/BPC/CLT."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_rotativo_consignado(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
        title="Avaliar Superendividamento e Mínimo Existencial",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_superendividamento(
        perfil: SuperendividamentoInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia repactuação global em bloco (Lei nº 14.181/2021) e mínimo existencial."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_superendividamento(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
        title="Avaliar Negativação Indevida e Prescrição (SPC/Serasa)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_negativacao_spc_serasa(
        perfil: NegativacaoInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia baixa em 5 dias úteis, 5 anos e notificação (Súmulas 323/359/385/548 STJ)."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_negativacao_spc_serasa(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.resource(
        "direitos://financeiro/parametros/vigente",
        name="parametros_financeiro_vigentes",
        title="Parâmetros Legais do Domínio Financeiro (direitos-br)",
        description=(
            "Prazos do Pix MED 2.0, Serviços Essenciais CMN 3.919, teto do rotativo 100%, "
            "margens consignáveis INSS/BPC/CLT, superendividamento e negativação em JSON."
        ),
        mime_type="application/json",
    )
    def get_financeiro_parametros_vigentes() -> str:
        """Retorna parâmetros do domínio financeiro e índice de versões normativas."""
        active = load_financeiro_params()
        payload = {
            "vigente": active.model_dump(mode="json"),
            "versoes_disponiveis": [
                v.model_dump(mode="json") for v in list_financeiro_parameter_versions()
            ],
        }
        return json.dumps(payload, ensure_ascii=False, indent=2)

    return len(FINANCEIRO_TOOL_NAMES)


FINANCEIRO_DOMAIN_SPEC = DomainSpec(
    name="financeiro",
    title="Bancos, Dívidas & Golpes (Pix MED, Rotativo, Consignado, Superendividamento e SPC)",
    description=(
        "Pix MED 2.0 (80d) e Pacote Essencial CMN 3.919, teto de 100% do rotativo, margem "
        "consignável INSS/BPC/CLT, Superendividamento (Lei 14.181/2021) e SPC/Serasa."
    ),
    tool_names=FINANCEIRO_TOOL_NAMES,
    register_mcp=register_financeiro_tools,
)


__all__ = [
    "FINANCEIRO_DOMAIN_SPEC",
    "FINANCEIRO_TOOL_NAMES",
    "register_financeiro_tools",
]
