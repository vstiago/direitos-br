"""Testes da janela de descontinuação (1 minor release) do domínio `saude` -> `saude-br`."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import pytest
from click.testing import CliRunner
from starlette.testclient import TestClient

from direitos_br import cli
from direitos_br.domains.saude.catalog import (
    AnvisaGenericosInput,
    CnesUnidadesInput,
    SaudeCatalogUnavailableError,
    query_anvisa_genericos,
    query_cnes_unidades,
    sync_saude_catalog,
)
from direitos_br.domains.saude.engine import (
    run_falta_sus,
    run_farmacia_popular,
    run_rename_componente,
)
from direitos_br.domains.saude.mcp_tools import SAUDE_DOMAIN_SPEC, SAUDE_TOOL_NAMES
from direitos_br.domains.saude.models import FaltaSusInput, FarmaciaPopularInput, RenameInput
from direitos_br.http_app import create_http_app
from direitos_br.mcp_server import create_mcp_server


def test_python_saude_functions_emit_deprecation_warning(tmp_path: Path) -> None:
    ref = date(2026, 10, 15)
    with pytest.warns(DeprecationWarning, match="saude-br"):
        res_fp = run_farmacia_popular(FarmaciaPopularInput(), reference_date=ref)
    assert res_fp.versao_parametros == "2026-10"

    with pytest.warns(DeprecationWarning, match="saude-br"):
        res_ren = run_rename_componente(RenameInput(), reference_date=ref)
    assert res_ren.versao_parametros == "2026-10"

    with pytest.warns(DeprecationWarning, match="saude-br"):
        res_fal = run_falta_sus(FaltaSusInput(), reference_date=ref)
    assert res_fal.versao_parametros == "2026-10"

    missing_db = tmp_path / "missing_saude.sqlite"
    with (
        pytest.warns(DeprecationWarning, match="saude-br"),
        pytest.raises(SaudeCatalogUnavailableError),
    ):
        query_anvisa_genericos(AnvisaGenericosInput(consulta="losartana"), db_path=missing_db)

    with (
        pytest.warns(DeprecationWarning, match="saude-br"),
        pytest.raises(SaudeCatalogUnavailableError),
    ):
        query_cnes_unidades(CnesUnidadesInput(uf="SP"), db_path=missing_db)

    with pytest.warns(DeprecationWarning, match="saude-br"), pytest.raises(FileNotFoundError):
        sync_saude_catalog(local_dir=tmp_path / "nope", target_dir=tmp_path / "out")


def test_cli_saude_writes_deprecation_to_stderr_and_keeps_stdout_json() -> None:
    runner = CliRunner()
    res = runner.invoke(
        cli.main,
        ["saude", "farmacia-popular", "--date", "2026-10-15", "--json"],
    )
    assert res.exit_code == 0, res.output
    parsed = json.loads(res.stdout)
    assert parsed["versao_parametros"] == "2026-10"
    assert "saude-br" in res.stderr
    assert "uvx saude-br mcp" in res.stderr


def test_http_saude_endpoints_include_rfc8594_headers() -> None:
    app = create_http_app(serve_web=False)
    with TestClient(app) as client:
        for path in ("/api/v1/saude/params", "/api/v1/saude/catalogo/status"):
            resp = client.get(path)
            assert resp.status_code == 200
            assert resp.headers.get("deprecation") == "true"
            assert (
                resp.headers.get("link")
                == '<https://vstiago.github.io/saude-br/>; rel="successor-version"'
            )


def test_mcp_saude_metadata_mentions_saude_br_and_keeps_tool_names() -> None:
    import asyncio

    assert "saude-br" in SAUDE_DOMAIN_SPEC.description
    assert "uvx saude-br mcp" in SAUDE_DOMAIN_SPEC.description

    server = create_mcp_server(domains=["saude"])
    tools = asyncio.run(server.list_tools())
    by_name = {tool.name: tool for tool in tools}
    assert set(SAUDE_TOOL_NAMES).issubset(by_name.keys())
    for tool_name in SAUDE_TOOL_NAMES:
        assert "saude-br" in (by_name[tool_name].description or "")


def test_web_saude_panels_have_migration_banner_without_target_blank() -> None:
    html_text = (Path(__file__).resolve().parents[1] / "web" / "index.html").read_text(
        encoding="utf-8"
    )
    for group in ("farmacia_popular", "rename", "falta_sus"):
        match = re.search(
            rf'<div data-saude-group="{group}"[^>]*>\s*<aside[^>]*>(.*?)</aside>',
            html_text,
            flags=re.DOTALL,
        )
        assert match is not None, f"Banner ausente em data-saude-group={group}"
        banner = match.group(1)
        assert "https://vstiago.github.io/saude-br/" in banner
        assert "target=" not in banner
        assert "zero-pii" not in banner.lower()
