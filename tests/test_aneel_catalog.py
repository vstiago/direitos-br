"""Testes do catálogo offline ANEEL (`consumidor/catalog`), integridade SHA-256 e CLI `data`."""

from __future__ import annotations

import ast
import gzip
import hashlib
import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest
from click.testing import CliRunner

from direitos_br.cli import main as cli_main
from direitos_br.data_cli import data_group
from direitos_br.domains.consumidor.catalog import (
    AneelCatalogUnavailableError,
    clear_aneel_catalog_cache,
    find_distribuidora_by_cnpj,
    find_distribuidora_by_sigla,
    get_aneel_catalog_status,
    is_aneel_catalog_available,
    list_distribuidoras_by_uf,
    load_aneel_tarifas,
    sync_aneel_catalog,
)
from direitos_br.domains.saude.catalog.cli import data_group as saude_reexport_data_group

CATALOG_SRC_DIR = Path("src/direitos_br/domains/consumidor/catalog")


def _make_snapshot_dir(
    root: Path,
    *,
    tag: str = "data-aneel-2026-12",
    override_archive_sha: str | None = None,
    override_json_sha: str | None = None,
    override_json_bytes: int | None = None,
    extra_padding_bytes: int = 0,
) -> tuple[Path, dict[str, Any]]:
    root.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {
        "schema_version": 1,
        "dataset": "aneel-tarifas",
        "snapshot_tag": tag,
        "as_of": "2026-12-29",
        "generated_at": "2026-12-29T12:00:00Z",
        "scale_energy": 100_000,
        "scale_demand": 100,
        "bandeiras_ref": {"verde": 0, "amarela": 1885, "vermelha_p1": 4463, "vermelha_p2": 7877},
        "irrigacao_descontos_art186": {
            "regioes": {"demais_regioes": {"grupo_b_pct": 60, "grupo_a_pct": 70}}
        },
        "resumo_nacional": {
            "b1_tusd_mediana": 38421,
            "b1_te_mediana": 29105,
            "b1_total_mediana": 67526,
            "b1_fio_b_mediana": 15230,
            "b1_cde_mediana": 4000,
        },
        "distribuidoras": [
            {
                "id": "33050196000188",
                "sigla": "CPFL-PAULISTA",
                "cnpj": "33050196000188",
                "ufs": ["SP"],
                "reh": "REH 3.310/2026",
                "vigencia_ini": "2026-04-08",
                "vigencia_fim": "2027-04-07",
                "prorrogada": False,
                "b1": {
                    "conv": {"tusd": 38421, "te": 29105},
                    "branca": {
                        "p": {"tusd": 82000, "te": 43000},
                        "i": {"tusd": 54000, "te": 29500},
                        "fp": {"tusd": 31000, "te": 26000},
                    },
                    "fio_b": 15230,
                    "cde": 4000,
                },
                "b2": None,
                "a4": {
                    "verde": {
                        "dem": 2540,
                        "p": {"tusd": 123456, "te": 45000},
                        "fp": {"tusd": 18000, "te": 29000},
                        "fio_b": 6500,
                        "cde": None,
                    },
                    "azul": None,
                },
                "ponta": {
                    "ini": "18:00",
                    "fim": "21:00",
                    "inter_antes_min": 120,
                    "inter_depois_min": 60,
                    "status": "verificado_oficial",
                },
            }
        ],
    }
    if extra_padding_bytes > 0:
        payload["irrigacao_descontos_art186"]["pad"] = "A" * extra_padding_bytes

    raw_json = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    archive_bytes = gzip.compress(raw_json, compresslevel=9, mtime=0)
    archive_path = root / "aneel-tarifas.v1.json.gz"
    archive_path.write_bytes(archive_bytes)

    archive_sha = hashlib.sha256(archive_bytes).hexdigest()
    json_sha = hashlib.sha256(raw_json).hexdigest()
    manifest: dict[str, Any] = {
        "schema_version": 1,
        "dataset": "aneel-tarifas",
        "snapshot_tag": tag,
        "as_of": "2026-12-29",
        "generated_at": "2026-12-29T12:00:00Z",
        "json_filename": "aneel-tarifas.v1.json",
        "archive_filename": "aneel-tarifas.v1.json.gz",
        "json_bytes": override_json_bytes if override_json_bytes is not None else len(raw_json),
        "archive_bytes": len(archive_bytes),
        "json_sha256": override_json_sha or json_sha,
        "archive_sha256": override_archive_sha or archive_sha,
        "semantic_sha256": json_sha,
        "total_distribuidoras": 1,
        "scale_energy": 100_000,
        "scale_demand": 100,
        "license": "ODbL",
    }
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root, manifest


def test_sync_local_queries_lossless_decimal_and_cache(tmp_path: Path) -> None:
    clear_aneel_catalog_cache()
    src_dir, _ = _make_snapshot_dir(tmp_path / "src")
    dest_dir = tmp_path / "installed"

    assert is_aneel_catalog_available(dest_dir) is False
    status_absent = get_aneel_catalog_status(dest_dir)
    assert status_absent.disponivel is False
    with pytest.raises(AneelCatalogUnavailableError):
        load_aneel_tarifas(dest_dir)

    res1 = sync_aneel_catalog(local_dir=src_dir, target_dir=dest_dir)
    assert res1.atualizado is True
    assert res1.total_distribuidoras == 1

    # Reexecução sem mudança é no-op
    res2 = sync_aneel_catalog(local_dir=src_dir, target_dir=dest_dir)
    assert res2.atualizado is False

    # Force reinstala
    res3 = sync_aneel_catalog(local_dir=src_dir, target_dir=dest_dir, force=True)
    assert res3.atualizado is True

    assert is_aneel_catalog_available(dest_dir) is True
    status_ok = get_aneel_catalog_status(dest_dir)
    assert status_ok.disponivel is True
    assert status_ok.snapshot_tag == "data-aneel-2026-12"

    # Consultas por CNPJ (14 dígitos), sigla normalizada e UF
    by_cnpj = find_distribuidora_by_cnpj("33.050.196/0001-88", data_dir=dest_dir)
    assert by_cnpj is not None
    assert by_cnpj.b1 is not None and by_cnpj.b1.conv is not None
    assert by_cnpj.b1.conv.tusd_kwh == Decimal("0.38421")
    assert by_cnpj.b1.conv.te_kwh == Decimal("0.29105")
    assert by_cnpj.b1.conv.total_kwh == Decimal("0.67526")
    assert by_cnpj.b1.fio_b_kwh == Decimal("0.1523")
    assert by_cnpj.a4 is not None and by_cnpj.a4.verde is not None
    assert by_cnpj.a4.verde.dem_kw == Decimal("25.4")
    assert by_cnpj.ponta is not None and by_cnpj.ponta.ini == "18:00"
    assert by_cnpj.ponta.inter_antes_min == 120

    # Zero-PII: rejeita CPF de 11 dígitos
    with pytest.raises(ValueError, match="CPF"):
        find_distribuidora_by_cnpj("123.456.789-01", data_dir=dest_dir)

    by_sigla = find_distribuidora_by_sigla("cpfl paulista", data_dir=dest_dir)
    assert by_sigla is not None and by_sigla.cnpj == "33050196000188"

    sp_list = list_distribuidoras_by_uf("sp", data_dir=dest_dir)
    assert len(sp_list) == 1 and sp_list[0].sigla == "CPFL-PAULISTA"
    assert list_distribuidoras_by_uf("AC", data_dir=dest_dir) == []
    with pytest.raises(ValueError, match="UF"):
        list_distribuidoras_by_uf("XX", data_dir=dest_dir)


def test_sync_rejects_bad_archive_json_sha_and_gzip_limits(tmp_path: Path) -> None:
    bad_arch_dir, _ = _make_snapshot_dir(tmp_path / "bad_arch", override_archive_sha="0" * 64)
    with pytest.raises(ValueError, match="archive_sha256"):
        sync_aneel_catalog(local_dir=bad_arch_dir, target_dir=tmp_path / "dest1")

    bad_json_dir, _ = _make_snapshot_dir(tmp_path / "bad_json", override_json_sha="f" * 64)
    with pytest.raises(ValueError, match="json_sha256"):
        sync_aneel_catalog(local_dir=bad_json_dir, target_dir=tmp_path / "dest2")

    bomb_dir, _ = _make_snapshot_dir(tmp_path / "bomb", extra_padding_bytes=50_000)
    with pytest.raises(ValueError, match="json_bytes"):
        sync_aneel_catalog(
            local_dir=bomb_dir,
            target_dir=tmp_path / "dest3",
            max_json_bytes=10_000,
        )

    with pytest.raises(ValueError, match="archive_bytes"):
        sync_aneel_catalog(
            local_dir=bomb_dir,
            target_dir=tmp_path / "dest4",
            max_archive_bytes=100,
        )


def test_sync_blocks_ssrf_redirects_and_missing_location(tmp_path: Path) -> None:
    manifest_url = (
        "https://github.com/vstiago/direitos-br/releases/download/data-aneel-2026-12/manifest.json"
    )

    def _evil_redirect(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"Location": "https://evil.example/manifest.json"})

    with (
        httpx.Client(transport=httpx.MockTransport(_evil_redirect)) as client,
        pytest.raises(ValueError, match=r"não permitido|allowlist|host"),
    ):
        sync_aneel_catalog(
            manifest_url=manifest_url,
            target_dir=tmp_path / "dest_evil",
            client=client,
        )

    def _missing_location(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302)

    with (
        httpx.Client(transport=httpx.MockTransport(_missing_location)) as client,
        pytest.raises(ValueError, match="Location"),
    ):
        sync_aneel_catalog(
            manifest_url=manifest_url,
            target_dir=tmp_path / "dest_noloc",
            client=client,
        )

    with (
        httpx.Client(transport=httpx.MockTransport(_missing_location)) as http_client,
        pytest.raises(ValueError, match=r"HTTPS|https"),
    ):
        sync_aneel_catalog(
            manifest_url="http://github.com/vstiago/direitos-br/releases/download/x/manifest.json",
            target_dir=tmp_path / "dest_http",
            client=http_client,
        )


def test_click_data_cli_and_reexport_and_isolation(tmp_path: Path) -> None:
    assert saude_reexport_data_group is data_group

    src_dir, _ = _make_snapshot_dir(tmp_path / "src_cli")
    dest_dir = tmp_path / "dest_cli"
    runner = CliRunner()

    sync_res = runner.invoke(
        cli_main,
        [
            "data",
            "sync",
            "aneel",
            "--from-dir",
            str(src_dir),
            "--data-dir",
            str(dest_dir),
            "--json",
        ],
    )
    assert sync_res.exit_code == 0, sync_res.output
    sync_json = json.loads(sync_res.output)
    assert sync_json["atualizado"] is True
    assert sync_json["total_distribuidoras"] == 1

    status_res = runner.invoke(
        cli_main,
        ["data", "status", "aneel", "--data-dir", str(dest_dir), "--json"],
    )
    assert status_res.exit_code == 0, status_res.output
    status_json = json.loads(status_res.output)
    assert status_json["disponivel"] is True
    assert status_json["snapshot_tag"] == "data-aneel-2026-12"

    bad_flag = runner.invoke(cli_main, ["data", "status", "aneel", "--db", "x.sqlite"])
    assert bad_flag.exit_code != 0

    bad_ds = runner.invoke(cli_main, ["data", "status", "inexistente"])
    assert bad_ds.exit_code != 0

    # Zero acoplamento com domains/saude dentro de domains/consumidor/catalog
    for py_file in CATALOG_SRC_DIR.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert "domains.saude" not in alias.name, py_file
            elif isinstance(node, ast.ImportFrom) and node.module is not None:
                assert "domains.saude" not in node.module, py_file


def test_pr98_blockers_traversal_symlink_api_guard_and_corrupted_status(tmp_path: Path) -> None:
    src_dir, manifest = _make_snapshot_dir(tmp_path / "src_sec")

    # Blocker 1: archive_filename / json_filename fora da allowlist exata
    bad_fname_dir = tmp_path / "bad_fname"
    bad_fname_dir.mkdir()
    (bad_fname_dir / "manifest.json").write_text(
        json.dumps({**manifest, "archive_filename": "../evil.gz"}), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="archive_filename"):
        sync_aneel_catalog(local_dir=bad_fname_dir, target_dir=tmp_path / "dest_badf")

    bad_jname_dir = tmp_path / "bad_jname"
    bad_jname_dir.mkdir()
    (bad_jname_dir / "manifest.json").write_text(
        json.dumps({**manifest, "json_filename": "evil/x.json"}), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="json_filename"):
        sync_aneel_catalog(local_dir=bad_jname_dir, target_dir=tmp_path / "dest_badj")

    # Blocker 1: symlink rejeitado em local_dir e no diretório instalado
    sym_dir = tmp_path / "sym_src"
    sym_dir.mkdir()
    (sym_dir / "manifest.json").write_text((src_dir / "manifest.json").read_text(), "utf-8")
    (sym_dir / "aneel-tarifas.v1.json.gz").symlink_to(src_dir / "aneel-tarifas.v1.json.gz")
    with pytest.raises(ValueError, match="symlink"):
        sync_aneel_catalog(local_dir=sym_dir, target_dir=tmp_path / "dest_sym")

    # Blocker 2: repo/tag inválidos com '..' e redirect API para host não confiável
    def _evil_api(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"Location": "https://evil.example/releases"})

    with httpx.Client(transport=httpx.MockTransport(_evil_api)) as api_client:
        with pytest.raises(ValueError, match="Repositório"):
            sync_aneel_catalog(repo="../evil", target_dir=tmp_path / "d1", client=api_client)
        with pytest.raises(ValueError, match="Tag"):
            sync_aneel_catalog(
                repo="vstiago/direitos-br",
                tag="data-aneel-../x",
                target_dir=tmp_path / "d2",
                client=api_client,
            )
        with pytest.raises(ValueError, match=r"não permitido|allowlist|host"):
            sync_aneel_catalog(
                repo="vstiago/direitos-br",
                tag="data-aneel-2026-12",
                target_dir=tmp_path / "d3",
                client=api_client,
            )

    # M-084: manifest instalado corrompido não aciona fast-path atualizado=False
    dest_dir = tmp_path / "dest_m084"
    first = sync_aneel_catalog(local_dir=src_dir, target_dir=dest_dir)
    assert first.atualizado is True
    (dest_dir / "manifest.json").write_text("{corrompido", encoding="utf-8")
    # M-082: status diferencia corrompido vs ausente e exibe ODbL (ANEEL) quando íntegro
    st_bad = get_aneel_catalog_status(dest_dir)
    assert st_bad.disponivel is False and st_bad.erro_integridade is not None
    runner = CliRunner()
    bad_cli = runner.invoke(cli_main, ["data", "status", "aneel", "--data-dir", str(dest_dir)])
    assert "corrompido" in bad_cli.output

    repaired = sync_aneel_catalog(local_dir=src_dir, target_dir=dest_dir)
    assert repaired.atualizado is True
    ok_cli = runner.invoke(cli_main, ["data", "status", "aneel", "--data-dir", str(dest_dir)])
    assert "ODbL (ANEEL)" in ok_cli.output

    # M-092: grupo_b_pct não inteiro / distribuidoras com item não-dict são rejeitados
    from direitos_br.domains.consumidor.catalog.models import AneelTarifasPayload

    with pytest.raises(ValueError, match="grupo_b_pct"):
        AneelTarifasPayload.from_compact_payload(
            {
                "schema_version": 1,
                "scale_energy": 100_000,
                "scale_demand": 100,
                "irrigacao_descontos_art186": {"regioes": {"r1": {"grupo_b_pct": "73"}}},
                "distribuidoras": [],
            }
        )
    with pytest.raises(ValueError, match=r"distribuidoras\[0\]"):
        AneelTarifasPayload.from_compact_payload(
            {
                "schema_version": 1,
                "scale_energy": 100_000,
                "scale_demand": 100,
                "distribuidoras": ["invalido"],
            }
        )


def test_wbs226_catalog_hardening_live_ponta_cache_bomb_and_api_cap(tmp_path: Path) -> None:
    from direitos_br.domains.consumidor.catalog.models import (
        AneelPostoPonta,
        AneelTarifasPayload,
        decode_demand_int,
        decode_energy_int,
    )

    # M-091/M-097: decode_*_int rejeita negativos; AneelPostoPonta valida 180m/status/virada
    with pytest.raises(ValueError, match="negativo"):
        decode_energy_int(-1, 100_000)
    with pytest.raises(ValueError, match="negativo"):
        decode_demand_int(-1, 100)
    p_midnight = AneelPostoPonta(ini="22:00", fim="01:00", status="verificado_oficial")
    assert p_midnight.ini == "22:00"
    with pytest.raises(ValueError, match="180"):
        AneelPostoPonta(ini="18:00", fim="20:00", status="verificado_oficial")
    with pytest.raises(ValueError, match="Status"):
        AneelPostoPonta(ini="18:00", fim="21:00", status="invalido")
    with pytest.raises(ValueError, match="negativa"):
        AneelPostoPonta(ini="18:00", fim="21:00", inter_antes_min=-1, status="verificado_oficial")

    # Chaves legadas irrigacao_pct / aquicultura_pct rejeitadas
    with pytest.raises(ValueError, match="irrigacao_pct"):
        AneelTarifasPayload.from_compact_payload(
            {
                "schema_version": 1,
                "scale_energy": 100_000,
                "scale_demand": 100,
                "irrigacao_descontos_art186": {"regioes": {"r1": {"irrigacao_pct": 60}}},
                "distribuidoras": [],
            }
        )

    # Snapshot live real web/data/aneel passa integralmente nas novas validações (29 pontas!)
    live_dir = Path("web/data/aneel")
    clear_aneel_catalog_cache()
    live_payload = load_aneel_tarifas(live_dir)
    assert len(live_payload.distribuidoras) >= 90
    assert sum(1 for d in live_payload.distribuidoras if d.ponta is not None) >= 20

    # M-086: symlink em is_aneel_catalog_available -> False
    src_dir, _ = _make_snapshot_dir(tmp_path / "src_sym")
    sym_dir = tmp_path / "sym_avail"
    sym_dir.mkdir()
    (sym_dir / "manifest.json").symlink_to(src_dir / "manifest.json")
    (sym_dir / "aneel-tarifas.v1.json.gz").write_bytes(
        (src_dir / "aneel-tarifas.v1.json.gz").read_bytes()
    )
    assert is_aneel_catalog_available(sym_dir) is False

    # Invalidação de cache quando conteúdo/tag muda
    dest_dir = tmp_path / "cache_inv"
    sync_aneel_catalog(local_dir=src_dir, target_dir=dest_dir)
    p1 = load_aneel_tarifas(dest_dir)
    assert p1.snapshot_tag == "data-aneel-2026-12"
    src_v2, _ = _make_snapshot_dir(tmp_path / "src_v2", tag="data-aneel-2027-01")
    sync_aneel_catalog(local_dir=src_v2, target_dir=dest_dir, force=True)
    p2 = load_aneel_tarifas(dest_dir)
    assert p2.snapshot_tag == "data-aneel-2027-01"

    # Gzip bomb real (descomprimido > max_json_bytes)
    bomb_src, _ = _make_snapshot_dir(tmp_path / "bomb_src", extra_padding_bytes=30_000)
    with pytest.raises(ValueError, match="json_bytes"):
        sync_aneel_catalog(
            local_dir=bomb_src, target_dir=tmp_path / "bomb_dest", max_json_bytes=5_000
        )

    # Cap de 5 MiB na resposta da API GitHub em sync.py
    def _huge_api(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"{" + b" " * (5 * 1024 * 1024 + 64) + b"}")

    with (
        httpx.Client(transport=httpx.MockTransport(_huge_api)) as api_client,
        pytest.raises(ValueError, match=r"5242880|limite"),
    ):
        sync_aneel_catalog(
            repo="vstiago/direitos-br",
            tag="data-aneel-2026-12",
            target_dir=tmp_path / "huge_api",
            client=api_client,
        )
