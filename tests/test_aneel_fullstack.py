"""Testes de integração full-stack da WBS 22.5 (CLI, HTTP/OpenAPI, MCP, Bot e Web loader)."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import date
from decimal import Decimal
from pathlib import Path

import anyio
import pytest
from click.testing import CliRunner
from mcp import Client
from starlette.testclient import TestClient

from direitos_br.bot.flows_domains import _eval_aneel
from direitos_br.cli import main as cli_main
from direitos_br.domains.consumidor import (
    CONSUMIDOR_CATALOG_TOOL_NAMES,
    CONSUMIDOR_TOOL_NAMES,
    AneelEnergiaInput,
    ProdistCompensacaoInput,
    run_aneel_energia,
)
from direitos_br.http_app import create_http_app
from direitos_br.mcp_server import create_mcp_server

REPO_ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = REPO_ROOT / "web"
ANEEL_DATA_DIR = WEB_DIR / "data" / "aneel"


def test_cli_aneel_prodist_tarifa_branca_and_tarifas(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    runner = CliRunner()

    # 1) consumidor aneel com opções PRODIST
    res_prodist = runner.invoke(
        cli_main,
        [
            "consumidor",
            "aneel",
            "--tipo-ocorrencia",
            "interrupcao_continuidade",
            "--dic",
            "20",
            "--dic-limite",
            "10",
            "--eusdb",
            "60.00",
            "--date",
            "2026-06-15",
            "--json",
        ],
    )
    assert res_prodist.exit_code == 0, res_prodist.output
    p_json = json.loads(res_prodist.output)
    assert Decimal(p_json["calculo_compensacao"]["total_compensacao_estimada_brl"]) > 0

    # Blocker 1: --tensao mt sem --eusdb com --distribuidora deve ser rejeitado
    res_mt_block = runner.invoke(
        cli_main,
        [
            "consumidor",
            "aneel",
            "--tipo-ocorrencia",
            "interrupcao_continuidade",
            "--tensao",
            "mt",
            "--distribuidora",
            "CPFL-PAULISTA",
            "--consumo-kwh",
            "500",
        ],
    )
    assert res_mt_block.exit_code != 0
    assert "Baixa Tensão" in res_mt_block.output

    # Blocker 1 + M-117: fallback BT emite aviso e --dise-limite emite aviso
    res_bt_warn = runner.invoke(
        cli_main,
        [
            "consumidor",
            "aneel",
            "--tipo-ocorrencia",
            "interrupcao_continuidade",
            "--tensao",
            "bt",
            "--distribuidora",
            "CPFL-PAULISTA",
            "--consumo-kwh",
            "200",
            "--dic",
            "20",
            "--dic-limite",
            "10",
            "--dise",
            "30",
            "--dise-limite",
            "24",
            "--date",
            "2026-06-15",
        ],
    )
    assert res_bt_warn.exit_code == 0, res_bt_warn.output
    assert "TUSD_FioB B1" in res_bt_warn.output
    assert "dise-limite" in res_bt_warn.output

    # 2) consumidor aneel-tarifa-branca manual e com distribuidora offline (texto + JSON)
    res_tb = runner.invoke(
        cli_main,
        [
            "consumidor",
            "aneel-tarifa-branca",
            "--consumo-kwh",
            "300",
            "--ligacao",
            "bifasico",
            "--tarifa-conv",
            "0.70",
            "--tarifa-ponta",
            "1.40",
            "--tarifa-inter",
            "0.90",
            "--tarifa-fp",
            "0.55",
            "--icms",
            "0.18",
            "--piscofins",
            "0.05",
            "--cosip",
            "15.00",
            "--json",
        ],
    )
    assert res_tb.exit_code == 0, res_tb.output
    tb_json = json.loads(res_tb.output)
    assert tb_json["tributos_divisor"] == "0.77"
    assert tb_json["custo_disponibilidade_kwh"] == 50

    res_tb_txt = runner.invoke(
        cli_main,
        [
            "consumidor",
            "aneel-tarifa-branca",
            "--consumo-kwh",
            "300",
            "--distribuidora",
            "CPFL-PAULISTA",
        ],
    )
    assert res_tb_txt.exit_code == 0, res_tb_txt.output
    assert "Cenários simulados:" in res_tb_txt.output
    assert "Ressalvas:" in res_tb_txt.output
    assert "sem tributos" in res_tb_txt.output

    # 3) consumidor aneel-tarifas com catálogo presente (JSON + texto) e erro quando ausente
    res_cat = runner.invoke(cli_main, ["consumidor", "aneel-tarifas", "--uf", "SP", "--json"])
    assert res_cat.exit_code == 0, res_cat.output
    cat_json = json.loads(res_cat.output)
    assert cat_json["license"] == "ODbL"
    assert cat_json["as_of"] is not None
    assert "nota_a4" in cat_json and "nota_tributos" in cat_json
    assert cat_json["total"] >= 1

    res_cat_txt = runner.invoke(cli_main, ["consumidor", "aneel-tarifas", "--uf", "SP"])
    assert res_cat_txt.exit_code == 0
    assert "Nota A4:" in res_cat_txt.output
    assert "interm. antes=" in res_cat_txt.output

    monkeypatch.setenv("DIREITOS_BR_ANEEL_DATA_DIR", str(tmp_path / "missing"))
    res_miss = runner.invoke(cli_main, ["consumidor", "aneel-tarifas", "--uf", "SP"])
    assert res_miss.exit_code != 0


def test_http_endpoints_openapi_and_503_when_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    app = create_http_app()
    with TestClient(app) as client:
        # OpenAPI discovery
        spec = client.get("/openapi.json").json()
        assert "/api/v1/consumidor/aneel/tarifa-branca" in spec["paths"]
        assert "/api/v1/consumidor/aneel/catalogo/status" in spec["paths"]
        assert "/api/v1/consumidor/aneel/tarifas" in spec["paths"]

        # Retrocompatibilidade /api/v1/consumidor/aneel
        r_old = client.post(
            "/api/v1/consumidor/aneel",
            json={"tipo_ocorrencia": "dano_eletrico_pid", "dias_desde_dano": 10},
        )
        assert r_old.status_code == 200

        # POST tarifa-branca (200 e 422 Zero-PII)
        r_tb = client.post(
            "/api/v1/consumidor/aneel/tarifa-branca",
            json={
                "consumo_mensal_kwh": "300",
                "tarifa_convencional_kwh": "0.70",
                "tarifa_ponta_kwh": "1.40",
                "tarifa_intermediario_kwh": "0.90",
                "tarifa_fora_ponta_kwh": "0.55",
            },
        )
        assert r_tb.status_code == 200
        assert r_tb.json()["elegivel_tarifa_branca"] is True

        r_tb_pii = client.post(
            "/api/v1/consumidor/aneel/tarifa-branca",
            json={"consumo_mensal_kwh": "300", "cpf": "12345678901"},
        )
        assert r_tb_pii.status_code == 422
        assert "12345678901" not in r_tb_pii.text

        # GET status (sem vazar path de disco)
        r_st = client.get("/api/v1/consumidor/aneel/catalogo/status")
        assert r_st.status_code == 200
        assert r_st.json()["disponivel"] is True
        assert r_st.json()["data_dir"] == "[local]"

        # GET tarifas 200 / 400 / 404 (incl. M-119 notas e M-122 sem eco de CNPJ bruto)
        r_sp = client.get("/api/v1/consumidor/aneel/tarifas?uf=SP")
        assert r_sp.status_code == 200
        assert "nota_tributos" in r_sp.json() and "nota_cde" in r_sp.json()
        assert client.get("/api/v1/consumidor/aneel/tarifas").status_code == 400
        assert client.get("/api/v1/consumidor/aneel/tarifas?uf=XX").status_code == 400
        r_bad_cnpj = client.get("/api/v1/consumidor/aneel/tarifas?cnpj=98765432100")
        assert r_bad_cnpj.status_code == 400
        assert "98765432100" not in r_bad_cnpj.text
        assert (
            client.get("/api/v1/consumidor/aneel/tarifas?sigla=INEXISTENTE_XYZ").status_code == 404
        )

        # 503 quando catálogo ausente
        monkeypatch.setenv("DIREITOS_BR_ANEEL_DATA_DIR", str(tmp_path / "missing"))
        r_503 = client.get("/api/v1/consumidor/aneel/tarifas?uf=SP")
        assert r_503.status_code == 503
        assert r_503.json()["error"] == "catalog_unavailable"


def test_mcp_aneel_conditional_with_and_without_catalog(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async def _check() -> None:
        # Com catálogo presente no repo
        monkeypatch.delenv("DIREITOS_BR_ANEEL_DATA_DIR", raising=False)
        srv_with = create_mcp_server(domains=["consumidor"])
        async with Client(srv_with) as cli:
            names = {t.name for t in (await cli.list_tools()).tools}
            assert names == set(CONSUMIDOR_TOOL_NAMES) | set(CONSUMIDOR_CATALOG_TOOL_NAMES)
            uris = {str(r.uri) for r in (await cli.list_resources()).resources}
            assert "direitos://consumidor/aneel/catalogo/status" in uris

        # Sem catálogo
        monkeypatch.setenv("DIREITOS_BR_ANEEL_DATA_DIR", str(tmp_path / "no-aneel"))
        srv_without = create_mcp_server(domains=["consumidor"])
        async with Client(srv_without) as cli:
            names = {t.name for t in (await cli.list_tools()).tools}
            assert names == set(CONSUMIDOR_TOOL_NAMES)
            uris = {str(r.uri) for r in (await cli.list_resources()).resources}
            assert "direitos://consumidor/aneel/catalogo/status" not in uris

    anyio.run(_check)


def test_bot_eval_aneel_renders_with_prodist_compatible_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import direitos_br.bot.flows_domains as fd

    res = run_aneel_energia(
        AneelEnergiaInput(
            tipo_ocorrencia="interrupcao_continuidade",
            compensacao_prodist=ProdistCompensacaoInput(
                dic_apurado_horas=Decimal("20"),
                dic_limite_horas=Decimal("10"),
                eusdb_medio_brl=Decimal("60.00"),
            ),
        ),
        reference_date=date(2026, 6, 15),
    )
    assert res.calculo_compensacao is not None
    assert res.calculo_compensacao.total_compensacao_estimada_brl > Decimal("0.00")
    monkeypatch.setattr(fd, "run_aneel_energia", lambda *_args, **_kw: res)
    txt = _eval_aneel(
        {
            "ocorrencia": "interrupcao_continuidade",
            "zona": "urbana",
            "medida": Decimal("30.0"),
        },
        date(2026, 6, 15),
    )
    assert "Crédito estimado PRODIST:" in txt


def test_node_load_aneel_catalog_integrity_and_guards() -> None:
    node_bin = shutil.which("node")
    assert node_bin is not None
    harness = (
        f"import fs from 'node:fs';\n"
        f"import path from 'node:path';\n"
        f"import {{ loadAneelCatalog, validateAneelManifest }} from "
        f"{(WEB_DIR / 'app' / 'aneel-catalog.js').as_uri()!r};\n"
        f"const dataDir = {str(ANEEL_DATA_DIR)!r};\n"
        "const manifestRaw = fs.readFileSync(path.join(dataDir, 'manifest.json'), 'utf8');\n"
        "const manifest = JSON.parse(manifestRaw);\n"
        "const gzBytes = fs.readFileSync(path.join(dataDir, manifest.archive_filename));\n"
        "const makeFetch = (mObj, bytes) => async (url) => {\n"
        "  if (url.endsWith('manifest.json')) {\n"
        "    return new Response(JSON.stringify(mObj), { status: 200, "
        "headers: { 'Content-Type': 'application/json' } });\n"
        "  }\n"
        "  return new Response(bytes, { status: 200, "
        "headers: { 'Content-Type': 'application/gzip' } });\n"
        "};\n"
        "const out = {};\n"
        "const cat = await loadAneelCatalog({ baseUrl: 'https://example.test/data/aneel/', "
        "cacheName: '', fetchImpl: makeFetch(manifest, gzBytes) });\n"
        "out.okCount = cat.distribuidoras.length;\n"
        "try { await loadAneelCatalog({ baseUrl: 'https://example.test/data/aneel/', "
        "cacheName: '', fetchImpl: makeFetch({ ...manifest, archive_sha256: '0'.repeat(64) }, "
        "gzBytes) }); out.badHashBlocked = false; } catch { out.badHashBlocked = true; }\n"
        "try { validateAneelManifest({ ...manifest, archive_bytes: 300000 }); "
        "out.badBytesBlocked = false; } catch { out.badBytesBlocked = true; }\n"
        "try { validateAneelManifest({ ...manifest, archive_filename: '../evil.gz' }); "
        "out.badTraversalBlocked = false; } catch { out.badTraversalBlocked = true; }\n"
        "try { validateAneelManifest({ ...manifest, json_bytes: 3 * 1024 * 1024 }); "
        "out.badJsonBytesBlocked = false; } catch { out.badJsonBytesBlocked = true; }\n"
        "try { validateAneelManifest({ ...manifest, total_distribuidoras: '102' }); "
        "out.badTypeBlocked = false; } catch { out.badTypeBlocked = true; }\n"
        "try { await loadAneelCatalog({ baseUrl: 'https://example.test/data/aneel/', "
        "cacheName: '', fetchImpl: makeFetch({ ...manifest, total_distribuidoras: 99999 }, "
        "gzBytes) }); out.badCountBlocked = false; } catch { out.badCountBlocked = true; }\n"
        "process.stdout.write(JSON.stringify(out));\n"
    )
    proc = subprocess.run(
        [node_bin, "--input-type=module", "-e", harness],
        text=True,
        capture_output=True,
        check=True,
    )
    res = json.loads(proc.stdout)
    assert res["okCount"] >= 90
    assert res["badHashBlocked"] is True
    assert res["badBytesBlocked"] is True
    assert res["badTraversalBlocked"] is True
    assert res["badJsonBytesBlocked"] is True
    assert res["badTypeBlocked"] is True
    assert res["badCountBlocked"] is True
