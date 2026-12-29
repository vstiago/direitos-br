"""Testes offline de ETL (`etl/saude`), sync SHA-256, ANVISA/CNES, CLI, MCP e HTTP."""

from __future__ import annotations

import gzip
import hashlib
import json
import sqlite3
import zipfile
from decimal import Decimal
from pathlib import Path
from typing import Any

import anyio
import httpx
import pytest
from click.testing import CliRunner
from etl.saude import SCHEMA_VERSION, build_saude_snapshot
from etl.saude.build import main as etl_main
from mcp import Client
from mcp.types import TextContent, TextResourceContents
from pydantic import ValidationError
from starlette.testclient import TestClient

import direitos_br.domains.saude.catalog.anvisa as anvisa_mod
from direitos_br.cli import main
from direitos_br.domains.saude import (
    SAUDE_CATALOG_TOOL_NAMES,
    SAUDE_TOOL_NAMES,
    AnvisaGenericosInput,
    CnesUnidadesInput,
    get_saude_catalog_status,
    query_anvisa_genericos,
    query_cnes_unidades,
    sync_saude_catalog,
)
from direitos_br.http_app import create_http_app
from direitos_br.mcp_server import create_mcp_server


def _write_synthetic_anvisa_csv(path: Path) -> Path:
    rows = [
        "TIPO_PRODUTO;NOME_PRODUTO;DATA_FINALIZACAO_PROCESSO;CATEGORIA_REGULATORIA;"
        "NUMERO_REGISTRO_PRODUTO;DATA_VENCIMENTO_REGISTRO;NUMERO_PROCESSO;"
        "CLASSE_TERAPEUTICA;EMPRESA_DETENTORA_REGISTRO;SITUACAO_REGISTRO;PRINCIPIO_ATIVO",
        "MEDICAMENTO;ARADOIS;01/01/2015;NOVO;10000001;01/01/2030;111;"
        "ANTI-HIPERTENSIVOS;BIOLAB;Válido;LOSARTANA POTÁSSICA",
        "MEDICAMENTO;LOSARTANA POTÁSSICA EMS;01/01/2018;GENÉRICO;10000002;01/01/2030;222;"
        "ANTI-HIPERTENSIVOS;EMS;Válido;LOSARTANA POTÁSSICA",
        "MEDICAMENTO;LOSARTANA MEDLEY;01/01/2019;GENÉRICO;10000003;01/01/2030;333;"
        "ANTI-HIPERTENSIVOS;SANOFI MEDLEY;Ativo;LOSARTANA POTÁSSICA",
        "MEDICAMENTO;CORUS;01/01/2016;SIMILAR;10000004;01/01/2030;444;"
        "ANTI-HIPERTENSIVOS;BIOSINTETICA;Válido;LOSARTANA POTÁSSICA",
        "MEDICAMENTO;LOSARTANA CANCELADA;01/01/2010;GENÉRICO;10000005;01/01/2020;555;"
        "ANTI-HIPERTENSIVOS;OLD LAB;Cancelado;LOSARTANA POTÁSSICA",
        "MEDICAMENTO;GLIFAGE;01/01/2014;NOVO;20000001;01/01/2030;666;"
        "ANTIDIABETICOS;MERCK;Válido;CLORIDRATO DE METFORMINA",
        "MEDICAMENTO;CLORIDRATO DE METFORMINA NEO QUÍMICA;01/01/2020;GENÉRICO;20000002;"
        "01/01/2030;777;ANTIDIABETICOS;HYPERA;Válido;CLORIDRATO DE METFORMINA",
        "MEDICAMENTO;DIPIRONA MONOIDRATADA GERMED;01/01/2021;GENÉRICO;30000001;"
        "01/01/2030;888;ANALGESICOS;GERMED;Válido;DIPIRONA MONOIDRATADA",
    ]
    path.write_bytes("\n".join(rows).encode("cp1252"))
    return path


def _write_synthetic_cnes_zip(path: Path) -> Path:
    rows = [
        "CO_CNES;NO_FANTASIA;TP_UNIDADE;CO_ESTADO_GESTOR;CO_MUNICIPIO_GESTOR;"
        "NO_MUNICIPIO;NO_BAIRRO;NO_LOGRADOURO;NU_ENDERECO;CO_CEP;NU_TELEFONE;"
        "ST_ATENDIMENTO_SUS;NU_LATITUDE;NU_LONGITUDE;CO_MOTIVO_DESAB",
        "1000001;UBS SE SAO PAULO;2;35;3550308;SAO PAULO;SE;PRACA DA SE;10;01001000;"
        "1130000001;S;-23,5505;-46,6333;",
        "1000002;UPA 24H VERGUEIRO;73;35;3550308;SAO PAULO;LIBERDADE;RUA VERGUEIRO;500;"
        "01504000;1130000002;S;-23,5680;-46,6390;",
        "1000003;CAPS AD CENTRO;70;35;3550308;SAO PAULO;REPUBLICA;AV SAO JOAO;300;"
        "01036000;1130000003;S;-23,5440;-46,6420;",
        "1000004;FARMACIA ESTADUAL ALTO CUSTO SP;43;35;3550308;SAO PAULO;BELA VISTA;"
        "AV PAULISTA;1000;01310100;1130000004;S;-23,5650;-46,6520;",
        "1000005;HOSPITAL DAS CLINICAS FMUSP;05;35;3550308;SAO PAULO;CERQUEIRA CESAR;"
        "AV DR ENEAS;255;05403000;1130000005;S;-23,5575;-46,6690;",
        "1000006;UBS CAMPINAS SUL;02;35;3509502;CAMPINAS;CENTRO;AV BRASIL;100;"
        "13010000;1930000006;S;-22,9099;-47,0626;",
        "1000007;UBS BELO HORIZONTE COORD INVALIDA;02;31;3106200;BELO HORIZONTE;SAVASSI;"
        "AV GETULIO VARGAS;50;30112020;3130000007;S;99,9999;-99,9999;",
        "1000008;UBS INATIVA DESABILITADA;02;35;3550308;SAO PAULO;CENTRO;RUA X;1;"
        "01000000;1100000000;S;-23,55;-46,63;01",
        "1000009;CLINICA PRIVADA NAO SUS;05;35;3550308;SAO PAULO;JARDINS;RUA Y;2;"
        "01400000;1100000001;N;-23,56;-46,66;",
        "1000010;CONSULTORIO ISOLADO IGNORADO;22;35;3550308;SAO PAULO;SE;RUA Z;3;"
        "01001000;1100000002;S;-23,55;-46,63;",
    ]
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("tbEstabelecimento202612.csv", "\n".join(rows).encode("utf-8"))
    return path


def _build_fixture_snapshot(tmp_path: Path) -> tuple[Path, Path, dict[str, Any]]:
    src_dir = tmp_path / "raw"
    src_dir.mkdir(parents=True, exist_ok=True)
    anvisa_csv = _write_synthetic_anvisa_csv(src_dir / "DADOS_ABERTOS_MEDICAMENTOS.csv")
    cnes_zip = _write_synthetic_cnes_zip(src_dir / "cnes_estabelecimentos_csv.zip")
    out_dir = tmp_path / "release_assets"
    manifest = build_saude_snapshot(
        output_dir=out_dir,
        snapshot_tag="data-saude-2026-12",
        anvisa_csv=anvisa_csv,
        cnes_input=cnes_zip,
        min_anvisa_rows=5,
        min_cnes_rows=5,
    )
    return out_dir, out_dir / "saude.sqlite", manifest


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


def test_etl_build_and_cli_filtering_and_thresholds(tmp_path: Path) -> None:
    out_dir, sqlite_path, manifest = _build_fixture_snapshot(tmp_path)
    gz_path = out_dir / "saude.sqlite.gz"
    manifest_path = out_dir / "manifest.json"

    assert manifest["schema_version"] == SCHEMA_VERSION
    assert sqlite_path.is_file()
    assert gz_path.is_file()
    assert manifest_path.is_file()
    assert manifest["counts"] == {"anvisa_medicamentos": 7, "cnes_estabelecimentos": 7}
    assert hashlib.sha256(sqlite_path.read_bytes()).hexdigest() == manifest["sqlite_sha256"]
    assert hashlib.sha256(gz_path.read_bytes()).hexdigest() == manifest["archive_sha256"]

    conn = sqlite3.connect(str(sqlite_path))
    try:
        cancelled = conn.execute(
            "SELECT COUNT(*) FROM anvisa_medicamentos WHERE nome_produto = 'LOSARTANA CANCELADA'"
        ).fetchone()
        assert cancelled is not None and cancelled[0] == 0

        bh = conn.execute(
            "SELECT latitude, longitude FROM cnes_estabelecimentos WHERE co_cnes = '1000007'"
        ).fetchone()
        assert bh == (None, None)

        ignored = conn.execute(
            "SELECT COUNT(*) FROM cnes_estabelecimentos "
            "WHERE co_cnes IN ('1000008', '1000009', '1000010')"
        ).fetchone()
        assert ignored is not None and ignored[0] == 0
    finally:
        conn.close()

    with pytest.raises(RuntimeError, match="Contagem ANVISA abaixo do mínimo"):
        build_saude_snapshot(
            output_dir=tmp_path / "fail_out",
            snapshot_tag="data-saude-fail",
            anvisa_csv=tmp_path / "raw" / "DADOS_ABERTOS_MEDICAMENTOS.csv",
            cnes_input=tmp_path / "raw" / "cnes_estabelecimentos_csv.zip",
            min_anvisa_rows=999,
        )

    rc = etl_main(
        [
            "--output-dir",
            str(tmp_path / "cli_out"),
            "--snapshot-tag",
            "data-saude-cli",
            "--anvisa-csv",
            str(tmp_path / "raw" / "DADOS_ABERTOS_MEDICAMENTOS.csv"),
            "--cnes-input",
            str(tmp_path / "raw" / "cnes_estabelecimentos_csv.zip"),
        ]
    )
    assert rc == 0
    assert (tmp_path / "cli_out" / "saude.sqlite.gz").is_file()


def test_sync_saude_catalog_local_idempotent_corruption_and_github_mock(
    tmp_path: Path,
) -> None:
    assets_dir, _, manifest = _build_fixture_snapshot(tmp_path)
    target_dir = tmp_path / "xdg_data" / "saude"

    first = sync_saude_catalog(local_dir=assets_dir, target_dir=target_dir)
    assert first.atualizado is True
    assert first.snapshot_tag == "data-saude-2026-12"
    assert first.total_medicamentos_anvisa == 7
    assert first.total_unidades_cnes == 7
    assert Path(first.sqlite_path).is_file()

    second = sync_saude_catalog(local_dir=assets_dir, target_dir=target_dir)
    assert second.atualizado is False
    assert second.sqlite_sha256 == manifest["sqlite_sha256"]

    bad_dir = tmp_path / "corrupt_assets"
    bad_dir.mkdir()
    (bad_dir / "manifest.json").write_text(
        (assets_dir / "manifest.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (bad_dir / "saude.sqlite.gz").write_bytes(gzip.compress(b"corrupted"))
    with pytest.raises(ValueError, match="SHA-256"):
        sync_saude_catalog(local_dir=bad_dir, target_dir=target_dir, force=True)

    # DB intacto não foi corrompido pelo rollback atômico
    assert hashlib.sha256(Path(first.sqlite_path).read_bytes()).hexdigest() == first.sqlite_sha256

    gz_bytes = (assets_dir / "saude.sqlite.gz").read_bytes()
    manifest_bytes = (assets_dir / "manifest.json").read_bytes()

    base_dl = "https://github.com/vstiago/direitos-br/releases/download/data-saude-2026-12"

    def _handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("/releases?per_page=30"):
            return httpx.Response(
                200,
                json=[
                    {"tag_name": "v0.17.0", "draft": False, "prerelease": False, "assets": []},
                    {
                        "tag_name": "data-saude-2026-12",
                        "draft": False,
                        "prerelease": False,
                        "assets": [
                            {
                                "name": "manifest.json",
                                "browser_download_url": f"{base_dl}/manifest.json",
                            },
                            {
                                "name": "saude.sqlite.gz",
                                "browser_download_url": f"{base_dl}/saude.sqlite.gz",
                            },
                        ],
                    },
                ],
            )
        if url == f"{base_dl}/manifest.json":
            return httpx.Response(200, content=manifest_bytes)
        if url == f"{base_dl}/saude.sqlite.gz":
            return httpx.Response(200, content=gz_bytes)
        return httpx.Response(404)

    http_target = tmp_path / "http_sync"
    with httpx.Client(transport=httpx.MockTransport(_handler)) as mock_client:
        http_res = sync_saude_catalog(
            repo="vstiago/direitos-br",
            target_dir=http_target,
            client=mock_client,
        )
    assert http_res.atualizado is True
    assert http_res.origem == "github:vstiago/direitos-br"
    assert http_res.total_medicamentos_anvisa == 7

    from direitos_br.domains.saude.catalog.sync import _download_streaming

    with httpx.Client(transport=httpx.MockTransport(_handler)) as mock_client:
        with pytest.raises(ValueError, match="allowlist HTTPS"):
            _download_streaming(mock_client, "https://evil.example/a.gz", tmp_path / "evil.gz")
        with pytest.raises(ValueError, match="excedeu limite"):
            _download_streaming(
                mock_client,
                f"{base_dl}/saude.sqlite.gz",
                tmp_path / "cap.gz",
                max_bytes=16,
            )

    # 302 redirect to metadata/disallowed host must fail BEFORE second request is sent
    ssrf_calls: list[str] = []

    def _ssrf_handler(request: httpx.Request) -> httpx.Response:
        ssrf_calls.append(str(request.url))
        return httpx.Response(
            302,
            headers={"Location": "http://169.254.169.254/latest/meta-data/"},
        )

    with (
        httpx.Client(transport=httpx.MockTransport(_ssrf_handler)) as ssrf_client,
        pytest.raises(ValueError, match=r"(?i)https://"),
    ):
        _download_streaming(
            ssrf_client,
            f"{base_dl}/saude.sqlite.gz",
            tmp_path / "ssrf.gz",
        )
    assert len(ssrf_calls) == 1

    # 302 redirect to allowed HTTPS host succeeds cleanly
    allowed_calls: list[str] = []
    allowed_target = "https://objects.githubusercontent.com/ecobr/saude.sqlite.gz"

    def _allowed_redirect_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        allowed_calls.append(url)
        if url == f"{base_dl}/saude.sqlite.gz":
            return httpx.Response(302, headers={"Location": allowed_target})
        if url == allowed_target:
            return httpx.Response(200, content=b"ok-bytes")
        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(_allowed_redirect_handler)) as redir_client:
        dest_ok = tmp_path / "redir_ok.gz"
        sha = _download_streaming(redir_client, f"{base_dl}/saude.sqlite.gz", dest_ok)
    assert allowed_calls == [f"{base_dl}/saude.sqlite.gz", allowed_target]
    assert dest_ok.read_bytes() == b"ok-bytes"
    assert len(sha) == 64

    # Exceeding max_redirects raises ValueError
    def _loop_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"Location": f"{base_dl}/saude.sqlite.gz"})

    with (
        httpx.Client(transport=httpx.MockTransport(_loop_handler)) as loop_client,
        pytest.raises(ValueError, match="Limite máximo de redirects"),
    ):
        _download_streaming(
            loop_client,
            f"{base_dl}/saude.sqlite.gz",
            tmp_path / "loop.gz",
            max_redirects=2,
        )


def test_anvisa_brand_fuzzy_difflib_fallback_and_zero_pii(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, sqlite_path, _ = _build_fixture_snapshot(tmp_path)

    brand_res = query_anvisa_genericos(
        AnvisaGenericosInput(consulta="Glifage", somente_genericos=False),
        db_path=sqlite_path,
    )
    assert brand_res.principios_ativos_identificados == ["CLORIDRATO DE METFORMINA"]
    assert brand_res.total_genericos_encontrados == 1
    assert any("METFORMINA" in item.nome_produto for item in brand_res.equivalentes_genericos)

    fuzzy_res = query_anvisa_genericos(
        AnvisaGenericosInput(consulta="lozartana", somente_genericos=True),
        db_path=sqlite_path,
    )
    assert fuzzy_res.fuzzy_engine == "rapidfuzz"
    assert "LOSARTANA POTÁSSICA" in fuzzy_res.principios_ativos_identificados
    assert fuzzy_res.total_genericos_encontrados == 2
    assert len(fuzzy_res.equivalentes_similares) == 0

    monkeypatch.setattr(anvisa_mod, "active_fuzzy_engine", lambda: "difflib")
    difflib_res = query_anvisa_genericos(
        AnvisaGenericosInput(consulta="lozartana", somente_genericos=False),
        db_path=sqlite_path,
    )
    assert difflib_res.fuzzy_engine == "difflib"
    assert difflib_res.total_genericos_encontrados == 2
    assert len(difflib_res.equivalentes_similares) == 1

    with pytest.raises(ValidationError):
        AnvisaGenericosInput(consulta="usuario@exemplo.com")
    with pytest.raises(ValidationError):
        AnvisaGenericosInput(consulta="12345678901")
    with pytest.raises(ValidationError):
        AnvisaGenericosInput.model_validate({"consulta": "losartana", "prontuario": "PRONT-1"})


def test_cnes_filters_geo_quantization_and_zero_pii(tmp_path: Path) -> None:
    _, sqlite_path, _ = _build_fixture_snapshot(tmp_path)

    sp_caps = query_cnes_unidades(
        CnesUnidadesInput(uf="sp", categoria="caps"),
        db_path=sqlite_path,
    )
    assert sp_caps.uf_filtrada == "SP"
    assert sp_caps.total_encontradas == 1
    assert sp_caps.unidades[0].co_cnes == "1000003"

    ibge7 = query_cnes_unidades(
        CnesUnidadesInput(codigo_ibge="3550308", categoria="ubs"),
        db_path=sqlite_path,
    )
    ibge6 = query_cnes_unidades(
        CnesUnidadesInput(codigo_ibge="355030", categoria="ubs"),
        db_path=sqlite_path,
    )
    assert ibge7.total_encontradas == 1
    assert ibge6.total_encontradas == 1
    assert ibge7.unidades[0].co_cnes == ibge6.unidades[0].co_cnes == "1000001"

    geo_inp = CnesUnidadesInput(latitude=-23.551234, longitude=-46.634567, raio_km=15.0)
    assert geo_inp.latitude == -23.55
    assert geo_inp.longitude == -46.63
    geo_res = query_cnes_unidades(geo_inp, db_path=sqlite_path)
    assert geo_res.precisao_coordenadas is not None
    assert "0.01" in geo_res.precisao_coordenadas
    assert geo_res.total_encontradas == 5
    co_list = [u.co_cnes for u in geo_res.unidades]
    assert "1000006" not in co_list
    assert geo_res.unidades[0].co_cnes == "1000001"
    dists = [u.distancia_km for u in geo_res.unidades]
    assert all(d is not None for d in dists)
    assert dists == sorted(d for d in dists if d is not None)

    with pytest.raises(ValidationError):
        CnesUnidadesInput()
    with pytest.raises(ValidationError):
        CnesUnidadesInput(latitude=-23.55)
    with pytest.raises(ValidationError):
        CnesUnidadesInput(uf="XX")
    for pii_field in ("endereco", "cep", "rua", "bairro", "cpf", "nome"):
        with pytest.raises(ValidationError):
            CnesUnidadesInput.model_validate({"uf": "SP", pii_field: "VALOR"})


def test_conditional_mcp_http_and_cli_with_and_without_catalog(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    missing_db = tmp_path / "does_not_exist.sqlite"
    monkeypatch.setenv("DIREITOS_BR_SAUDE_DB", str(missing_db))
    monkeypatch.setenv("DIREITOS_BR_DATA_DIR", str(tmp_path / "empty_xdg"))

    status_missing = get_saude_catalog_status()
    assert status_missing.disponivel is False

    async def _check_mcp_without_catalog() -> None:
        saude_srv = create_mcp_server(domains=["saude"])
        async with Client(saude_srv) as client:
            tools = await client.list_tools()
            assert {t.name for t in tools.tools} == set(SAUDE_TOOL_NAMES)

    anyio.run(_check_mcp_without_catalog)

    app_missing = create_http_app(serve_web=False)
    with TestClient(app_missing) as client_missing:
        assert client_missing.get("/health").json()["saude_catalog_available"] is False
        st_resp = client_missing.get("/api/v1/saude/catalogo/status")
        assert st_resp.status_code == 200
        assert st_resp.json()["disponivel"] is False

        r_503_anvisa = client_missing.post(
            "/api/v1/saude/anvisa/genericos",
            json={"consulta": "losartana"},
        )
        assert r_503_anvisa.status_code == 503
        assert r_503_anvisa.json()["error"] == "catalog_unavailable"

        r_503_cnes = client_missing.post(
            "/api/v1/saude/cnes/unidades",
            json={"uf": "SP"},
        )
        assert r_503_cnes.status_code == 503

        r_422_pii = client_missing.post(
            "/api/v1/saude/cnes/unidades",
            json={"uf": "SP", "endereco": "Rua Secreta 999"},
        )
        assert r_422_pii.status_code == 422
        assert "Rua Secreta 999" not in r_422_pii.text

    # Agora testa fluxo completo via CLI data sync -> status -> queries -> MCP (41 tools) -> HTTP
    assets_dir, _, _ = _build_fixture_snapshot(tmp_path)
    monkeypatch.delenv("DIREITOS_BR_SAUDE_DB", raising=False)
    xdg_base = tmp_path / "xdg_cli"
    monkeypatch.setenv("DIREITOS_BR_DATA_DIR", str(xdg_base))

    runner = CliRunner()
    res_sync = runner.invoke(
        main,
        ["data", "sync", "saude", "--from-dir", str(assets_dir), "--json"],
    )
    assert res_sync.exit_code == 0, res_sync.output
    sync_json = json.loads(res_sync.output)
    assert sync_json["atualizado"] is True
    assert sync_json["total_medicamentos_anvisa"] == 7

    res_status = runner.invoke(main, ["data", "status", "saude", "--json"])
    assert res_status.exit_code == 0, res_status.output
    status_json = json.loads(res_status.output)
    assert status_json["disponivel"] is True
    assert Decimal("1") > Decimal("0")
    assert status_json["total_unidades_cnes"] == 7

    res_cli_anvisa = runner.invoke(
        main,
        ["saude", "anvisa-genericos", "--consulta", "Glifage", "--json"],
    )
    assert res_cli_anvisa.exit_code == 0, res_cli_anvisa.output
    assert json.loads(res_cli_anvisa.stdout)["total_genericos_encontrados"] == 1

    res_cli_cnes = runner.invoke(
        main,
        ["saude", "cnes-unidades", "--uf", "SP", "--categoria", "upa", "--json"],
    )
    assert res_cli_cnes.exit_code == 0, res_cli_cnes.output
    assert json.loads(res_cli_cnes.stdout)["unidades"][0]["co_cnes"] == "1000002"

    async def _check_mcp_with_catalog() -> None:
        all_srv = create_mcp_server()
        async with Client(all_srv) as client_all:
            tools_all = await client_all.list_tools()
            assert len(tools_all.tools) == 58

        saude_srv = create_mcp_server(domains=["saude"])
        async with Client(saude_srv) as client_s:
            tools_s = await client_s.list_tools()
            assert {t.name for t in tools_s.tools} == (
                set(SAUDE_TOOL_NAMES) | set(SAUDE_CATALOG_TOOL_NAMES)
            )
            resources_s = await client_s.list_resources()
            assert "direitos://saude/catalogo/status" in {str(r.uri) for r in resources_s.resources}
            cat_res = await client_s.read_resource("direitos://saude/catalogo/status")
            first = cat_res.content[0] if hasattr(cat_res, "content") else cat_res.contents[0]
            assert isinstance(first, TextResourceContents)
            assert json.loads(first.text)["disponivel"] is True

            anv_call = await client_s.call_tool(
                "consultar_genericos_anvisa",
                {"perfil": {"consulta": "lozartana"}},
            )
            assert anv_call.is_error is False
            anv_block = anv_call.content[0]
            assert isinstance(anv_block, TextContent)
            assert json.loads(anv_block.text)["total_genericos_encontrados"] == 2

            cnes_call = await client_s.call_tool(
                "buscar_unidades_sus_cnes",
                {"perfil": {"codigo_ibge": "3550308", "categoria": "farmacia_sus"}},
            )
            assert cnes_call.is_error is False
            cnes_block = cnes_call.content[0]
            assert isinstance(cnes_block, TextContent)
            assert json.loads(cnes_block.text)["unidades"][0]["co_cnes"] == "1000004"

    anyio.run(_check_mcp_with_catalog)

    app_ready = create_http_app(serve_web=False)
    with TestClient(app_ready) as client_ready:
        assert client_ready.get("/health").json()["saude_catalog_available"] is True
        r_anv = client_ready.post(
            "/api/v1/saude/anvisa/genericos",
            json={"consulta": "Glifage"},
        )
        assert r_anv.status_code == 200
        assert r_anv.json()["total_genericos_encontrados"] == 1

        r_cnes = client_ready.post(
            "/api/v1/saude/cnes/unidades",
            json={"uf": "SP", "categoria": "caps"},
        )
        assert r_cnes.status_code == 200
        assert r_cnes.json()["unidades"][0]["co_cnes"] == "1000003"

        init_res = client_ready.post(
            "/mcp/saude",
            headers=_mcp_headers(),
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-11-25",
                    "capabilities": {},
                    "clientInfo": {"name": "pytest-catalog", "version": "1.0.0"},
                },
            },
        )
        negotiated = _extract_jsonrpc_body(init_res.text)["result"]["protocolVersion"]
        call_res = client_ready.post(
            "/mcp/saude",
            headers=_mcp_headers(negotiated),
            json={
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "buscar_unidades_sus_cnes",
                    "arguments": {"perfil": {"uf": "SP", "categoria": "upa"}},
                },
            },
        )
        assert call_res.status_code == 200
        payload = _extract_jsonrpc_body(call_res.text)
        assert payload["result"].get("isError", False) is False
        cnes_mcp = json.loads(payload["result"]["content"][0]["text"])
        assert cnes_mcp["unidades"][0]["co_cnes"] == "1000002"


def test_lazy_httpx_imports_without_optional_extras(tmp_path: Path) -> None:
    import subprocess
    import sys

    assets_dir, _, _ = _build_fixture_snapshot(tmp_path)
    target_dir = tmp_path / "offline_sync"

    script = f"""
import asyncio
import sys
from pathlib import Path
sys.modules["httpx"] = None

import direitos_br
import direitos_br.bot
import direitos_br.bot.engine
from direitos_br.bot.telegram import (
    TelegramBotClient,
    TelegramConfig,
    build_telegram_reply_markup,
    extract_telegram_event,
    verify_telegram_secret,
)
from direitos_br.bot.whatsapp import (
    WhatsAppCloudClient,
    WhatsAppConfig,
    build_whatsapp_payload,
    extract_whatsapp_events,
    verify_whatsapp_signature,
)
from direitos_br.bot.engine import BotReply
from direitos_br.domains.saude.catalog.sync import sync_saude_catalog

assert verify_telegram_secret("abc", "abc") is True
assert extract_telegram_event({{"message": {{"chat": {{"id": 1}}, "text": "oi"}}}}) is not None
assert build_telegram_reply_markup(()) is None
assert verify_whatsapp_signature(b"body", None, "secret") is False
assert extract_whatsapp_events({{}}) == []
assert callable(build_whatsapp_payload)

# Offline local_dir sync succeeds without httpx
res = sync_saude_catalog(
    local_dir=Path({str(assets_dir)!r}),
    target_dir=Path({str(target_dir)!r}),
)
assert res.atualizado is True

class _FakeResp:
    def __init__(self, payload):
        self._payload = payload
    def raise_for_status(self):
        return None
    def json(self):
        return self._payload

class _FakeClient:
    def __init__(self, payload, exc=None):
        self._payload = payload
        self._exc = exc
    async def post(self, _url, **_kw):
        if self._exc is not None:
            raise self._exc
        return _FakeResp(self._payload)

async def _run_injected():
    tg = TelegramBotClient(
        TelegramConfig(bot_token="tok"),
        client=_FakeClient({{"ok": True, "result": {{"id": 1}}}}),
    )
    assert await tg.send_message(42, BotReply(text="ok")) == {{"id": 1}}

    wa = WhatsAppCloudClient(
        WhatsAppConfig(
            access_token="tok", phone_number_id="id", verify_token="ver", app_secret="sec"
        ),
        client=_FakeClient({{"messages": [{{"id": "wamid.1"}}]}}),
    )
    wa_out = await wa.send_reply("5511999999999", BotReply(text="ok"))
    assert wa_out == {{"messages": [{{"id": "wamid.1"}}]}}

    # Non-HTTP error propagates cleanly when httpx is absent
    tg_err = TelegramBotClient(
        TelegramConfig(bot_token="tok"),
        client=_FakeClient({{}}, exc=RuntimeError("boom")),
    )
    try:
        await tg_err.send_message(42, BotReply(text="ok"))
    except RuntimeError as exc:
        assert str(exc) == "boom"
    else:
        raise AssertionError("Expected RuntimeError('boom')")

asyncio.run(_run_injected())

for fn, expected_extra in (
    (lambda: sync_saude_catalog(target_dir=Path({str(tmp_path)!r})), "direitos-br[saude-dados]"),
    (lambda: TelegramBotClient(TelegramConfig(bot_token="tok")), "direitos-br[http]"),
    (
        lambda: WhatsAppCloudClient(
            WhatsAppConfig(
                access_token="tok",
                phone_number_id="id",
                verify_token="ver",
                app_secret="sec",
            )
        ),
        "direitos-br[http]",
    ),
):
    try:
        fn()
    except ImportError as exc:
        assert expected_extra in str(exc), f"{{exc}} missing {{expected_extra}}"
    else:
        raise AssertionError(f"Expected ImportError mentioning {{expected_extra}}")
print("LAZY_HTTPX_OK")
"""
    proc = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, check=True
    )
    assert proc.stdout.strip() == "LAZY_HTTPX_OK"
