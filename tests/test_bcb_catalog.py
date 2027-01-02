"""Testes do catálogo offline verificado BCB Crédito PF (`store`, `sync`, CLI `data`)."""

from __future__ import annotations

import json
import os
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest
from click.testing import CliRunner
from etl.bcb.build import build_snapshot_from_data
from etl.bcb.schema import SGS_MODALIDADES, index_to_ym, normalize_institution_key
from etl.bcb.sources import RdrPeriodRef, RdrRawRow

from direitos_br.cli import main
from direitos_br.domains.financeiro.catalog import (
    BcbCatalogUnavailableError,
    clear_bcb_catalog_cache,
    get_bcb_catalog_status,
    lookup_sgs_rate,
    search_rdr_instituicoes,
    sync_bcb_catalog,
)


def _write_test_snapshot(dest: Path) -> None:
    months = 185  # 2011-03 .. 2026-07
    s_am: dict[str, dict[str, int]] = {}
    s_aa: dict[str, dict[str, int]] = {}
    for spec in SGS_MODALIDADES:
        am_bps = 200 if spec.slug != "cheque_especial" else 750
        i_m = Decimal(am_bps) / Decimal("10000")
        aa_bps = int(
            (((Decimal("1") + i_m) ** 12 - Decimal("1")) * Decimal("10000")).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        )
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
    assert res.total_empresas_consumidor_gov == 0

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
    assert parsed_status["consumidor_gov_disponivel"] is False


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


def test_phase1_repo_snapshot_loads_via_store() -> None:
    clear_bcb_catalog_cache()
    status = get_bcb_catalog_status(Path("web/data/bcb"))
    assert status.disponivel is True
    assert status.total_modalidades == 10
    assert status.total_instituicoes_rdr == 221
    assert status.consumidor_gov_disponivel is False
    assert status.total_empresas_consumidor_gov == 0
