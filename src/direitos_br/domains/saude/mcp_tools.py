"""Registradores de ferramentas MCP (SDK v2) para o domínio `saude`."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import ValidationError

from direitos_br.core.registry import DomainSpec
from direitos_br.domains.saude._deprecation import SAUDE_DEPRECATION_SHORT_NOTE
from direitos_br.domains.saude.catalog import (
    AnvisaGenericosInput,
    CnesUnidadesInput,
    SaudeCatalogUnavailableError,
    get_saude_catalog_status,
    is_saude_catalog_available,
    query_anvisa_genericos,
    query_cnes_unidades,
)
from direitos_br.domains.saude.engine import (
    run_falta_sus,
    run_farmacia_popular,
    run_rename_componente,
)
from direitos_br.domains.saude.models import (
    FaltaSusInput,
    FarmaciaPopularInput,
    RenameInput,
)
from direitos_br.domains.saude.params import (
    list_saude_parameter_versions,
    load_saude_params,
)

READ_ONLY_ANNOTATIONS = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)

SAUDE_TOOL_NAMES: tuple[str, ...] = (
    "avaliar_farmacia_popular",
    "avaliar_rename_sus",
    "avaliar_falta_medicamento_sus",
)

SAUDE_CATALOG_TOOL_NAMES: tuple[str, ...] = (
    "consultar_genericos_anvisa",
    "buscar_unidades_sus_cnes",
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


def register_saude_tools(server: MCPServer) -> int:
    """Registra as ferramentas MCP e recursos normativos/catálogo do domínio `saude`."""

    @server.tool(
        title="Avaliar Farmácia Popular (41 itens) e Dignidade Menstrual",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_farmacia_popular(
        perfil: FarmaciaPopularInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia medicamentos gratuitos, dapagliflozina, fraldas e Dignidade Menstrual.

        [Descontinuado: use saude-br / uvx saude-br mcp]
        """
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_farmacia_popular(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
        title="Avaliar Roteamento RENAME no SUS (CBAF, CESAF e CEAF)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_rename_sus(
        perfil: RenameInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Roteia retirada entre CBAF, CESAF, CEAF (1A/1B/2/3 + LME/PCDT) e CACON/CONITEC.

        [Descontinuado: use saude-br / uvx saude-br mcp]
        """
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_rename_componente(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
        title="Avaliar Falta de Medicamento no SUS (Ouvidoria 136 / Defensoria / STF)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_falta_medicamento_sus(
        perfil: FaltaSusInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia falta no SUS, Ouvidoria 136, Defensoria (DPE/DPU) e SVs 60/61 do STF.

        [Descontinuado: use saude-br / uvx saude-br mcp]
        """
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_falta_sus(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.resource(
        "direitos://saude/parametros/vigente",
        name="parametros_saude_vigentes",
        title="Parâmetros Legais do Domínio Saúde (direitos-br)",
        description=(
            "Parâmetros vigentes de Farmácia Popular (41 itens + Dignidade Menstrual), RENAME/"
            "LME e STF Temas 6/500/1.234 (2026-01, 2026-10 e 2027-01) em JSON."
        ),
        mime_type="application/json",
    )
    def get_saude_parametros_vigentes() -> str:
        """Retorna parâmetros do domínio `saude` e índice de versões normativas."""
        active = load_saude_params()
        payload = {
            "vigente": active.model_dump(mode="json"),
            "versoes_disponiveis": [
                v.model_dump(mode="json") for v in list_saude_parameter_versions()
            ],
        }
        return json.dumps(payload, ensure_ascii=False, indent=2)

    count = len(SAUDE_TOOL_NAMES)
    if is_saude_catalog_available():

        @server.tool(
            title="Consultar Genéricos e Similares ANVISA (Catálogo Offline)",
            annotations=READ_ONLY_ANNOTATIONS,
        )
        def consultar_genericos_anvisa(perfil: AnvisaGenericosInput) -> dict[str, Any]:
            """Identifica princípio ativo e equivalentes genéricos/similares no SQLite ANVISA.

            [Descontinuado: use saude-br / uvx saude-br mcp]
            """
            try:
                res = query_anvisa_genericos(perfil)
                return res.model_dump(mode="json")
            except (SaudeCatalogUnavailableError, ValueError, ValidationError) as exc:
                raise ToolError(str(exc)) from exc

        @server.tool(
            title="Buscar Unidades Públicas/SUS no CNES (UBS, UPA, CAPS, Farmácia)",
            annotations=READ_ONLY_ANNOTATIONS,
        )
        def buscar_unidades_sus_cnes(perfil: CnesUnidadesInput) -> dict[str, Any]:
            """Localiza UBS/UPA/CAPS/Farmácia SUS por UF, IBGE ou raio aproximado Zero-PII.

            [Descontinuado: use saude-br / uvx saude-br mcp]
            """
            try:
                res = query_cnes_unidades(perfil)
                return res.model_dump(mode="json")
            except (SaudeCatalogUnavailableError, ValueError, ValidationError) as exc:
                raise ToolError(str(exc)) from exc

        @server.resource(
            "direitos://saude/catalogo/status",
            name="status_catalogo_saude",
            title="Status do Catálogo Offline ANVISA/CNES (direitos-br)",
            description="Versão do snapshot, engine fuzzy e contagens do SQLite local de Saúde.",
            mime_type="application/json",
        )
        def get_saude_catalogo_status_resource() -> str:
            """Retorna metadados de integridade do catálogo offline Saúde."""
            return json.dumps(
                get_saude_catalog_status().model_dump(mode="json"),
                ensure_ascii=False,
                indent=2,
            )

        count += len(SAUDE_CATALOG_TOOL_NAMES)

    return count


SAUDE_DOMAIN_SPEC = DomainSpec(
    name="saude",
    title="Saúde & SUS (Farmácia Popular, RENAME & Falta no SUS)",
    description=(
        "Farmácia Popular (41 itens gratuitos + Dignidade Menstrual), roteamento RENAME "
        "(CBAF/CESAF/CEAF) e falta de medicamento no SUS (Ouvidoria 136, DPE/DPU e SVs 60/61). "
        f"{SAUDE_DEPRECATION_SHORT_NOTE}"
    ),
    tool_names=SAUDE_TOOL_NAMES,
    register_mcp=register_saude_tools,
)


__all__ = [
    "SAUDE_CATALOG_TOOL_NAMES",
    "SAUDE_DOMAIN_SPEC",
    "SAUDE_TOOL_NAMES",
    "register_saude_tools",
]
