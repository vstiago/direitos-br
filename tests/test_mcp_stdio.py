"""Testes de integração do servidor MCP (SDK v2) em memória e via subprocesso stdio real."""

from __future__ import annotations

import json
import sys

import anyio
from mcp import Client, StdioServerParameters
from mcp.types import TextContent, TextResourceContents

from direitos_br.mcp_server import mcp


def test_mcp_in_memory_tools_annotations_and_resource() -> None:
    async def _run() -> None:
        async with Client(mcp) as client:
            tools_res = await client.list_tools()
            tool_names = {tool.name for tool in tools_res.tools}
            assert tool_names == {
                "checkup_direitos_familia",
                "calcular_bolsa_familia",
                "simular_transicao_emprego_bolsa_familia",
                "auditar_bpc_loas",
                "verificar_tarifas_e_gas",
                "verificar_educacao_e_direitos_extras",
            }
            for tool in tools_res.tools:
                assert tool.annotations is not None
                assert tool.annotations.read_only_hint is True
                assert tool.annotations.open_world_hint is False

            resources_res = await client.list_resources()
            uris = {str(res.uri) for res in resources_res.resources}
            assert "direitos://parametros/vigente" in uris

            read_res = await client.read_resource("direitos://parametros/vigente")
            assert read_res.contents
            first_content = read_res.contents[0]
            assert isinstance(first_content, TextResourceContents)
            parsed = json.loads(first_content.text)
            assert parsed["vigente"]["meta"]["version"] == "2026-10"
            assert len(parsed["versoes_disponiveis"]) == 2

    anyio.run(_run)


def test_mcp_real_stdio_subprocess_roundtrip_and_pii_rejection() -> None:
    async def _run() -> None:
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "direitos_br.mcp_server"],
        )
        async with Client(params) as client:
            tools_res = await client.list_tools()
            assert len(tools_res.tools) == 6

            # 1) Check-up completo em 2026-10
            checkup_res = await client.call_tool(
                "checkup_direitos_familia",
                {
                    "perfil": {
                        "membros": [
                            {"idade": 30, "renda_mensal": "200.00"},
                            {
                                "idade": 17,
                                "estudante_ensino_medio_publico": True,
                                "modalidade_ensino_medio": "regular",
                                "ano_ensino_medio": 3,
                            },
                            {"idade": 4},
                        ]
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert checkup_res.is_error is False
            assert checkup_res.content
            block = checkup_res.content[0]
            assert isinstance(block, TextContent)
            payload = json.loads(block.text)
            assert payload["versao_parametros"] == "2026-10"
            assert len(payload["programas"]) == 11

            # 2) Simulador de transição de emprego
            sim_res = await client.call_tool(
                "simular_transicao_emprego_bolsa_familia",
                {
                    "perfil": {
                        "membros": [
                            {"idade": 29},
                            {"idade": 8},
                            {"idade": 4},
                        ],
                        "recebe_bolsa_familia_atualmente": True,
                    },
                    "salario_bruto_proposto": "1621.00",
                    "data_referencia": "2026-10-15",
                },
            )
            assert sim_res.is_error is False
            sim_block = sim_res.content[0]
            assert isinstance(sim_block, TextContent)
            sim_data = json.loads(sim_block.text)
            assert sim_data["regime_pos_emprego"] == "regra_de_protecao"
            assert sim_data["meses_duracao_regra_protecao"] == 18

            # 3) Auditoria BPC/LOAS
            bpc_res = await client.call_tool(
                "auditar_bpc_loas",
                {
                    "perfil": {
                        "membros": [
                            {"idade": 68},
                            {"idade": 34, "renda_mensal": "650.00"},
                            {"idade": 10},
                        ],
                        "recebe_bolsa_familia_atualmente": True,
                        "bolsa_familia_valor_atual": "749.00",
                        "despesas_medicas_continuas_nao_supridas": "250.00",
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert bpc_res.is_error is False
            bpc_block = bpc_res.content[0]
            assert isinstance(bpc_block, TextContent)
            bpc_data = json.loads(bpc_block.text)
            assert bpc_data["bpc_programa"]["status"] == "potentially_eligible_judicial"

            # 4) Rejeição estrita de PII via MCP stdio
            pii_res = await client.call_tool(
                "calcular_bolsa_familia",
                {
                    "perfil": {
                        "membros": [{"idade": 30, "cpf": "12345678900"}],
                    }
                },
            )
            assert pii_res.is_error is True

    anyio.run(_run)
