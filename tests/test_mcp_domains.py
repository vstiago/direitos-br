"""Testes de arquitetura modular core/, registro de domínios e filtragem MCP."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import date
from typing import Any

import anyio
import pytest
from click.testing import CliRunner
from mcp import Client, StdioServerParameters
from mcp.types import TextContent, TextResourceContents
from pydantic import ValidationError
from starlette.testclient import TestClient

from direitos_br.cli import main
from direitos_br.core import (
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
    parse_domains_spec,
)
from direitos_br.domains import DOMAIN_REGISTRY
from direitos_br.domains.consumidor import (
    CONSUMIDOR_CATALOG_TOOL_NAMES,
    CONSUMIDOR_TOOL_NAMES,
)
from direitos_br.domains.financeiro import FINANCEIRO_TOOL_NAMES
from direitos_br.domains.justica import JUSTICA_TOOL_NAMES
from direitos_br.domains.saude import SAUDE_TOOL_NAMES
from direitos_br.domains.social import SOCIAL_TOOL_NAMES, TRABALHO_TOOL_NAMES
from direitos_br.domains.tributario import TRIBUTARIO_TOOL_NAMES
from direitos_br.http_app import create_http_app
from direitos_br.mcp_server import create_mcp_server, resolve_domains


def _mcp_headers(protocol_version: str | None = None) -> dict[str, str]:
    headers = {
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
    }
    if protocol_version is not None:
        headers["MCP-Protocol-Version"] = protocol_version
    return headers


def _extract_jsonrpc_body(resp_text: str) -> dict[str, Any]:
    stripped = resp_text.strip()
    if stripped.startswith("{"):
        parsed: dict[str, Any] = json.loads(stripped)
        return parsed
    for line in stripped.splitlines():
        if line.startswith("data:"):
            payload = line.removeprefix("data:").strip()
            if payload:
                parsed_sse: dict[str, Any] = json.loads(payload)
                return parsed_sse
    raise AssertionError(f"Resposta MCP inesperada: {resp_text!r}")


def _http_mcp_initialize(client: TestClient, path: str) -> str:
    init_res = client.post(
        path,
        headers=_mcp_headers(),
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "pytest-domains", "version": "1.0.0"},
            },
        },
    )
    assert init_res.status_code == 200
    payload = _extract_jsonrpc_body(init_res.text)
    return str(payload["result"]["protocolVersion"])


def _http_mcp_list_tools(client: TestClient, path: str) -> set[str]:
    negotiated = _http_mcp_initialize(client, path)
    list_res = client.post(
        path,
        headers=_mcp_headers(negotiated),
        json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    )
    assert list_res.status_code == 200
    payload = _extract_jsonrpc_body(list_res.text)
    return {str(tool["name"]) for tool in payload["result"]["tools"]}


def test_parse_and_resolve_domains(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DIREITOS_BR_DOMAINS", raising=False)

    avail = ("social", "trabalho", "consumidor", "saude", "financeiro", "tributario", "justica")
    assert DOMAIN_REGISTRY.names() == avail
    assert parse_domains_spec(None, available=avail) == avail
    assert parse_domains_spec("all", available=avail) == avail
    assert parse_domains_spec("*", available=avail) == avail
    assert parse_domains_spec("   ", available=avail) == avail
    assert parse_domains_spec("social", available=avail) == ("social",)
    assert parse_domains_spec(
        "JUSTICA, SAUDE, TRABALHO, tributario, consumidor, financeiro, social, trabalho",
        available=avail,
    ) == (
        "social",
        "trabalho",
        "consumidor",
        "saude",
        "financeiro",
        "tributario",
        "justica",
    )

    assert resolve_domains() == avail

    monkeypatch.setenv("DIREITOS_BR_DOMAINS", "consumidor")
    assert resolve_domains() == ("consumidor",)
    assert resolve_domains(domains="social") == ("social",)
    assert resolve_domains(domains="saude") == ("saude",)
    assert resolve_domains(domains="financeiro") == ("financeiro",)
    assert resolve_domains(domains="tributario") == ("tributario",)
    assert resolve_domains(domains="justica") == ("justica",)

    with pytest.raises(ValueError, match="Domínio\\(s\\) inválido\\(s\\)"):
        resolve_domains(domains="inexistente")


def test_domain_tool_partition_is_disjoint_and_complete() -> None:
    social_set = set(SOCIAL_TOOL_NAMES)
    trabalho_set = set(TRABALHO_TOOL_NAMES)
    consumidor_set = set(CONSUMIDOR_TOOL_NAMES)
    saude_set = set(SAUDE_TOOL_NAMES)
    financeiro_set = set(FINANCEIRO_TOOL_NAMES)
    tributario_set = set(TRIBUTARIO_TOOL_NAMES)
    justica_set = set(JUSTICA_TOOL_NAMES)
    assert len(SOCIAL_TOOL_NAMES) == 23
    assert len(TRABALHO_TOOL_NAMES) == 15
    assert len(CONSUMIDOR_TOOL_NAMES) == 6
    assert len(SAUDE_TOOL_NAMES) == 3
    assert len(FINANCEIRO_TOOL_NAMES) == 6
    assert len(TRIBUTARIO_TOOL_NAMES) == 3
    assert len(JUSTICA_TOOL_NAMES) == 2
    assert social_set.isdisjoint(trabalho_set)
    assert social_set.isdisjoint(consumidor_set)
    assert social_set.isdisjoint(saude_set)
    assert social_set.isdisjoint(financeiro_set)
    assert social_set.isdisjoint(tributario_set)
    assert social_set.isdisjoint(justica_set)
    assert trabalho_set.isdisjoint(consumidor_set)
    assert trabalho_set.isdisjoint(saude_set)
    assert trabalho_set.isdisjoint(financeiro_set)
    assert consumidor_set.isdisjoint(saude_set)
    assert consumidor_set.isdisjoint(financeiro_set)
    assert saude_set.isdisjoint(financeiro_set)
    assert tributario_set.isdisjoint(justica_set)
    assert (
        len(
            social_set
            | trabalho_set
            | consumidor_set
            | saude_set
            | financeiro_set
            | tributario_set
            | justica_set
        )
        == 58
    )


def test_create_mcp_server_in_memory_domain_scoping(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DIREITOS_BR_DOMAINS", raising=False)
    monkeypatch.setenv("DIREITOS_BR_ANEEL_DATA_DIR", "/tmp/direitos-br-no-aneel-catalog-test")

    async def _run() -> None:
        all_srv = create_mcp_server()
        async with Client(all_srv) as client_all:
            tools_all = await client_all.list_tools()
            assert len(tools_all.tools) == 58

        social_srv = create_mcp_server(domains=["social"])
        async with Client(social_srv) as client_social:
            tools_social = await client_social.list_tools()
            assert {t.name for t in tools_social.tools} == set(SOCIAL_TOOL_NAMES)
            resources_social = await client_social.list_resources()
            assert "direitos://parametros/vigente" in {
                str(res.uri) for res in resources_social.resources
            }
            call_bf = await client_social.call_tool(
                "calcular_bolsa_familia",
                {
                    "perfil": {
                        "membros": [
                            {"idade": 31, "renda_mensal": "400.00"},
                            {"idade": 17},
                            {"idade": 4},
                            {"idade": 0, "idade_meses": 4},
                        ]
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert call_bf.is_error is False
            bf_block = call_bf.content[0]
            assert isinstance(bf_block, TextContent)
            assert json.loads(bf_block.text)["valor_mensal"] == "1153.00"

        trabalho_srv = create_mcp_server(domains=["trabalho"])
        async with Client(trabalho_srv) as client_trabalho:
            tools_trabalho = await client_trabalho.list_tools()
            assert {t.name for t in tools_trabalho.tools} == set(TRABALHO_TOOL_NAMES)
            resources_trabalho = await client_trabalho.list_resources()
            assert "direitos://parametros/vigente" in {
                str(res.uri) for res in resources_trabalho.resources
            }
            call_sd = await client_trabalho.call_tool(
                "calcular_seguro_desemprego",
                {
                    "perfil": {
                        "media_ultimos_3_salarios": "3703.99",
                        "meses_trabalhados_janela": 24,
                        "numero_solicitacao": 1,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert call_sd.is_error is False
            sd_block = call_sd.content[0]
            assert isinstance(sd_block, TextContent)
            assert json.loads(sd_block.text)["valor_parcela"] == "2518.65"

        cons_srv = create_mcp_server(domains=["consumidor"])
        async with Client(cons_srv) as client_cons:
            tools_cons = await client_cons.list_tools()
            assert {t.name for t in tools_cons.tools} == set(CONSUMIDOR_TOOL_NAMES)
            resources_cons = await client_cons.list_resources()
            assert "direitos://consumidor/parametros/vigente" in {
                str(res.uri) for res in resources_cons.resources
            }
            call_cdc = await client_cons.call_tool(
                "avaliar_cdc_consumidor",
                {
                    "perfil": {
                        "tipo_caso": "arrependimento",
                        "compra_fora_estabelecimento": True,
                        "dias_desde_recebimento_ou_assinatura": 3,
                        "valor_pago": "800.00",
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert call_cdc.is_error is False
            cdc_block = call_cdc.content[0]
            assert isinstance(cdc_block, TextContent)
            assert json.loads(cdc_block.text)["valor_restituicao_estimado"] == "800.00"

        saude_srv = create_mcp_server(domains=["saude"])
        async with Client(saude_srv) as client_saude:
            tools_saude = await client_saude.list_tools()
            assert {t.name for t in tools_saude.tools} == set(SAUDE_TOOL_NAMES)
            resources_saude = await client_saude.list_resources()
            assert "direitos://saude/parametros/vigente" in {
                str(res.uri) for res in resources_saude.resources
            }
            call_fp = await client_saude.call_tool(
                "avaliar_farmacia_popular",
                {
                    "perfil": {
                        "tipo_solicitacao": "medicamento_continuo",
                        "indicacao_clinica": "hipertensao",
                        "idade": 58,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert call_fp.is_error is False
            fp_block = call_fp.content[0]
            assert isinstance(fp_block, TextContent)
            assert json.loads(fp_block.text)["gratuidade_percentual"] == 100

        fin_srv = create_mcp_server(domains=["financeiro"])
        async with Client(fin_srv) as client_fin:
            tools_fin = await client_fin.list_tools()
            assert {t.name for t in tools_fin.tools} == set(FINANCEIRO_TOOL_NAMES)
            resources_fin = await client_fin.list_resources()
            fin_uris = {str(res.uri) for res in resources_fin.resources}
            assert "direitos://financeiro/parametros/vigente" in fin_uris
            assert "direitos://financeiro/bcb/status" in fin_uris
            status_res = await client_fin.read_resource("direitos://financeiro/bcb/status")
            status_block = (
                status_res.content[0] if hasattr(status_res, "content") else status_res.contents[0]
            )
            assert isinstance(status_block, TextResourceContents)
            assert json.loads(status_block.text)["disponivel"] is True
            call_jb = await client_fin.call_tool(
                "avaliar_juros_bancarios",
                {
                    "perfil": {
                        "modalidade": "veiculos_pf",
                        "data_contratacao": "2026-06-15",
                        "taxa_informada_pct": "3.50",
                        "valor_financiado": "30000.00",
                        "numero_parcelas": 48,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert call_jb.is_error is False
            jb_block = call_jb.content[0]
            assert isinstance(jb_block, TextContent)
            assert json.loads(jb_block.text)["fonte_dados_bcb"] == "catalogo_local"
            call_rdr = await client_fin.call_tool(
                "consultar_instituicao_bcb_rdr",
                {"perfil": {"consulta": "itau"}},
            )
            assert call_rdr.is_error is False
            rdr_block = call_rdr.content[0]
            assert isinstance(rdr_block, TextContent)
            assert json.loads(rdr_block.text)["total_encontrado"] >= 1

        trib_srv = create_mcp_server(domains=["tributario"])
        async with Client(trib_srv) as client_trib:
            tools_trib = await client_trib.list_tools()
            assert {t.name for t in tools_trib.tools} == set(TRIBUTARIO_TOOL_NAMES)
            resources_trib = await client_trib.list_resources()
            assert "direitos://tributario/parametros/vigente" in {
                str(res.uri) for res in resources_trib.resources
            }
            call_dg = await client_trib.call_tool(
                "avaliar_ir_doenca_grave",
                {
                    "perfil": {
                        "condicao_medica": "neoplasia_maligna",
                        "tipo_rendimento": "aposentadoria_inss_rpps",
                        "ir_retido_mensal_medio": "500.00",
                        "meses_desde_diagnostico_com_ir": 10,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert call_dg.is_error is False
            dg_block = call_dg.content[0]
            assert isinstance(dg_block, TextContent)
            assert json.loads(dg_block.text)["isencao_aplicavel"] is True

        just_srv = create_mcp_server(domains=["justica"])
        async with Client(just_srv) as client_just:
            tools_just = await client_just.list_tools()
            assert {t.name for t in tools_just.tools} == set(JUSTICA_TOOL_NAMES)
            resources_just = await client_just.list_resources()
            assert "direitos://justica/parametros/vigente" in {
                str(res.uri) for res in resources_just.resources
            }
            call_grat = await client_just.call_tool(
                "avaliar_gratuidade_acesso",
                {
                    "perfil": {
                        "tipo_causa": "federal_inss_caixa_rfb",
                        "valor_causa": "30000.00",
                        "renda_familiar_mensal": "2000.00",
                        "membros_familia": 2,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert call_grat.is_error is False
            grat_block = call_grat.content[0]
            assert isinstance(grat_block, TextContent)
            assert json.loads(grat_block.text)["defensoria_competente"] == "DPU"

    anyio.run(_run)


def test_mcp_stdio_cli_flags_and_subprocess_scoping() -> None:
    list_proc = subprocess.run(
        [sys.executable, "-m", "direitos_br.mcp_server", "--list-domains"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert list_proc.returncode == 0
    assert "social (23 tools)" in list_proc.stdout
    assert "trabalho (15 tools)" in list_proc.stdout
    assert "consumidor (6 tools)" in list_proc.stdout
    assert "saude (3 tools)" in list_proc.stdout
    assert "financeiro (6 tools)" in list_proc.stdout
    assert "tributario (3 tools)" in list_proc.stdout
    assert "justica (2 tools)" in list_proc.stdout

    bad_proc = subprocess.run(
        [sys.executable, "-m", "direitos_br.mcp_server", "--domains", "invalido"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad_proc.returncode == 2

    cli_result = CliRunner().invoke(main, ["serve", "--domains", "invalido"])
    assert cli_result.exit_code == 2

    async def _run_subprocesses() -> None:
        social_params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "direitos_br.mcp_server", "--domains", "social"],
        )
        async with Client(social_params) as client_social:
            tools_social = await client_social.list_tools()
            assert {t.name for t in tools_social.tools} == set(SOCIAL_TOOL_NAMES)

        trabalho_params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "direitos_br.mcp_server", "--domains", "trabalho"],
        )
        async with Client(trabalho_params) as client_trabalho:
            tools_trabalho = await client_trabalho.list_tools()
            assert {t.name for t in tools_trabalho.tools} == set(TRABALHO_TOOL_NAMES)

        consumidor_params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "direitos_br.mcp_server", "--domains", "consumidor"],
        )
        async with Client(consumidor_params) as client_cons:
            tools_cons = await client_cons.list_tools()
            assert {t.name for t in tools_cons.tools} == (
                set(CONSUMIDOR_TOOL_NAMES) | set(CONSUMIDOR_CATALOG_TOOL_NAMES)
            )

        saude_params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "direitos_br.mcp_server", "--domains", "saude"],
        )
        async with Client(saude_params) as client_saude:
            tools_saude = await client_saude.list_tools()
            assert {t.name for t in tools_saude.tools} == set(SAUDE_TOOL_NAMES)

        financeiro_params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "direitos_br.mcp_server", "--domains", "financeiro"],
        )
        async with Client(financeiro_params) as client_fin:
            tools_fin = await client_fin.list_tools()
            assert {t.name for t in tools_fin.tools} == set(FINANCEIRO_TOOL_NAMES)

        tributario_params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "direitos_br.mcp_server", "--domains", "tributario"],
        )
        async with Client(tributario_params) as client_trib:
            tools_trib = await client_trib.list_tools()
            assert {t.name for t in tools_trib.tools} == set(TRIBUTARIO_TOOL_NAMES)

        justica_params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "direitos_br.mcp_server", "--domains", "justica"],
        )
        async with Client(justica_params) as client_just:
            tools_just = await client_just.list_tools()
            assert {t.name for t in tools_just.tools} == set(JUSTICA_TOOL_NAMES)

    anyio.run(_run_subprocesses)


def test_http_app_scoped_mcp_endpoints(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DIREITOS_BR_DOMAINS", raising=False)

    app_all = create_http_app(serve_web=False)
    with TestClient(app_all) as client:
        health = client.get("/health").json()
        assert health["mcp_domains"] == [
            "social",
            "trabalho",
            "consumidor",
            "saude",
            "financeiro",
            "tributario",
            "justica",
        ]
        assert health["mcp_scoped_endpoints"] == {
            "social": "/mcp/social",
            "trabalho": "/mcp/trabalho",
            "consumidor": "/mcp/consumidor",
            "saude": "/mcp/saude",
            "financeiro": "/mcp/financeiro",
            "tributario": "/mcp/tributario",
            "justica": "/mcp/justica",
        }

        root = client.get("/").json()
        assert root["mcp_domains"] == [
            "social",
            "trabalho",
            "consumidor",
            "saude",
            "financeiro",
            "tributario",
            "justica",
        ]
        assert root["mcp_scoped_endpoints"] == {
            "social": "/mcp/social",
            "trabalho": "/mcp/trabalho",
            "consumidor": "/mcp/consumidor",
            "saude": "/mcp/saude",
            "financeiro": "/mcp/financeiro",
            "tributario": "/mcp/tributario",
            "justica": "/mcp/justica",
        }

        assert len(_http_mcp_list_tools(client, "/mcp")) == 59
        assert _http_mcp_list_tools(client, "/mcp/social") == set(SOCIAL_TOOL_NAMES)
        assert _http_mcp_list_tools(client, "/mcp/trabalho") == set(TRABALHO_TOOL_NAMES)
        assert _http_mcp_list_tools(client, "/mcp/consumidor") == (
            set(CONSUMIDOR_TOOL_NAMES) | set(CONSUMIDOR_CATALOG_TOOL_NAMES)
        )
        assert _http_mcp_list_tools(client, "/mcp/saude") == set(SAUDE_TOOL_NAMES)
        assert _http_mcp_list_tools(client, "/mcp/financeiro") == set(FINANCEIRO_TOOL_NAMES)
        assert _http_mcp_list_tools(client, "/mcp/tributario") == set(TRIBUTARIO_TOOL_NAMES)
        assert _http_mcp_list_tools(client, "/mcp/justica") == set(JUSTICA_TOOL_NAMES)

        negotiated = _http_mcp_initialize(client, "/mcp/trabalho")
        call_res = client.post(
            "/mcp/trabalho",
            headers=_mcp_headers(negotiated),
            json={
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "calcular_seguro_desemprego",
                    "arguments": {
                        "perfil": {
                            "media_ultimos_3_salarios": "3703.99",
                            "meses_trabalhados_janela": 24,
                            "numero_solicitacao": 1,
                        },
                        "data_referencia": "2026-10-15",
                    },
                },
            },
        )
        assert call_res.status_code == 200
        call_payload = _extract_jsonrpc_body(call_res.text)
        assert call_payload["result"].get("isError", False) is False
        sd_data = json.loads(call_payload["result"]["content"][0]["text"])
        assert sd_data["valor_parcela"] == "2518.65"

        neg_cons = _http_mcp_initialize(client, "/mcp/consumidor")
        call_cons = client.post(
            "/mcp/consumidor",
            headers=_mcp_headers(neg_cons),
            json={
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "avaliar_energia_aneel",
                    "arguments": {
                        "perfil": {
                            "tipo_ocorrencia": "dano_eletrico_pid",
                            "equipamento_refrigeracao_ou_medicamento": True,
                            "dias_desde_dano": 10,
                        },
                        "data_referencia": "2026-10-15",
                    },
                },
            },
        )
        assert call_cons.status_code == 200
        cons_payload = _extract_jsonrpc_body(call_cons.text)
        assert cons_payload["result"].get("isError", False) is False
        aneel_data = json.loads(cons_payload["result"]["content"][0]["text"])
        assert aneel_data["prazo_vistoria_quantidade"] == 1

        neg_saude = _http_mcp_initialize(client, "/mcp/saude")
        call_saude = client.post(
            "/mcp/saude",
            headers=_mcp_headers(neg_saude),
            json={
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {
                    "name": "avaliar_falta_medicamento_sus",
                    "arguments": {
                        "perfil": {
                            "situacao_medicamento": "nao_incorporado_com_anvisa",
                            "componente_incorporado": "nao_aplica",
                            "custo_anual_estimado_pmvg": "420000.00",
                            "possui_negativa_ou_protocolo_administrativo": True,
                            "ilegalidade_ou_mora_conitec": True,
                            "sem_substituto_no_sus": True,
                            "evidencia_cientifica_alto_nivel": True,
                            "laudo_imprescindibilidade_clinica": True,
                            "incapacidade_financeira_paciente": True,
                        },
                        "data_referencia": "2026-10-15",
                    },
                },
            },
        )
        assert call_saude.status_code == 200
        saude_payload = _extract_jsonrpc_body(call_saude.text)
        assert saude_payload["result"].get("isError", False) is False
        falta_data = json.loads(saude_payload["result"]["content"][0]["text"])
        assert falta_data["requisitos_tema6_cumpridos"] == 6
        assert falta_data["competencia_judicial"]["justica_competente"] == "justica_federal"

        neg_fin = _http_mcp_initialize(client, "/mcp/financeiro")
        call_fin = client.post(
            "/mcp/financeiro",
            headers=_mcp_headers(neg_fin),
            json={
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {
                    "name": "avaliar_pix_med_banco",
                    "arguments": {
                        "perfil": {
                            "tipo_ocorrencia": "golpe_pix_vitima",
                            "dias_desde_evento": 2,
                            "valor_afetado": "1500.00",
                        },
                        "data_referencia": "2026-11-01",
                    },
                },
            },
        )
        assert call_fin.status_code == 200
        fin_payload = _extract_jsonrpc_body(call_fin.text)
        assert fin_payload["result"].get("isError", False) is False
        fin_data = json.loads(fin_payload["result"]["content"][0]["text"])
        assert fin_data["rastreamento_multicamadas_ativo"] is True

    app_social = create_http_app(serve_web=False, domains=["social"])
    with TestClient(app_social) as client_social:
        health_social = client_social.get("/health").json()
        assert health_social["mcp_domains"] == ["social"]
        assert health_social["mcp_scoped_endpoints"] == {"social": "/mcp/social"}
        assert _http_mcp_list_tools(client_social, "/mcp") == set(SOCIAL_TOOL_NAMES)
        assert _http_mcp_list_tools(client_social, "/mcp/social") == set(SOCIAL_TOOL_NAMES)


def test_core_citations_and_deadlines_validation() -> None:
    citation = LegalCitation(
        norma="Lei nº 8.078/1990 (CDC)",
        dispositivo="Art. 49, caput",
        url_oficial="https://www.planalto.gov.br/ccivil_03/leis/l8078compilado.htm",
        resumo="Direito de arrependimento em 7 dias fora do estabelecimento.",
    )
    deadline = StatutoryDeadline(
        descricao="Prazo de arrependimento em compra fora do estabelecimento",
        prazo_quantidade=7,
        unidade="dias_corridos",
        data_limite=date(2026, 12, 12),
        base_legal="CDC art. 49",
    )
    step = ActionStep(
        ordem=1,
        canal="Consumidor.gov.br",
        acao="Protocolar pedido formal de cancelamento e estorno integral.",
        documentos_sugeridos=["Comprovante de compra", "Número de pedido"],
        url_oficial="https://www.consumidor.gov.br/",
    )

    assert citation.dispositivo == "Art. 49, caput"
    assert deadline.data_limite == date(2026, 12, 12)
    assert step.ordem == 1

    with pytest.raises(ValidationError):
        LegalCitation(norma="CDC", dispositivo="Art. 1º", extra_field="nao_permitido")  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        StatutoryDeadline(
            descricao="Prazo",
            prazo_quantidade=1,
            unidade="dias_corridos",
            base_legal="CDC",
            unknown="x",  # type: ignore[call-arg]
        )
    with pytest.raises(ValidationError):
        ActionStep(ordem=1, canal="Procon", acao="Abrir reclamação", extra="x")  # type: ignore[call-arg]
