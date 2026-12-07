"""Registradores de ferramentas MCP (SDK v2) para o domínio `tributario`."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import ValidationError

from direitos_br.core.registry import DomainSpec
from direitos_br.domains.tributario.engine import (
    run_cashback_reforma,
    run_ir_doenca_grave,
    run_irpf_anual,
)
from direitos_br.domains.tributario.models import (
    CashbackReformaInput,
    IrDoencaGraveInput,
    IrpfAnualInput,
)
from direitos_br.domains.tributario.params import (
    list_tributario_parameter_versions,
    load_tributario_params,
)

READ_ONLY_ANNOTATIONS = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)

TRIBUTARIO_TOOL_NAMES: tuple[str, ...] = (
    "avaliar_ir_doenca_grave",
    "avaliar_irpf_anual",
    "avaliar_cashback_reforma",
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


def register_tributario_tools(server: MCPServer) -> int:
    """Registra as 3 ferramentas MCP e o recurso normativo do domínio `tributario`."""

    @server.tool(
        title="Avaliar Isenção de IRPF por Doença Grave (Lei nº 7.713/88)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_ir_doenca_grave(
        perfil: IrDoencaGraveInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia rol taxativo, inatividade (Tema 1.037), laudo (Súmula 598) e 5a retroativos."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_ir_doenca_grave(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
        title="Comparar IRPF Anual (Simplificado x Completo + Lei nº 15.270)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_irpf_anual(
        perfil: IrpfAnualInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Compara Simplificado (R$ 17.640) x Completo, redutor anual art. 11-A e altas rendas."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_irpf_anual(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
        title="Simular Cashback da Reforma Tributária (CBS/IBS — LC nº 214/25)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_cashback_reforma(
        perfil: CashbackReformaInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Simula elegibilidade CadÚnico (<= 0,5 SM) e devolução de CBS 100%/20% e IBS 20%."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_cashback_reforma(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.resource(
        "direitos://tributario/parametros/vigente",
        name="parametros_tributario_vigentes",
        title="Parâmetros Legais do Domínio Tributário (direitos-br)",
        description=(
            "Rol de doenças graves (Lei 7.713/88), tabela progressiva anual IRPF (Lei 15.270/2025) "
            "e alíquotas/percentuais do Cashback CBS/IBS (LC 214/2025) em JSON."
        ),
        mime_type="application/json",
    )
    def get_tributario_parametros_vigentes() -> str:
        """Retorna parâmetros do domínio tributário e índice de versões normativas."""
        active = load_tributario_params()
        payload = {
            "vigente": active.model_dump(mode="json"),
            "versoes_disponiveis": [
                v.model_dump(mode="json") for v in list_tributario_parameter_versions()
            ],
        }
        return json.dumps(payload, ensure_ascii=False, indent=2)

    return len(TRIBUTARIO_TOOL_NAMES)


TRIBUTARIO_DOMAIN_SPEC = DomainSpec(
    name="tributario",
    title="Impostos & Reforma Tributária (IR Doença Grave, IRPF Anual e Cashback CBS/IBS)",
    description=(
        "Isenção IRPF por doença grave (Lei 7.713/88 + Súmulas 598/627 STJ), comparativo "
        "Simplificado x Completo (Lei 15.270/2025) e Cashback CBS/IBS (LC 214/2025)."
    ),
    tool_names=TRIBUTARIO_TOOL_NAMES,
    register_mcp=register_tributario_tools,
)


__all__ = [
    "TRIBUTARIO_DOMAIN_SPEC",
    "TRIBUTARIO_TOOL_NAMES",
    "register_tributario_tools",
]
