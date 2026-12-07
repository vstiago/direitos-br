"""Registradores de ferramentas MCP (SDK v2) para o domínio `justica`."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import ValidationError

from direitos_br.core.registry import DomainSpec
from direitos_br.domains.justica.engine import (
    run_gratuidade_acesso,
    run_pensao_alimenticia,
)
from direitos_br.domains.justica.models import (
    GratuidadeAcessoInput,
    PensaoAlimenticiaInput,
)
from direitos_br.domains.justica.params import (
    list_justica_parameter_versions,
    load_justica_params,
)

READ_ONLY_ANNOTATIONS = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)

JUSTICA_TOOL_NAMES: tuple[str, ...] = (
    "avaliar_gratuidade_acesso",
    "avaliar_pensao_alimenticia",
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


def register_justica_tools(server: MCPServer) -> int:
    """Registra as 2 ferramentas MCP e o recurso normativo do domínio `justica`."""

    @server.tool(
        title="Avaliar Gratuidade de Justiça, Defensoria (DPU/DPE) e Juizados",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_gratuidade_acesso(
        perfil: GratuidadeAcessoInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia gratuidade (CPC 98-99), DPU (Res. CSDPU 240/25), DPE e JEC/JEF/JEFP."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_gratuidade_acesso(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
        title="Avaliar Pensão Alimentícia (Execução 3 Parcelas, Reajuste e Maioridade)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_pensao_alimenticia(
        perfil: PensaoAlimenticiaInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia rito CPC 528/529 (3 parcelas, 50% folha), reajuste e Súmulas 309/358/621 STJ."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_pensao_alimenticia(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.resource(
        "direitos://justica/parametros/vigente",
        name="parametros_justica_vigentes",
        title="Parâmetros Legais do Domínio Justiça (direitos-br)",
        description=(
            "Limites DPU (Res. CSDPU 240/2025), referencial DPE, alçadas JEC/JEF/JEFP e regras de "
            "execução e reajuste de pensão alimentícia (CPC 528/529) em JSON."
        ),
        mime_type="application/json",
    )
    def get_justica_parametros_vigentes() -> str:
        """Retorna parâmetros do domínio justiça e índice de versões normativas."""
        active = load_justica_params()
        payload = {
            "vigente": active.model_dump(mode="json"),
            "versoes_disponiveis": [
                v.model_dump(mode="json") for v in list_justica_parameter_versions()
            ],
        }
        return json.dumps(payload, ensure_ascii=False, indent=2)

    return len(JUSTICA_TOOL_NAMES)


JUSTICA_DOMAIN_SPEC = DomainSpec(
    name="justica",
    title="Acesso à Justiça & Pensão (Gratuidade CPC, DPU/DPE, Juizados e Alimentos)",
    description=(
        "Triagem de Gratuidade de Justiça (CPC 98-99), DPU (Res. CSDPU 240/2025), DPE, "
        "JEC/JEF/JEFP e Pensão Alimentícia (rito de 3 parcelas CPC 528, 50% e Súmula 358 STJ)."
    ),
    tool_names=JUSTICA_TOOL_NAMES,
    register_mcp=register_justica_tools,
)


__all__ = [
    "JUSTICA_DOMAIN_SPEC",
    "JUSTICA_TOOL_NAMES",
    "register_justica_tools",
]
