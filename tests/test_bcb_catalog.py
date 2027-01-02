"""Testes do catálogo offline verificado BCB Crédito PF (`store`, `sync`, CLI `data`)."""

from __future__ import annotations

import json
import os
from decimal import Decimal
from pathlib import Path

import pytest
from click.testing import CliRunner
from etl.bcb.build import build_snapshot_from_data
from etl.bcb.schema import SGS_MODALIDADES, index_to_ym, normalize_institution_key
from etl.bcb.sources import ConsumidorGovRawRow, RdrPeriodRef, RdrRawRow

from direitos_br.cli import main
from direitos_br.domains.financeiro.catalog import (
    BcbCatalogUnavailableError,
    clear_bcb_catalog_cache,
    get_bcb_catalog_status,
    lookup_sgs_rate,
    search_consumidor_gov_empresas,
    search_rdr_instituicoes,
    sync_bcb_catalog,
)


def _write_test_snapshot(dest: Path) -> None:
    months = 185  # 2011-03 .. 2026-07
    s_am: dict[str, dict[str, int]] = {}
    s_aa: dict[str, dict[str, int]] = {}
    for spec in SGS_MODALIDADES:
        am_bps = 200 if spec.slug != "cheque_especial" else 750
        i_m = am_bps / 10_000.0
        aa_bps = round(((1.0 + i_m) ** 12 - 1.0) * 10_000.0)
        s_am[spec.slug] = {index_to_ym(i): am_bps for i in range(months)}
        s_aa[spec.slug] = {index_to_ym(i): aa_bps for i in range(months)}
    s_am["veiculos_pf"]["2026-06"] = 197
    s_aa["veiculos_pf"]["2026-06"] = 2639

    periods = [
        RdrPeriodRef(ano=2026, periodicidade="Trimestral", periodo=2, tipo="Bancos e financeiras"),
        RdrPeriodRef(ano=2026, periodicidade="Trimestral", periodo=3, tipo="Bancos e financeiras"),
    ]
    raw_rows = [
        RdrRawRow(
            periodo_label="2026-T2",
            cnpj8=None,
            nome="ITAU (conglomerado)",
            nome_key=normalize_institution_key("ITAU (conglomerado)"),
            tipo="conglomerado",
            porte="top15",
            indice_x100=1100,
            reg_procedentes=100,
            reg_outras=20,
            nao_reguladas=0,
            total_reclamacoes=120,
            clientes_ccs_scr=50_000_000,
        ),
        RdrRawRow(
            periodo_label="2026-T3",
            cnpj8=None,
            nome="ITAU (conglomerado)",
            nome_key=normalize_institution_key("ITAU (conglomerado)"),
            tipo="conglomerado",
            porte="top15",
            indice_x100=1250,
            reg_procedentes=130,
            reg_outras=25,
            nao_reguladas=0,
            total_reclamacoes=155,
            clientes_ccs_scr=51_000_000,
        ),
        RdrRawRow(
            periodo_label="2026-T3",
            cnpj8="18236120",
            nome="NU (conglomerado)",
            nome_key=normalize_institution_key("NU (conglomerado)"),
            tipo="conglomerado",
            porte="top15",
            indice_x100=780,
            reg_procedentes=80,
            reg_outras=15,
            nao_reguladas=0,
            total_reclamacoes=95,
            clientes_ccs_scr=70_000_000,
        ),
        RdrRawRow(
            periodo_label="2026-T3",
            cnpj8="00416968",
            nome="BANCO INTER S.A.",
            nome_key=normalize_institution_key("BANCO INTER S.A."),
            tipo="banco_financeira",
            porte="demais",
            indice_x100=None,
            reg_procedentes=5,
            reg_outras=2,
            nao_reguladas=0,
            total_reclamacoes=7,
            clientes_ccs_scr=1_500_000,
        ),
    ]
    build_snapshot_from_data(
        series_am=s_am,
        series_aa=s_aa,
        rdr_periods=periods,
        rdr_rows=raw_rows,
        output_dir=dest,
        snapshot_tag="data-bcb-2026-08",
        as_of="2026-08-05",
        min_months=180,
        min_instituicoes=3,
        check_required_banks=False,
    )


def test_sync_from_dir_lookup_and_search(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    clear_bcb_catalog_cache()
    src_dir = tmp_path / "src"
    dst_dir = tmp_path / "dst"
    _write_test_snapshot(src_dir)

    res = sync_bcb_catalog(local_dir=src_dir, target_dir=dst_dir)
    assert res.atualizado is True
    assert res.snapshot_tag == "data-bcb-2026-08"
    assert res.total_modalidades == 10

    # Idempotente sem --force
    res2 = sync_bcb_catalog(local_dir=src_dir, target_dir=dst_dir)
    assert res2.atualizado is False

    # Lookup exato, fallback último mês e pré-2011-03
    exact = lookup_sgs_rate("veiculos_pf", "2026-06", data_dir=dst_dir)
    assert exact is not None
    assert exact.fallback_ultimo_mes is False
    assert exact.taxa_am_pct == Decimal("1.97")
    assert exact.taxa_aa_pct == Decimal("26.39")

    future = lookup_sgs_rate("veiculos_pf", "2026-12", data_dir=dst_dir)
    assert future is not None
    assert future.fallback_ultimo_mes is True
    assert future.mes_referencia_usado == "2026-07"

    pre_window = lookup_sgs_rate("veiculos_pf", "2010-12", data_dir=dst_dir)
    assert pre_window is None

    # Busca por alias curado, CNPJ8 e filtro de porte
    trimestres, items_nu, total_nu = search_rdr_instituicoes("nubank", data_dir=dst_dir)
    assert trimestres == ["2026-T2", "2026-T3"]
    assert total_nu == 1
    assert items_nu[0].cnpj8 == "18236120"

    _, items_cnpj, _ = search_rdr_instituicoes("18236120", data_dir=dst_dir)
    assert items_cnpj[0].nome == "NU (conglomerado)"

    _, items_demais, total_demais = search_rdr_instituicoes(
        "banco", porte="demais", data_dir=dst_dir
    )
    assert total_demais == 1
    assert items_demais[0].nome == "BANCO INTER S.A."
    assert items_demais[0].indice_decimal is None

    # Status via CLI
    monkeypatch.setenv("DIREITOS_BR_BCB_DATA_DIR", str(dst_dir))
    runner = CliRunner()
    cli_sync = runner.invoke(main, ["data", "sync", "bcb", "--from-dir", str(src_dir), "--json"])
    assert cli_sync.exit_code == 0, cli_sync.output
    cli_status = runner.invoke(main, ["data", "status", "bcb", "--json"])
    assert cli_status.exit_code == 0, cli_status.output
    parsed_status = json.loads(cli_status.stdout)
    assert parsed_status["disponivel"] is True
    assert parsed_status["total_instituicoes_rdr"] == 3


def test_tampered_archive_and_symlink_rejected(tmp_path: Path) -> None:
    clear_bcb_catalog_cache()
    src_dir = tmp_path / "src"
    bad_dir = tmp_path / "bad"
    _write_test_snapshot(src_dir)
    sync_bcb_catalog(local_dir=src_dir, target_dir=bad_dir)

    archive = bad_dir / "bcb-credito.v1.json.gz"
    raw = bytearray(archive.read_bytes())
    raw[-1] ^= 0xFF
    archive.write_bytes(bytes(raw))
    clear_bcb_catalog_cache()

    status = get_bcb_catalog_status(bad_dir)
    assert status.disponivel is False
    assert status.erro_integridade is not None
    with pytest.raises(BcbCatalogUnavailableError):
        lookup_sgs_rate("veiculos_pf", "2026-06", data_dir=bad_dir)

    # Rejeição de symlink em manifest.json
    sym_dir = tmp_path / "sym"
    sym_dir.mkdir()
    os.symlink(src_dir / "manifest.json", sym_dir / "manifest.json")
    os.symlink(src_dir / "bcb-credito.v1.json.gz", sym_dir / "bcb-credito.v1.json.gz")
    clear_bcb_catalog_cache()

    sym_status = get_bcb_catalog_status(sym_dir)
    assert sym_status.disponivel is False
    assert sym_status.erro_integridade is not None
    assert "Symlink" in sym_status.erro_integridade


def test_consumidor_gov_catalog_search_and_phase1_compat(tmp_path: Path) -> None:
    clear_bcb_catalog_cache()
    # Compatibilidade Fase 1 (consumidor_gov_opcional = None)
    p1_dir = tmp_path / "phase1"
    _write_test_snapshot(p1_dir)
    disp, periodo, coleta, items, total = search_consumidor_gov_empresas("itau", data_dir=p1_dir)
    assert disp is False
    assert periodo is None
    assert coleta is None
    assert items == []
    assert total == 0

    # Fase 2 com consumidor_gov_opcional populado
    months = 185
    s_am: dict[str, dict[str, int]] = {}
    s_aa: dict[str, dict[str, int]] = {}
    for spec in SGS_MODALIDADES:
        am_bps = 200
        aa_bps = round(((1.0 + am_bps / 10_000.0) ** 12 - 1.0) * 10_000.0)
        s_am[spec.slug] = {index_to_ym(i): am_bps for i in range(months)}
        s_aa[spec.slug] = {index_to_ym(i): aa_bps for i in range(months)}
    periods = [
        RdrPeriodRef(ano=2026, periodicidade="Trimestral", periodo=3, tipo="Bancos e financeiras")
    ]
    rdr_rows = [
        RdrRawRow(
            "2026-T3",
            "18236120",
            "NU (conglomerado)",
            normalize_institution_key("NU (conglomerado)"),
            "conglomerado",
            "top15",
            780,
            80,
            15,
            0,
            95,
            70_000_000,
        )
    ]
    cg_rows = [
        ConsumidorGovRawRow(
            "1",
            "Banco do Brasil",
            "Banco do Brasil S.A.",
            "bancos_financeiras_cartoes",
            "solucao",
            8190,
        ),
        ConsumidorGovRawRow(
            "2",
            "Nubank",
            "Nu Financeira S.A.",
            "bancos_financeiras_cartoes",
            "solucao",
            8080,
        ),
        ConsumidorGovRawRow(
            "2",
            "Nubank",
            "Nu Financeira S.A.",
            "bancos_financeiras_cartoes",
            "satisfacao",
            360,
        ),
    ]
    p2_dir = tmp_path / "phase2"
    build_snapshot_from_data(
        series_am=s_am,
        series_aa=s_aa,
        rdr_periods=periods,
        rdr_rows=rdr_rows,
        output_dir=p2_dir,
        snapshot_tag="data-bcb-2027-01",
        as_of="2027-01-02",
        min_months=180,
        min_instituicoes=1,
        check_required_banks=False,
        consumidor_gov_rows=cg_rows,
        min_consumidor_gov_empresas=2,
        check_required_consumidor_gov_banks=False,
    )
    status = get_bcb_catalog_status(p2_dir)
    assert status.consumidor_gov_disponivel is True
    assert status.total_empresas_consumidor_gov == 2

    # Alias "bb" -> Banco do Brasil
    disp, _, _, bb_items, bb_total = search_consumidor_gov_empresas("bb", data_dir=p2_dir)
    assert disp is True
    assert bb_total == 1
    assert bb_items[0].nome_fantasia == "Banco do Brasil"
    assert bb_items[0].solucao_decimal == Decimal("81.90")

    # Fallback CNPJ8 -> "NU"
    _, _, _, nu_items, nu_total = search_consumidor_gov_empresas(
        "18236120", fallback_query="NU", data_dir=p2_dir
    )
    assert nu_total == 1
    assert nu_items[0].nome_fantasia == "Nubank"
    assert nu_items[0].satisfacao_decimal == Decimal("3.60")


def test_remote_sync_hardening_and_edge_cases(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import httpx

    clear_bcb_catalog_cache()
    src_dir = tmp_path / "src"
    dst_dir = tmp_path / "dst"
    _write_test_snapshot(src_dir)
    manifest_bytes = (src_dir / "manifest.json").read_bytes()
    archive_bytes = (src_dir / "bcb-credito.v1.json.gz").read_bytes()

    # M-026: symlink and oversized file rejected in local_dir before read_bytes
    sym_local = tmp_path / "sym_local"
    sym_local.mkdir()
    os.symlink(src_dir / "manifest.json", sym_local / "manifest.json")
    os.symlink(src_dir / "bcb-credito.v1.json.gz", sym_local / "bcb-credito.v1.json.gz")
    with pytest.raises(ValueError, match="Symlink"):
        sync_bcb_catalog(local_dir=sym_local, target_dir=dst_dir)

    big_local = tmp_path / "big_local"
    big_local.mkdir()
    (big_local / "manifest.json").write_bytes(b"{" + b" " * (2 * 1024 * 1024 + 5) + b"}")
    (big_local / "bcb-credito.v1.json.gz").write_bytes(archive_bytes)
    with pytest.raises(ValueError, match="excede limite seguro"):
        sync_bcb_catalog(local_dir=big_local, target_dir=dst_dir)

    # M-027: stale manifest triggers re-sync even when archive SHA-256 matches
    res1 = sync_bcb_catalog(local_dir=src_dir, target_dir=dst_dir)
    assert res1.atualizado is True
    manifest_alt = json.loads(manifest_bytes.decode("utf-8"))
    manifest_alt["extra_note"] = "updated-metadata"
    src_alt = tmp_path / "src_alt"
    src_alt.mkdir()
    (src_alt / "manifest.json").write_text(json.dumps(manifest_alt), encoding="utf-8")
    (src_alt / "bcb-credito.v1.json.gz").write_bytes(archive_bytes)
    res_stale = sync_bcb_catalog(local_dir=src_alt, target_dir=dst_dir)
    assert res_stale.atualizado is True

    # M-028 & M-033: manifest summary count and semantic_sha256 drift rejected on load
    for bad_key, bad_val, err_match in (
        ("semantic_sha256", "0" * 64, "semantic_sha256 divergente"),
        ("sgs_months_count", 184, "sgs_months_count"),
        ("total_modalidades", 9, "total_modalidades"),
        ("total_instituicoes_rdr", 2, "total_instituicoes_rdr"),
    ):
        drift_dir = tmp_path / f"drift_{bad_key}"
        drift_dir.mkdir()
        bad_m = json.loads(manifest_bytes.decode("utf-8"))
        bad_m[bad_key] = bad_val
        (drift_dir / "manifest.json").write_text(json.dumps(bad_m), encoding="utf-8")
        (drift_dir / "bcb-credito.v1.json.gz").write_bytes(archive_bytes)
        clear_bcb_catalog_cache()
        st = get_bcb_catalog_status(drift_dir)
        assert st.disponivel is False
        assert st.erro_integridade is not None
        assert err_match in st.erro_integridade

    # M-031: symlink ONLY on .gz archive is rejected
    gz_sym_dir = tmp_path / "gz_sym"
    gz_sym_dir.mkdir()
    (gz_sym_dir / "manifest.json").write_bytes(manifest_bytes)
    os.symlink(src_dir / "bcb-credito.v1.json.gz", gz_sym_dir / "bcb-credito.v1.json.gz")
    clear_bcb_catalog_cache()
    gz_st = get_bcb_catalog_status(gz_sym_dir)
    assert gz_st.disponivel is False
    assert gz_st.erro_integridade is not None and "Symlink" in gz_st.erro_integridade

    # M-031: unknown modality -> None, blank-cnpj8 conglomerate lookup, 14-digit CNPJ,
    # empty query & limite <= 0 (M-030, M-032)
    clear_bcb_catalog_cache()
    assert lookup_sgs_rate("modalidade_inexistente", "2026-06", data_dir=dst_dir) is None
    _, itau_items, itau_total = search_rdr_instituicoes("itau", data_dir=dst_dir)
    assert itau_total == 1 and itau_items[0].cnpj8 is None

    _, cnpj14_items, cnpj14_total = search_rdr_instituicoes("18.236.120/0001-00", data_dir=dst_dir)
    assert cnpj14_total == 1 and cnpj14_items[0].cnpj8 == "18236120"

    _, empty_items, empty_total = search_rdr_instituicoes("   ", data_dir=dst_dir)
    assert empty_items == [] and empty_total == 0
    _, zero_lim_items, zero_lim_total = search_rdr_instituicoes("itau", limite=0, data_dir=dst_dir)
    assert zero_lim_items == [] and zero_lim_total == 1

    # M-034: CLI mutual exclusion and --db rejection on bcb
    runner = CliRunner()
    cli_conflict = runner.invoke(
        main, ["data", "sync", "bcb", "--from-dir", str(src_dir), "--tag", "data-bcb-2026-08"]
    )
    assert cli_conflict.exit_code != 0
    assert "--from-dir" in cli_conflict.output

    cli_db = runner.invoke(main, ["data", "status", "bcb", "--db", "foo.sqlite"])
    assert cli_db.exit_code != 0
    assert "--db" in cli_db.output

    # M-035: mocked remote sync — HTTPS allowlist, redirect-host rejection, non-data-bcb tag,
    # response size cap
    real_client_cls = httpx.Client

    def _patch_client(handler: object) -> None:
        monkeypatch.setattr(
            httpx,
            "Client",
            lambda **kwargs: real_client_cls(transport=httpx.MockTransport(handler), **kwargs),  # type: ignore[arg-type]
        )

    # Disallowed host
    with pytest.raises(ValueError, match=r"Host não permitido|HTTPS"):
        sync_bcb_catalog(
            manifest_url="https://evil.example.com/manifest.json",
            archive_url="https://evil.example.com/bcb-credito.v1.json.gz",
            target_dir=tmp_path / "remote_bad_host",
        )

    # Redirect to disallowed host
    def redirect_evil(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "https://evil.example.com/payload"})

    _patch_client(redirect_evil)
    with pytest.raises(ValueError, match=r"allowlist HTTPS permitida|não permitido"):
        sync_bcb_catalog(
            manifest_url="https://github.com/vstiago/direitos-br/releases/download/data-bcb-2026-08/manifest.json",
            archive_url="https://github.com/vstiago/direitos-br/releases/download/data-bcb-2026-08/bcb-credito.v1.json.gz",
            target_dir=tmp_path / "remote_bad_redir",
        )

    # Non-data-bcb-* release ignored
    def non_bcb_release(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=[{"tag_name": "v0.25.0", "assets": []}],
        )

    _patch_client(non_bcb_release)
    with pytest.raises(ValueError, match="Nenhuma Release 'data-bcb-\\*'"):
        sync_bcb_catalog(target_dir=tmp_path / "remote_no_bcb")

    # Oversized manifest response rejected
    def oversized_manifest(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"x" * (2 * 1024 * 1024 + 16))

    _patch_client(oversized_manifest)
    with pytest.raises(ValueError, match="excedeu limite seguro"):
        sync_bcb_catalog(
            manifest_url="https://github.com/vstiago/direitos-br/releases/download/data-bcb-2026-08/manifest.json",
            archive_url="https://github.com/vstiago/direitos-br/releases/download/data-bcb-2026-08/bcb-credito.v1.json.gz",
            target_dir=tmp_path / "remote_big",
        )


def test_manifest_consumidor_gov_count_drift_rejected(tmp_path: Path) -> None:
    # Phase 1 snapshot (consumidor_gov_opcional is None -> expected 0, drift 1)
    p1_src = tmp_path / "p1_src"
    p1_bad = tmp_path / "p1_bad"
    p1_bad.mkdir()
    _write_test_snapshot(p1_src)
    m1 = json.loads((p1_src / "manifest.json").read_text(encoding="utf-8"))
    m1["total_empresas_consumidor_gov"] = 1
    (p1_bad / "manifest.json").write_text(json.dumps(m1), encoding="utf-8")
    (p1_bad / "bcb-credito.v1.json.gz").write_bytes(
        (p1_src / "bcb-credito.v1.json.gz").read_bytes()
    )
    clear_bcb_catalog_cache()
    st1 = get_bcb_catalog_status(p1_bad)
    assert st1.disponivel is False
    assert st1.erro_integridade is not None
    assert "total_empresas_consumidor_gov" in st1.erro_integridade

    # Phase 2 committed snapshot (397 empresas -> drift 396)
    repo_snap = Path("web/data/bcb")
    p2_bad = tmp_path / "p2_bad"
    p2_bad.mkdir()
    m2 = json.loads((repo_snap / "manifest.json").read_text(encoding="utf-8"))
    m2["total_empresas_consumidor_gov"] = int(m2["total_empresas_consumidor_gov"]) - 1
    (p2_bad / "manifest.json").write_text(json.dumps(m2), encoding="utf-8")
    (p2_bad / "bcb-credito.v1.json.gz").write_bytes(
        (repo_snap / "bcb-credito.v1.json.gz").read_bytes()
    )
    clear_bcb_catalog_cache()
    st2 = get_bcb_catalog_status(p2_bad)
    assert st2.disponivel is False
    assert st2.erro_integridade is not None
    assert "total_empresas_consumidor_gov" in st2.erro_integridade
