"""Registradores de ferramentas MCP (SDK v2) para o domínio `consumidor`."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from ecobr_core.mcp import READ_ONLY_ANNOTATIONS
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import ValidationError

from direitos_br.core.registry import DomainSpec
from direitos_br.domains.consumidor.catalog import (
    AneelCatalogUnavailableError,
    find_distribuidora_by_cnpj,
    find_distribuidora_by_sigla,
    get_aneel_catalog_status,
    is_aneel_catalog_available,
    list_distribuidoras_by_uf,
)
from direitos_br.domains.consumidor.engine import (
    run_anac_voo,
    run_anatel_telecom,
    run_aneel_energia,
    run_aneel_tarifa_branca,
    run_ans_plano_saude,
    run_cdc,
)
from direitos_br.domains.consumidor.models import (
    AnacVooInput,
    AnatelTelecomInput,
    AneelEnergiaInput,
    AneelTarifaBrancaInput,
    AnsPlanoSaudeInput,
    CdcInput,
)
from direitos_br.domains.consumidor.params import (
    list_consumidor_parameter_versions,
    load_consumidor_params,
)

CONSUMIDOR_TOOL_NAMES: tuple[str, ...] = (
    "avaliar_cdc_consumidor",
    "avaliar_voo_anac",
    "avaliar_energia_aneel",
    "simular_tarifa_branca_aneel",
    "avaliar_telecom_anatel",
    "avaliar_plano_saude_ans",
)

CONSUMIDOR_CATALOG_TOOL_NAMES: tuple[str, ...] = ("consultar_tarifas_aneel",)


def _parse_reference_date(data_referencia: str | None) -> date | None:
    if data_referencia is None:
        return None
    try:
        return date.fromisoformat(data_referencia)
    except ValueError as exc:
        raise ToolError(
            f"Data de referência inválida: '{data_referencia}'. Use o formato ISO YYYY-MM-DD."
        ) from exc


def register_consumidor_tools(server: MCPServer) -> int:
    """Registra as 5 ferramentas MCP e o recurso normativo do domínio `consumidor`."""

    @server.tool(
        title="Avaliar Direitos do Consumidor (CDC)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_cdc_consumidor(
        perfil: CdcInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia arrependimento (art. 49), vícios (18/20), cobrança em dobro (42) e JEC."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_cdc(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
        title="Avaliar Direitos do Passageiro Aéreo (ANAC Res. 400 / 813)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_voo_anac(
        perfil: AnacVooInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia atraso, cancelamento, overbooking (DES), alteração, 24h e bagagem ANAC."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_anac_voo(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
        title="Avaliar Energia Elétrica (ANEEL REN 1.000/2021)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_energia_aneel(
        perfil: AneelEnergiaInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia dano elétrico (PID), compensação DIC/FIC/DMIC e religação/corte ANEEL."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_aneel_energia(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
        title="Simular Tarifa Branca e Aviso Tarifa Hora Certa (ANEEL)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def simular_tarifa_branca_aneel(
        perfil: AneelTarifaBrancaInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Simula Tarifa Branca (piso art. 291), break-even, tributos, TSEE e Hora Certa."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_aneel_tarifa_branca(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
        title="Avaliar Telecomunicações (Novo RGC Anatel Res. 765/2023)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_telecom_anatel(
        perfil: AnatelTelecomInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia contestação de fatura, cancelamento, fidelidade, falha e suspensão RGC."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_anatel_telecom(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(
        title="Avaliar Planos de Saúde (ANS RN 566, RN 623 e ADI 7.265)",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def avaliar_plano_saude_ans(
        perfil: AnsPlanoSaudeInput,
        data_referencia: str | None = None,
    ) -> dict[str, Any]:
        """Avalia prazos máximos RN 566/623 e negativa dentro/fora do Rol (STF ADI 7.265)."""
        try:
            ref_date = _parse_reference_date(data_referencia)
            result = run_ans_plano_saude(perfil, reference_date=ref_date)
            return result.model_dump(mode="json")
        except (ValueError, ValidationError) as exc:
            raise ToolError(str(exc)) from exc

    @server.resource(
        "direitos://consumidor/parametros/vigente",
        name="parametros_consumidor_vigentes",
        title="Parâmetros Legais do Domínio Consumidor (direitos-br)",
        description=(
            "Prazos e limites regulatórios vigentes de CDC, JEC, ANAC, ANEEL, ANATEL e ANS "
            "(2026-01, 2026-10 e 2027-01) em JSON."
        ),
        mime_type="application/json",
    )
    def get_consumidor_parametros_vigentes() -> str:
        """Retorna parâmetros do domínio consumidor e índice de versões normativas."""
        active = load_consumidor_params()
        payload = {
            "vigente": active.model_dump(mode="json"),
            "versoes_disponiveis": [
                v.model_dump(mode="json") for v in list_consumidor_parameter_versions()
            ],
        }
        return json.dumps(payload, ensure_ascii=False, indent=2)

    count = len(CONSUMIDOR_TOOL_NAMES)
    if is_aneel_catalog_available():

        @server.tool(
            title="Consultar Tarifas ANEEL (Catálogo Offline ODbL)",
            annotations=READ_ONLY_ANNOTATIONS,
        )
        def consultar_tarifas_aneel(
            uf: str | None = None,
            sigla: str | None = None,
            cnpj: str | None = None,
        ) -> dict[str, Any]:
            """Consulta tarifas B1/B2/A4 sem tributos, Fio B, CDE (TUSD_CDE exato) e ponta."""
            if not uf and not sigla and not cnpj:
                raise ToolError("Informe ao menos um filtro: `uf`, `sigla` ou `cnpj`.")
            try:
                if cnpj:
                    found = find_distribuidora_by_cnpj(cnpj)
                    items = [found] if found is not None else []
                elif sigla:
                    found = find_distribuidora_by_sigla(sigla)
                    items = [found] if found is not None else []
                else:
                    assert uf is not None
                    items = list_distribuidoras_by_uf(uf)
                st = get_aneel_catalog_status()
            except AneelCatalogUnavailableError as exc:
                raise ToolError("Catálogo offline ANEEL indisponível ou corrompido.") from exc
            except ValueError as exc:
                raise ToolError(str(exc)) from exc
            return {
                "total": len(items),
                "license": st.license or "ODbL",
                "snapshot_tag": st.snapshot_tag,
                "as_of": st.as_of,
                "nota_tributos": "Valores homologados sem tributos (ICMS, PIS/COFINS e COSIP).",
                "nota_a4": (
                    "No Grupo A4 do snapshot v1, a4.*.fio_b representa apenas energia (R$/kWh); "
                    "TUSD_FioB em A4 incide em demanda (R$/kW); b1.cde reflete TUSD_CDE exato."
                ),
                "distribuidoras": [d.model_dump(mode="json") for d in items],
            }

        @server.resource(
            "direitos://consumidor/aneel/catalogo/status",
            name="status_catalogo_aneel",
            title="Status do Catálogo Offline ANEEL (direitos-br)",
            description="Versão do snapshot, hashes SHA-256 e contagem de distribuidoras ANEEL.",
            mime_type="application/json",
        )
        def get_aneel_catalogo_status_resource() -> str:
            """Retorna metadados de integridade do catálogo offline ANEEL (sem caminho local)."""
            payload = get_aneel_catalog_status().model_dump(mode="json")
            payload["data_dir"] = "[local]"
            return json.dumps(payload, ensure_ascii=False, indent=2)

        count += len(CONSUMIDOR_CATALOG_TOOL_NAMES)

    return count


CONSUMIDOR_DOMAIN_SPEC = DomainSpec(
    name="consumidor",
    title="Direitos do Consumidor (CDC, ANAC, ANEEL, ANATEL & ANS)",
    description=(
        "Código de Defesa do Consumidor (arts. 18, 20, 26, 42 e 49), JEC (20/40 SM), "
        "ANAC Res. 400/813, ANEEL REN 1.000, Novo RGC Anatel Res. 765 e ANS RN 566/623."
    ),
    tool_names=CONSUMIDOR_TOOL_NAMES,
    register_mcp=register_consumidor_tools,
)


__all__ = [
    "CONSUMIDOR_CATALOG_TOOL_NAMES",
    "CONSUMIDOR_DOMAIN_SPEC",
    "CONSUMIDOR_TOOL_NAMES",
    "register_consumidor_tools",
]
