"""Testes offline do ETL ANEEL (`etl/aneel`), circuit breakers e `postos_ponta.json`."""

from __future__ import annotations

import gzip
import hashlib
import json
import re
import tomllib
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest
from etl.aneel.build import (
    _reh_sort_key,
    _select_component_window,
    build_aneel_snapshot,
    validate_circuit_breakers,
)
from etl.aneel.schema import (
    ARCHIVE_FILENAME,
    IRRIGACAO_DESCONTOS_ART186,
    SCALE_DEMAND,
    SCALE_ENERGY,
    SCHEMA_VERSION,
    TOP_20_CONCESSIONARIAS,
    VALID_PONTA_STATUSES,
    classify_unit,
    compute_median_int,
    compute_semantic_sha256,
    encode_demand_to_int_checked,
    encode_energy_to_int_checked,
    is_cpf_like,
    is_valid_peak_window,
    load_postos_ponta,
    normalize_cnpj,
    normalize_cnpj_with_recovery,
    parse_decimal_br_or_en,
    parse_hhmm_minutes,
)
from etl.aneel.sources import (
    CkanResource,
    ParseStats,
    SchemaInspector,
    download_file_safe,
    fetch_ckan_resources,
    parse_componentes_file,
    parse_pdd_ufs,
    parse_tarifas_file,
    select_componentes_resources,
    select_pdd_resource,
    select_tarifas_resource,
    should_use_parquet,
)

POSTOS_PONTA_PATH = Path("etl/aneel/postos_ponta.json")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _write_csv(path: Path, header: str, rows: list[str], *, encoding: str = "utf-8-sig") -> Path:
    path.write_text("\n".join([header, *rows]) + "\n", encoding=encoding)
    return path


def _assert_no_floats(obj: Any, trail: str = "root") -> None:
    assert not isinstance(obj, float), f"float proibido em {trail}: {obj!r}"
    if isinstance(obj, dict):
        for k, v in obj.items():
            _assert_no_floats(v, f"{trail}.{k}")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _assert_no_floats(item, f"{trail}[{idx}]")


def _build_fixture_files(tmp_path: Path) -> tuple[Path, Path, Path]:
    tarifas_header = (
        "DatGeracaoConjuntoDados;DscREH;SigAgente;NumCNPJDistribuidora;"
        "DatInicioVigencia;DatFimVigencia;DscBaseTarifaria;DscSubGrupo;"
        "DscModalidadeTarifaria;DscClasse;DscSubClasse;DscDetalhe;"
        "NomPostoTarifario;DscUnidadeTerciaria;SigAgenteAcessante;VlrTUSD;VlrTE"
    )
    tarifas_rows = [
        # CPFL-PAULISTA B1 Convencional Residencial (vigência ativa)
        "2026-12-28;REH 3.310/2026;CPFL-PAULISTA;33.050.196/0001-88;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;B1;Convencional;Residencial;Residencial;Não se aplica;"
        "Não se aplica;R$/MWh;Não se aplica;384,21;291,05",
        # Linha Baixa Renda deve perder para Residencial padrão
        "2026-12-28;REH 3.310/2026;CPFL-PAULISTA;33.050.196/0001-88;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;B1;Convencional;Residencial;Baixa Renda;Não se aplica;"
        "Não se aplica;R$/MWh;Não se aplica;100,00;100,00",
        # B1 Branca (ponta/intermediário/fora ponta)
        "2026-12-28;REH 3.310/2026;CPFL-PAULISTA;33.050.196/0001-88;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;B1;Branca;Residencial;Residencial;Não se aplica;"
        "Ponta;R$/MWh;Não se aplica;820,00;430,00",
        "2026-12-28;REH 3.310/2026;CPFL-PAULISTA;33.050.196/0001-88;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;B1;Branca;Residencial;Residencial;Não se aplica;"
        "Intermediário;R$/MWh;Não se aplica;540,00;295,00",
        "2026-12-28;REH 3.310/2026;CPFL-PAULISTA;33.050.196/0001-88;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;B1;Branca;Residencial;Residencial;Não se aplica;"
        "Fora ponta;R$/MWh;Não se aplica;310,00;260,00",
        # B2 Rural Convencional + precisão extra (>2 casas em R$/MWh -> rounding_applied_count)
        "2026-12-28;REH 3.310/2026;CPFL-PAULISTA;33.050.196/0001-88;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;B2;Convencional;Rural;Rural;Não se aplica;"
        "Não se aplica;R$/MWh;Não se aplica;350,125;270,00",
        # A4 Verde demanda (kW sem R$/) e energia (MWh sem R$/)
        "2026-12-28;REH 3.310/2026;CPFL-PAULISTA;33.050.196/0001-88;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;A4;Verde;Não se aplica;Não se aplica;Não se aplica;"
        "Não se aplica;kW;Não se aplica;25.40;0.00",
        "2026-12-28;REH 3.310/2026;CPFL-PAULISTA;33.050.196/0001-88;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;A4;Verde;Não se aplica;Não se aplica;Não se aplica;"
        "Ponta;MWh;Não se aplica;1.234,56;450,00",
        "2026-12-28;REH 3.310/2026;CPFL-PAULISTA;33.050.196/0001-88;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;A4;Verde;Não se aplica;Não se aplica;Não se aplica;"
        "Fora ponta;MWh;Não se aplica;180,00;290,00",
        # A4 Azul demanda P/FP e energia P/FP
        "2026-12-28;REH 3.310/2026;CPFL-PAULISTA;33.050.196/0001-88;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;A4;Azul;Não se aplica;Não se aplica;Não se aplica;"
        "Ponta;R$/kW;Não se aplica;48,20;0,00",
        "2026-12-28;REH 3.310/2026;CPFL-PAULISTA;33.050.196/0001-88;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;A4;Azul;Não se aplica;Não se aplica;Não se aplica;"
        "Fora ponta;R$/kW;Não se aplica;21,10;0,00",
        "2026-12-28;REH 3.310/2026;CPFL-PAULISTA;33.050.196/0001-88;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;A4;Azul;Não se aplica;Não se aplica;Não se aplica;"
        "Ponta;R$/MWh;Não se aplica;190,00;440,00",
        "2026-12-28;REH 3.310/2026;CPFL-PAULISTA;33.050.196/0001-88;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;A4;Azul;Não se aplica;Não se aplica;Não se aplica;"
        "Fora ponta;R$/MWh;Não se aplica;150,00;280,00",
        # Base Econômica deve ser ignorada
        "2026-12-28;REH 3.310/2026;CPFL-PAULISTA;33.050.196/0001-88;2026-04-08;2027-04-07;"
        "Base Econômica;B1;Convencional;Residencial;Residencial;Não se aplica;"
        "Não se aplica;R$/MWh;Não se aplica;999,99;999,99",
        # Acessante != Não se aplica deve ser ignorado
        "2026-12-28;REH 3.310/2026;CPFL-PAULISTA;33.050.196/0001-88;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;B1;Convencional;Residencial;Residencial;Não se aplica;"
        "Não se aplica;R$/MWh;COOPERATIVA X;999,99;999,99",
        # Segunda distribuidora: vigência expirada recente (<=540d) -> prorrogada=True
        "2026-12-28;REH 3.100/2024;ENEL CE;07.047.251/0001-70;2024-07-22;2025-07-21;"
        "Tarifa de Aplicação;B1;Convencional;Residencial;Residencial;Não se aplica;"
        "Não se aplica;MWh;Não se aplica;410,00;300,00",
        # Distribuidora extinta (>540d) e placeholder "Não Informado" -> descartadas
        "2026-12-28;REH 2.000/2023;EXTINTA S A;;2023-01-01;2024-12-31;"
        "Tarifa de Aplicação;B1;Convencional;Residencial;Residencial;Não se aplica;"
        "Não se aplica;MWh;Não se aplica;400,00;300,00",
        "2026-12-28;REH 2.001/2026;Não Informado;33.050.196/0001-88;2026-01-01;2027-01-01;"
        "Tarifa de Aplicação;B1;Convencional;Residencial;Residencial;Não se aplica;"
        "Não se aplica;MWh;Não se aplica;400,00;300,00",
        # Linha com CPF (11 dígitos) -> deve ser descartada por Zero-PII
        "2026-12-28;REH 9.999/2026;PESSOA FISICA;123.456.789-01;2026-01-01;2027-01-01;"
        "Tarifa de Aplicação;B1;Convencional;Residencial;Residencial;Não se aplica;"
        "Não se aplica;R$/MWh;Não se aplica;500,00;300,00",
    ]
    tarifas_csv = _write_csv(tmp_path / "tarifas.csv", tarifas_header, tarifas_rows)

    # Cabeçalho literal real das 17 colunas de componentes-tarifarias (run 52548479355)
    comp_header = (
        "DatGeracaoConjuntoDados;DscResolucaoHomologatoria;SigNomeAgente;NumCPFCNPJ;"
        "DatInicioVigencia;DatFimVigencia;DscBaseTarifaria;DscSubGrupoTarifario;"
        "DscModalidadeTarifaria;DscClasseConsumidor;DscSubClasseConsumidor;DscDetalheConsumidor;"
        "DscPostoTarifario;DscUnidade;SigNomeAgenteAcessante;"
        "DscComponenteTarifario;VlrComponenteTarifario"
    )
    comp_rows = [
        "2026-12-27;REH 3.310/2026;CPFL-PAULISTA;33050196000188;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;B1;Convencional;Residencial;Residencial;Não se aplica;"
        "Não se aplica;R$/MWh;Não se aplica;TUSD_FioB;152,30",
        # Apenas TUSD_CDE exato existe no dataset real; variantes TE_CDE_* vão para ignored
        "2026-12-27;REH 3.310/2026;CPFL-PAULISTA;33050196000188;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;B1;Convencional;Residencial;Residencial;Não se aplica;"
        "Não se aplica;R$/MWh;Não se aplica;TUSD_CDE;40,00",
        "2026-12-27;REH 3.310/2026;CPFL-PAULISTA;33050196000188;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;B1;Convencional;Residencial;Residencial;Não se aplica;"
        "Não se aplica;R$/MWh;Não se aplica;TUSD_CDE_COVID;12,00",
        "2026-12-27;REH 3.310/2026;CPFL-PAULISTA;33050196000188;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;B1;Convencional;Residencial;Residencial;Não se aplica;"
        "Não se aplica;R$/MWh;Não se aplica;TE_CDE_GD;8,12",
        "2026-12-27;REH 3.310/2026;CPFL-PAULISTA;33050196000188;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;B1;Convencional;Residencial;Residencial;Não se aplica;"
        "Não se aplica;R$/MWh;COOPERATIVA Y;TUSD_FioB;999,00",
        "2026-12-27;REH 3.310/2026;CPFL-PAULISTA;33050196000188;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;B2;Convencional;Rural;Rural;Não se aplica;"
        "Não se aplica;R$/MWh;Não se aplica;TUSD_FioB;140,00",
        "2026-12-27;REH 3.310/2026;CPFL-PAULISTA;33050196000188;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;A4;Verde;Não se aplica;Não se aplica;Não se aplica;"
        "Fora ponta;R$/MWh;Não se aplica;TUSD_FioB;65,00",
        "2026-12-27;REH 3.310/2026;CPFL-PAULISTA;33050196000188;2026-04-08;2027-04-07;"
        "Tarifa de Aplicação;A4;Azul;Não se aplica;Não se aplica;Não se aplica;"
        "Fora ponta;R$/MWh;Não se aplica;TUSD_FioB;55,00",
        # ENEL CE sem TUSD_CDE exato e com CNPJ de 13 dígitos (zero à esquerda perdido no Parquet)
        "2026-12-27;REH 3.100/2024;ENEL CE;7047251000170;2024-07-22;2025-07-21;"
        "Tarifa de Aplicação;B1;Convencional;Residencial;Residencial;Não se aplica;"
        "Não se aplica;R$/MWh;Não se aplica;TUSD_FioB;160,00",
        "2026-12-27;REH 3.100/2024;ENEL CE;7047251000170;2024-07-22;2025-07-21;"
        "Tarifa de Aplicação;B1;Convencional;Residencial;Residencial;Não se aplica;"
        "Não se aplica;R$/MWh;Não se aplica;TUSD_CDE_GD;15,00",
        # CPF em componentes também é descartado
        "2026-12-27;REH 9.999/2026;PESSOA FISICA;12345678901;2026-01-01;2027-01-01;"
        "Tarifa de Aplicação;B1;Convencional;Residencial;Residencial;Não se aplica;"
        "Não se aplica;R$/MWh;Não se aplica;TUSD_FioB;10,00",
    ]
    comp_csv = _write_csv(tmp_path / "componentes-2026.csv", comp_header, comp_rows)

    pdd_header = "SigAgente,NumCPFCNPJ,SigUF,DscRegiao"
    pdd_rows = [
        "CPFL-PAULISTA,33.050.196/0001-88,SP,Sudeste",
        "CPFL-PAULISTA,33.050.196/0001-88,SP,Sudeste",
        "ENEL CE,,CE,Nordeste",
        "PESSOA FISICA,123.456.789-01,RJ,Sudeste",
    ]
    pdd_csv = _write_csv(tmp_path / "pdd-distribuicao-aneel.csv", pdd_header, pdd_rows)
    return tarifas_csv, comp_csv, pdd_csv


def test_build_join_encoding_vigencia_zero_pii_and_inspect(tmp_path: Path) -> None:
    tarifas_csv, comp_csv, pdd_csv = _build_fixture_files(tmp_path)
    out_dir = tmp_path / "out"

    manifest = build_aneel_snapshot(
        output_dir=out_dir,
        snapshot_tag="data-aneel-2026-12",
        as_of=date(2026, 12, 29),
        postos_ponta_path=POSTOS_PONTA_PATH,
        tarifas_csv=tarifas_csv,
        componentes_inputs=[comp_csv],
        pdd_csv=pdd_csv,
        inspect_schema=True,
        min_distribuidoras=2,
        require_top_concessionarias=False,
        generated_at="2026-12-29T12:00:00Z",
    )

    assert manifest["schema_version"] == SCHEMA_VERSION
    assert manifest["archive_filename"] == ARCHIVE_FILENAME
    assert manifest["scale_energy"] == SCALE_ENERGY
    assert manifest["scale_demand"] == SCALE_DEMAND
    assert manifest["total_distribuidoras"] == 2
    assert SHA256_RE.match(manifest["archive_sha256"])
    assert SHA256_RE.match(manifest["json_sha256"])
    assert SHA256_RE.match(manifest["semantic_sha256"])

    archive_bytes = (out_dir / ARCHIVE_FILENAME).read_bytes()
    assert len(archive_bytes) == manifest["archive_bytes"]
    assert hashlib.sha256(archive_bytes).hexdigest() == manifest["archive_sha256"]

    raw_json = gzip.decompress(archive_bytes)
    assert len(raw_json) == manifest["json_bytes"]
    assert hashlib.sha256(raw_json).hexdigest() == manifest["json_sha256"]

    payload = json.loads(raw_json.decode("utf-8"))
    _assert_no_floats(payload)
    assert payload["sources"]["rounding_applied_count"] == 1
    assert payload["sources"]["fio_b_components_matched"] == ["TUSD_FioB"]
    assert payload["sources"]["cde_components_matched"] == ["TUSD_CDE"]
    assert payload["sources"]["cde_components_ignored"] == [
        "TE_CDE_GD",
        "TUSD_CDE_COVID",
        "TUSD_CDE_GD",
    ]
    assert payload["sources"]["componentes_has_acessante_col"] is True
    assert payload["sources"]["tarifas_origin"] == "tarifas.csv"
    assert "/" not in payload["sources"]["tarifas_origin"]
    assert payload["sources"]["pdd_origin"] == "pdd-distribuicao-aneel.csv"
    assert payload["sources"]["dropped_pii_count"] >= 2
    assert payload["sources"]["dropped_extinct_count"] == 1
    assert payload["sources"]["cnpj_leading_zero_recovered_count"] == 2
    assert payload["bandeiras_ref"]["vermelha_p2"] == 7877

    # Descontos irrigação grupo_b_pct / grupo_a_pct + Portaria MME 137/2026
    irr = payload["irrigacao_descontos_art186"]
    assert irr["max_intervalos"] == 3
    assert irr["multiplo_min"] == 30
    assert "local" in irr["janela_bloqueada"]
    assert irr["regioes"]["ne_mg_seca_jequitinhonha"] == {"grupo_b_pct": 73, "grupo_a_pct": 90}
    assert irr["regioes"]["n_co_demais_mg"] == {"grupo_b_pct": 67, "grupo_a_pct": 80}
    assert irr["regioes"]["demais_regioes"] == {"grupo_b_pct": 60, "grupo_a_pct": 70}

    by_sigla = {d["sigla"]: d for d in payload["distribuidoras"]}
    assert set(by_sigla.keys()) == {"CPFL-PAULISTA", "ENEL CE"}  # CPF descartado

    cpfl = by_sigla["CPFL-PAULISTA"]
    assert cpfl["prorrogada"] is False
    assert cpfl["ufs"] == ["SP"]
    assert cpfl["b1"]["conv"] == {"tusd": 38421, "te": 29105}
    assert cpfl["b1"]["branca"]["p"] == {"tusd": 82000, "te": 43000}
    assert cpfl["b1"]["fio_b"] == 15230
    assert cpfl["b1"]["cde"] == 4000  # Apenas TUSD_CDE exato (sem TE_CDE exato no real)
    assert cpfl["b2"]["conv"] == {"tusd": 35013, "te": 27000}  # 350.125 -> 35013 ROUND_HALF_UP
    assert cpfl["a4"]["verde"]["dem"] == 2540
    assert cpfl["a4"]["verde"]["p"] == {"tusd": 123456, "te": 45000}
    assert cpfl["a4"]["verde"]["fio_b"] == 6500
    assert cpfl["a4"]["azul"]["dem_p"] == 4820
    assert cpfl["a4"]["azul"]["dem_fp"] == 2110
    assert cpfl["a4"]["azul"]["fio_b"] == 5500
    assert cpfl["ponta"] == {
        "ini": "18:00",
        "fim": "21:00",
        "inter_antes_min": 120,
        "inter_depois_min": 60,
        "status": "verificado_oficial",
    }

    enel_ce = by_sigla["ENEL CE"]
    assert enel_ce["prorrogada"] is True
    assert enel_ce["ufs"] == ["CE"]
    # Sem TUSD_CDE/TE_CDE exatos, variantes não são somadas cegamente
    assert enel_ce["b1"]["cde"] is None

    # Mediana exata sem float
    assert payload["resumo_nacional"]["b1_tusd_mediana"] == 39711

    schema_report = json.loads((out_dir / "schema-report.json").read_text(encoding="utf-8"))
    assert "DscComponenteTarifario" in schema_report["headers"]["componentes:componentes-2026.csv"]
    assert "TUSD_FioB" in schema_report["distinct_values"]["componentes.DscComponenteTarifario"]


def test_determinism_gzip_and_semantic_sha256(tmp_path: Path) -> None:
    tarifas_csv, comp_csv, indqual_csv = _build_fixture_files(tmp_path)
    out_a = tmp_path / "a"
    out_b = tmp_path / "b"
    out_c = tmp_path / "c"

    def _run(out: Path, tag: str, ts: str) -> dict[str, Any]:
        return build_aneel_snapshot(
            output_dir=out,
            snapshot_tag=tag,
            generated_at=ts,
            as_of=date(2026, 12, 29),
            postos_ponta_path=POSTOS_PONTA_PATH,
            tarifas_csv=tarifas_csv,
            componentes_inputs=[comp_csv],
            indqual_csv=indqual_csv,
            min_distribuidoras=2,
            require_top_concessionarias=False,
        )

    m1 = _run(out_a, "data-aneel-2026-12", "2026-12-29T10:00:00Z")
    m2 = _run(out_b, "data-aneel-2026-12", "2026-12-29T10:00:00Z")
    m3 = _run(out_c, "data-aneel-2027-01", "2027-01-02T07:00:00Z")

    assert (out_a / ARCHIVE_FILENAME).read_bytes() == (out_b / ARCHIVE_FILENAME).read_bytes()
    assert m1["archive_sha256"] == m2["archive_sha256"]
    assert m1["semantic_sha256"] == m3["semantic_sha256"]
    assert m1["archive_sha256"] != m3["archive_sha256"]


def test_decimal_parsing_encoding_and_zero_pii_helpers() -> None:
    assert parse_decimal_br_or_en("1.234,56") == Decimal("1234.56")
    assert parse_decimal_br_or_en("1234.56") == Decimal("1234.56")
    assert parse_decimal_br_or_en("NaN") is None
    assert encode_energy_to_int_checked(Decimal("684.21"), "R$/MWh") == (68421, False)
    assert encode_energy_to_int_checked(Decimal("0.68421"), "R$/kWh") == (68421, False)
    assert encode_energy_to_int_checked(Decimal("684.215"), "R$/MWh") == (68422, True)
    assert encode_demand_to_int_checked(Decimal("25.40"), "R$/kW") == (2540, False)
    assert encode_demand_to_int_checked(Decimal("25.405"), "R$/kW") == (2541, True)
    assert compute_median_int([100, 101]) == 101  # ROUND_HALF_UP
    assert normalize_cnpj("33.050.196/0001-88") == "33050196000188"
    assert normalize_cnpj("123.456.789-01") is None
    assert is_cpf_like("123.456.789-01") is True
    assert is_cpf_like("33.050.196/0001-88") is False


def test_semantic_sha256_ignores_as_of_and_volatile_sources() -> None:
    base: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "dataset": "aneel-tarifas",
        "snapshot_tag": "data-aneel-2026-12",
        "as_of": "2026-12-29",
        "generated_at": "2026-12-29T10:00:00Z",
        "scale_energy": SCALE_ENERGY,
        "scale_demand": SCALE_DEMAND,
        "bandeiras_ref": {"verde": 0},
        "irrigacao_descontos_art186": IRRIGACAO_DESCONTOS_ART186,
        "resumo_nacional": {"b1_total_mediana": 67526},
        "distribuidoras": [{"id": "1", "b1": {"conv": {"tusd": 38421, "te": 29105}}}],
        "sources": {"tarifas_last_modified": "2026-12-28T00:00:00+00:00"},
    }
    mutated = {
        **base,
        "snapshot_tag": "data-aneel-2027-01",
        "as_of": "2027-01-02",
        "generated_at": "2027-01-02T07:00:00Z",
        "sources": {"tarifas_last_modified": "2027-01-01T00:00:00+00:00"},
    }
    assert compute_semantic_sha256(base) == compute_semantic_sha256(mutated)


def test_strict_csv_filters_missing_columns_and_invalid_values(tmp_path: Path) -> None:
    bad_header_csv = _write_csv(tmp_path / "bad.csv", "SigAgente;VlrTUSD", ["A;100,00"])
    with pytest.raises(ValueError, match="Colunas obrigatórias ausentes"):
        list(parse_tarifas_file(bad_header_csv))

    header = (
        "DscREH;SigAgente;NumCNPJDistribuidora;DatInicioVigencia;DatFimVigencia;"
        "DscBaseTarifaria;DscSubGrupo;DscModalidadeTarifaria;DscClasse;DscSubClasse;"
        "DscDetalhe;NomPostoTarifario;DscUnidadeTerciaria;SigAgenteAcessante;VlrTUSD;VlrTE"
    )
    rows = [
        # Base vazia deve ser rejeitada (sem fail-open)
        "REH 1/2026;DIST A;33050196000188;2026-01-01;2027-01-01;;B1;Convencional;"
        "Residencial;Residencial;Não se aplica;Não se aplica;R$/MWh;Não se aplica;300,00;200,00",
        # Valor malformado ("ERRO") deve ser descartado e contabilizado
        "REH 1/2026;DIST B;33050196000188;2026-01-01;2027-01-01;Tarifa de Aplicação;B1;"
        "Convencional;Residencial;Residencial;Não se aplica;Não se aplica;R$/MWh;Não se aplica;"
        "ERRO;200,00",
        # Unidade desconhecida deve ser descartada e contabilizada
        "REH 1/2026;DIST C;33050196000188;2026-01-01;2027-01-01;Tarifa de Aplicação;B1;"
        "Convencional;Residencial;Residencial;Não se aplica;Não se aplica;R$/kg;Não se aplica;"
        "300,00;200,00",
        # Sigla parecida com CPF descartada
        "REH 1/2026;123.456.789-01;;2026-01-01;2027-01-01;Tarifa de Aplicação;B1;"
        "Convencional;Residencial;Residencial;Não se aplica;Não se aplica;R$/MWh;Não se aplica;"
        "300,00;200,00",
    ]
    csv_path = _write_csv(tmp_path / "strict.csv", header, rows)
    stats = ParseStats()
    parsed = list(parse_tarifas_file(csv_path, stats=stats))
    assert parsed == []
    assert stats.dropped_invalid_value_count == 1
    assert stats.dropped_unknown_unit_count == 1
    assert stats.dropped_pii_count == 1
    assert classify_unit("R$/kg") is None
    assert classify_unit("MWh") == "energy_mwh"
    assert classify_unit("kW") == "demand_kw"
    assert _reh_sort_key("REH 3.500/2025") > _reh_sort_key("REH 999/2025")
    assert _select_component_window(
        [], target_inicio=date(2026, 1, 1), target_reh="REH 1/2026"
    ) == (
        [],
        False,
    )

    # M-052: exige unidade e pelo menos sigla|cnpj
    no_agent_csv = _write_csv(
        tmp_path / "no_agent.csv",
        "DatInicioVigencia;DscBaseTarifaria;DscSubGrupo;DscUnidadeTerciaria;"
        "SigAgenteAcessante;VlrTUSD;VlrTE",
        ["2026-01-01;Tarifa de Aplicação;B1;MWh;Não se aplica;300;200"],
    )
    with pytest.raises(ValueError, match=r"sigla\|cnpj"):
        list(parse_tarifas_file(no_agent_csv))

    # M-049: componentes_has_acessante_col agrega com AND (sem sobrescrever False)
    comp_no_ac = _write_csv(
        tmp_path / "comp_no_ac.csv",
        "DscResolucaoHomologatoria;SigNomeAgente;NumCPFCNPJ;DatInicioVigencia;DscBaseTarifaria;"
        "DscSubGrupoTarifario;DscUnidade;DscComponenteTarifario;VlrComponenteTarifario",
        ["REH 1/2026;A;33050196000188;2026-01-01;Tarifa de Aplicação;B1;R$/MWh;TUSD_FioB;10,00"],
    )
    comp_with_ac = _write_csv(
        tmp_path / "comp_with_ac.csv",
        "DscResolucaoHomologatoria;SigNomeAgente;NumCPFCNPJ;DatInicioVigencia;DscBaseTarifaria;"
        "DscSubGrupoTarifario;DscUnidade;SigNomeAgenteAcessante;DscComponenteTarifario;"
        "VlrComponenteTarifario",
        [
            "REH 1/2026;A;33050196000188;2026-01-01;Tarifa de Aplicação;B1;R$/MWh;"
            "Não se aplica;TUSD_FioB;10,00"
        ],
    )
    agg_stats = ParseStats()
    list(parse_componentes_file(comp_no_ac, stats=agg_stats))
    list(parse_componentes_file(comp_with_ac, stats=agg_stats))
    assert agg_stats.componentes_has_acessante_col is False

    # M-036: SchemaInspector marca campos truncados (> 200 distintos)
    insp = SchemaInspector()
    for i in range(205):
        insp.record_value("componentes.DscComponenteTarifario", f"COMP_{i}")
    assert insp.to_dict()["truncated_fields"] == ["componentes.DscComponenteTarifario"]

    # indqual-municipio sem SigAgente/CNPJ retorna vazio sem quebrar
    legacy_iq = _write_csv(
        tmp_path / "legacy_indqual.csv",
        "DatGeracaoConjuntoDados;IdeConjUnidConsumidoras;CodMunicipio;NomMunicipio;SigUF",
        ["2026-12-04;1;3550308;São Paulo;SP"],
    )
    assert parse_pdd_ufs(legacy_iq) == ({}, {})

    # M-033/M-045: seleção por ano ignora path intermediário e ordena por last_modified desc
    ts_old = datetime(2026, 12, 1, tzinfo=UTC)
    ts_new = datetime(2026, 12, 20, tzinfo=UTC)
    comp_res = [
        CkanResource(
            "old-2026",
            "componentes-2026-v1.csv",
            "CSV",
            "https://dadosabertos.aneel.gov.br/2025/componentes-2026-v1.csv",
            ts_old,
            None,
        ),
        CkanResource(
            "new-2026",
            "componentes-2026-v2.csv",
            "CSV",
            "https://dadosabertos.aneel.gov.br/2025/componentes-2026-v2.csv",
            ts_new,
            None,
        ),
    ]
    picked = dict(
        select_componentes_resources(comp_res, as_of=date(2026, 12, 29), pyarrow_available=False)
    )
    assert list(picked.keys()) == [2026]
    assert picked[2026].resource_id == "new-2026"

    # Recovery mod-11 (13 dígitos válido OK, inválido rejeitado, CPF 11 dígitos sempre rejeitado)
    assert normalize_cnpj_with_recovery("7047251000170") == ("07047251000170", True)
    assert normalize_cnpj("7047251000179") is None
    assert normalize_cnpj("12345678901") is None
    assert normalize_cnpj("0000000000000") is None

    # CPFL_PIRATININGA inclui alias truncado literal "CPFL PIRATINING"
    top_map = dict(TOP_20_CONCESSIONARIAS)
    assert "CPFL PIRATINING" in top_map["CPFL_PIRATININGA"]

    # M-079: select_pdd_resource prioriza CSV contendo "pdd"
    pdd_picked = select_pdd_resource(
        [
            CkanResource(
                "other",
                "dicionario-campos.csv",
                "CSV",
                "https://dadosabertos.aneel.gov.br/dicionario.csv",
                ts_new,
                None,
            ),
            CkanResource(
                "pdd",
                "pdd-distribuicao-aneel.csv",
                "CSV",
                "https://dadosabertos.aneel.gov.br/pdd-distribuicao-aneel.csv",
                ts_old,
                None,
            ),
        ]
    )
    assert pdd_picked is not None and pdd_picked.resource_id == "pdd"


def test_circuit_breakers() -> None:
    sample = [
        {
            "id": "1",
            "sigla": "CPFL-PAULISTA",
            "b1": {"conv": {"tusd": 40_000, "te": 30_000}, "fio_b": 40_400},
            "b2": {"conv": {"tusd": 35_000, "te": 25_000}, "fio_b": 35_000},
            "a4": {
                "verde": {"fp": {"tusd": 20_000, "te": 25_000}, "fio_b": 10_000},
                "azul": {"fp": {"tusd": 18_000, "te": 25_000}, "fio_b": 9_000},
            },
        }
    ]
    # fio_b = 40_400 com tusd = 40_000 (exatamente +1% tolerância) deve passar
    validate_circuit_breakers(
        sample,
        archive_bytes=500,
        min_distribuidoras=1,
        require_top_concessionarias=False,
    )

    with pytest.raises(RuntimeError, match="abaixo do mínimo"):
        validate_circuit_breakers(
            sample,
            archive_bytes=500,
            min_distribuidoras=2,
            require_top_concessionarias=False,
        )

    with pytest.raises(RuntimeError, match="excede teto"):
        validate_circuit_breakers(
            sample,
            archive_bytes=60_001,
            min_distribuidoras=1,
            max_archive_bytes=60_000,
            require_top_concessionarias=False,
        )

    with pytest.raises(RuntimeError, match="concessionárias obrigatórias ausentes"):
        validate_circuit_breakers(
            sample,
            archive_bytes=500,
            min_distribuidoras=1,
            require_top_concessionarias=True,
        )

    over_fio_b = [
        {
            "id": "1",
            "sigla": "CPFL-PAULISTA",
            "b1": {"conv": {"tusd": 40_000, "te": 30_000}, "fio_b": 40_401},
        }
    ]
    with pytest.raises(RuntimeError, match=r"b1\.conv"):
        validate_circuit_breakers(
            over_fio_b,
            archive_bytes=500,
            min_distribuidoras=1,
            require_top_concessionarias=False,
        )

    zero_b1 = [
        {
            "id": "1",
            "sigla": "CPFL-PAULISTA",
            "b1": {"conv": {"tusd": 0, "te": 0}, "fio_b": 0},
        }
    ]
    with pytest.raises(RuntimeError, match=r"b1\.conv\.tusd deve ser > 0"):
        validate_circuit_breakers(
            zero_b1,
            archive_bytes=500,
            min_distribuidoras=1,
            require_top_concessionarias=False,
        )

    over_b2 = [
        {
            "id": "1",
            "sigla": "CPFL-PAULISTA",
            "b1": {"conv": {"tusd": 40_000, "te": 30_000}, "fio_b": 15_000},
            "b2": {"conv": {"tusd": 20_000, "te": 25_000}, "fio_b": 25_000},
        }
    ]
    with pytest.raises(RuntimeError, match=r"b2\.conv"):
        validate_circuit_breakers(
            over_b2,
            archive_bytes=500,
            min_distribuidoras=1,
            require_top_concessionarias=False,
        )

    over_a4 = [
        {
            "id": "1",
            "sigla": "CPFL-PAULISTA",
            "b1": {"conv": {"tusd": 40_000, "te": 30_000}, "fio_b": 15_000},
            "a4": {"verde": {"fp": {"tusd": 10_000, "te": 20_000}, "fio_b": 12_000}},
        }
    ]
    with pytest.raises(RuntimeError, match=r"a4\.verde\.fp"):
        validate_circuit_breakers(
            over_a4,
            archive_bytes=500,
            min_distribuidoras=1,
            require_top_concessionarias=False,
        )

    bad_median = [
        {
            "id": "1",
            "sigla": "CPFL-PAULISTA",
            "b1": {"conv": {"tusd": 2_000, "te": 1_000}, "fio_b": 500},
        }
    ]
    with pytest.raises(RuntimeError, match="mediana nacional b1_total"):
        validate_circuit_breakers(
            bad_median,
            archive_bytes=500,
            min_distribuidoras=1,
            require_top_concessionarias=False,
        )

    neg_te = [
        {
            "id": "1",
            "sigla": "CPFL-PAULISTA",
            "b1": {"conv": {"tusd": 40_000, "te": -1}, "fio_b": 10_000},
        }
    ]
    with pytest.raises(RuntimeError, match="valor negativo"):
        validate_circuit_breakers(
            neg_te,
            archive_bytes=500,
            min_distribuidoras=1,
            require_top_concessionarias=False,
        )

    missing_b1 = [{"id": "1", "sigla": "A", "b1": None}]
    with pytest.raises(RuntimeError, match=r"b1\.conv ausente"):
        validate_circuit_breakers(
            missing_b1,
            archive_bytes=500,
            min_distribuidoras=1,
            max_missing_b1_ratio=Decimal("0.05"),
            require_top_concessionarias=False,
        )


def test_parquet_csv_hybrid_selection() -> None:
    as_of = date(2026, 12, 29)
    ts_csv = datetime(2026, 12, 27, tzinfo=UTC)
    ts_pq_fresh = datetime(2026, 12, 22, tzinfo=UTC)
    ts_pq_stale = datetime(2026, 12, 10, tzinfo=UTC)

    assert should_use_parquet(
        year=2025,
        as_of=as_of,
        parquet_last_modified=None,
        csv_last_modified=ts_csv,
        pyarrow_available=True,
    )
    assert should_use_parquet(
        year=2026,
        as_of=as_of,
        parquet_last_modified=ts_pq_fresh,
        csv_last_modified=ts_csv,
        pyarrow_available=True,
    )
    assert not should_use_parquet(
        year=2026,
        as_of=as_of,
        parquet_last_modified=ts_pq_stale,
        csv_last_modified=ts_csv,
        pyarrow_available=True,
    )
    assert not should_use_parquet(
        year=2025,
        as_of=as_of,
        parquet_last_modified=ts_pq_fresh,
        csv_last_modified=ts_csv,
        pyarrow_available=False,
    )

    resources = [
        CkanResource(
            "csv-2025",
            "componentes-2025.csv",
            "CSV",
            "https://dadosabertos.aneel.gov.br/2025.csv",
            ts_csv,
            None,
        ),
        CkanResource(
            "pq-2025",
            "componentes-2025.parquet",
            "PARQUET",
            "https://dadosabertos.aneel.gov.br/2025.parquet",
            ts_pq_stale,
            None,
        ),
        CkanResource(
            "csv-2026",
            "componentes-2026.csv",
            "CSV",
            "https://dadosabertos.aneel.gov.br/2026.csv",
            ts_csv,
            None,
        ),
        CkanResource(
            "pq-2026",
            "componentes-2026.parquet",
            "PARQUET",
            "https://dadosabertos.aneel.gov.br/2026.parquet",
            ts_pq_stale,
            None,
        ),
    ]
    chosen_with_pa = dict(
        select_componentes_resources(resources, as_of=as_of, pyarrow_available=True)
    )
    assert chosen_with_pa[2025].format == "PARQUET"  # congelado
    assert chosen_with_pa[2026].format == "CSV"  # fallback por defasagem > 7d

    chosen_no_pa = dict(
        select_componentes_resources(resources, as_of=as_of, pyarrow_available=False)
    )
    assert chosen_no_pa[2025].format == "CSV"
    assert chosen_no_pa[2026].format == "CSV"

    # tarifas-distribuidoras sempre prefere CSV mesmo se Parquet existir
    t_res = select_tarifas_resource(
        [
            CkanResource(
                "pq",
                "tarifas.parquet",
                "PARQUET",
                "https://dadosabertos.aneel.gov.br/t.parquet",
                ts_csv,
                None,
            ),
            CkanResource(
                "csv",
                "tarifas.csv",
                "CSV",
                "https://dadosabertos.aneel.gov.br/t.csv",
                ts_pq_stale,
                None,
            ),
        ]
    )
    assert t_res.format == "CSV"


def test_http_security_blocks_untrusted_hosts_and_redirects(tmp_path: Path) -> None:
    def _evil_redirect(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"Location": "https://evil.example/data.csv"})

    with httpx.Client(transport=httpx.MockTransport(_evil_redirect)) as client:
        with pytest.raises(ValueError, match=r"não permitido|allowlist|host"):
            download_file_safe(
                "https://dadosabertos.aneel.gov.br/dataset/file.csv",
                tmp_path / "out.csv",
                client=client,
            )
        with pytest.raises(ValueError, match=r"não permitido|allowlist|host"):
            fetch_ckan_resources("5a583f3e-1646-4f67-bf0f-69db4203e89e", client=client)

    with pytest.raises(ValueError, match=r"HTTPS|https"):
        download_file_safe("http://dadosabertos.aneel.gov.br/file.csv", tmp_path / "out.csv")

    with pytest.raises(ValueError, match=r"package_id CKAN inválido"):
        fetch_ckan_resources("abc&foo=bar")


def test_postos_ponta_integrity() -> None:
    entries = load_postos_ponta(POSTOS_PONTA_PATH)
    assert len(entries) >= 35
    by_slug = {e.slug: e for e in entries}

    for entry in entries:
        assert entry.status in VALID_PONTA_STATUSES
        if entry.cnpj is not None:
            assert len(entry.cnpj) == 14 and entry.cnpj.isdigit()
        if entry.fonte_url is not None:
            assert entry.fonte_url.startswith("https://")
        if entry.ponta_ini is not None:
            assert entry.ponta_fim is not None
            assert is_valid_peak_window(entry.ponta_ini, entry.ponta_fim)
            delta = (parse_hhmm_minutes(entry.ponta_fim) - parse_hhmm_minutes(entry.ponta_ini)) % (
                24 * 60
            )
            assert delta == 180
        if entry.inter_antes_min is not None:
            assert entry.inter_antes_min >= 0
        if entry.inter_depois_min is not None:
            assert entry.inter_depois_min >= 0

    # Assimetrias confirmadas em docs/aneel-wbs22-audit.md
    for asym in ("cpfl_paulista", "rge", "energisa_mt"):
        assert by_slug[asym].inter_antes_min == 120
        assert by_slug[asym].inter_depois_min == 60

    # Divergências de janela de ponta permanecem nulas (não fabricadas)
    for ambig in ("energisa_se", "energisa_pb", "ceee_equatorial", "enel_rj"):
        assert by_slug[ambig].status == "divergencia_a_confirmar"
        assert by_slug[ambig].ponta_ini is None
        assert by_slug[ambig].ponta_fim is None


def test_etl_and_pyarrow_isolated_from_pypi_packaging() -> None:
    data = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    runtime_deps = " ".join(data["project"]["dependencies"]).lower()
    assert "pyarrow" not in runtime_deps

    dep_groups = data["dependency-groups"]
    assert any("pyarrow" in item.lower() for item in dep_groups["etl-aneel"])
    assert not any("pyarrow" in str(item).lower() for item in dep_groups["pages"])
    assert not any("pyarrow" in str(item).lower() for item in dep_groups["dev"])

    wheel_pkgs = data["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"]
    sdist_inc = data["tool"]["hatch"]["build"]["targets"]["sdist"]["only-include"]
    assert all("etl" not in p for p in wheel_pkgs)
    assert all("etl" not in p for p in sdist_inc)


def test_wbs226_etl_hygiene_security_and_placeholders(tmp_path: Path) -> None:
    import httpx
    from etl.aneel.build import validate_circuit_breakers
    from etl.aneel.schema import load_postos_ponta
    from etl.aneel.sources import classify_component

    # max_bytes, _MAX_REDIRECTS e redirect sem Location em download_file_safe
    def _no_loc(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(302)

    with (
        httpx.Client(transport=httpx.MockTransport(_no_loc)) as cli,
        pytest.raises(ValueError, match="Location"),
    ):
        download_file_safe(
            "https://dadosabertos.aneel.gov.br/a.csv",
            tmp_path / "a.csv",
            client=cli,
            max_bytes=1024,
        )

    def _loop_redir(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"Location": "https://dadosabertos.aneel.gov.br/a.csv"})

    with (
        httpx.Client(transport=httpx.MockTransport(_loop_redir)) as cli,
        pytest.raises(ValueError, match="redirect"),
    ):
        download_file_safe(
            "https://dadosabertos.aneel.gov.br/a.csv",
            tmp_path / "b.csv",
            client=cli,
            max_bytes=1024,
        )

    def _too_big(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"x" * 2048)

    with (
        httpx.Client(transport=httpx.MockTransport(_too_big)) as cli,
        pytest.raises(ValueError, match="limite"),
    ):
        download_file_safe(
            "https://dadosabertos.aneel.gov.br/c.csv",
            tmp_path / "c.csv",
            client=cli,
            max_bytes=128,
        )

    # energisa_minas_rio com ponta=None
    entries = load_postos_ponta(Path("etl/aneel/postos_ponta.json"))
    emr = next(e for e in entries if e.slug == "energisa_minas_rio")
    assert emr.status == "divergencia_a_confirmar"
    assert emr.inter_antes_min is None and emr.inter_depois_min is None

    # TE_CDE_ELET classificado como variante (nao exato)
    assert classify_component("TE_CDE_ELET") == ("CDE_TE", "TECDEELET", False)

    # Recovery mod-11 com 12 dígitos (00...) - ex.: 00123456000199 -> calcula DV real
    base12 = "001234560001"
    s1 = sum(int(d) * w for d, w in zip(base12, (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2), strict=True))
    dv1 = 0 if s1 % 11 < 2 else 11 - (s1 % 11)
    s2 = sum(
        int(d) * w
        for d, w in zip(base12 + str(dv1), (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2), strict=True)
    )
    dv2 = 0 if s2 % 11 < 2 else 11 - (s2 % 11)
    cnpj14_valid = base12 + str(dv1) + str(dv2)
    assert normalize_cnpj_with_recovery(cnpj14_valid[2:]) == (cnpj14_valid, True)

    # Placeholders de sigla "N A" e CNPJ "-", "N/A"
    tar_csv = tmp_path / "tar_ph.csv"
    tar_csv.write_text(
        "DatGeracaoConjuntoDados;DscREH;SigAgente;NumCNPJDistribuidora;DatInicioVigencia;"
        "DatFimVigencia;DscBaseTarifaria;DscSubGrupo;DscModalidadeTarifaria;DscClasse;"
        "DscSubClasse;DscDetalhe;NomPostoTarifario;DscUnidadeTerciaria;"
        "SigAgenteAcessante;VlrTUSD;VlrTE\n"
        "2026-12-28;REH 1/2026;N A;33.050.196/0001-88;2026-01-01;2027-01-01;"
        "Tarifa de Aplicação;B1;Convencional;Residencial;Residencial;Não se aplica;"
        "Não se aplica;MWh;Não se aplica;400,00;300,00\n"
        "2026-12-28;REH 1/2026;DEMO DIST;-;2026-01-01;2027-01-01;"
        "Tarifa de Aplicação;B1;Convencional;Residencial;Residencial;Não se aplica;"
        "Não se aplica;MWh;Não se aplica;400,00;300,00\n"
        "2026-12-28;REH 1/2026;DEMO DIST 2;N/A;2026-01-01;2027-01-01;"
        "Tarifa de Aplicação;B1;Convencional;Residencial;Residencial;Não se aplica;"
        "Não se aplica;MWh;Não se aplica;400,00;300,00\n",
        encoding="utf-8",
    )
    stats = ParseStats()
    rows = parse_tarifas_file(tar_csv, stats=stats)
    assert [r.sigla for r in rows] == ["DEMO DIST", "DEMO DIST 2"]
    assert stats.dropped_pii_count == 0

    # PDD contabiliza CPF em stats.dropped_pii_count
    pdd_csv = tmp_path / "pdd_cpf.csv"
    pdd_csv.write_text(
        "SigAgente,NumCPFCNPJ,SigUF\n123.456.789-01,,SP\nOK DIST,33050196000188,SP\n",
        encoding="utf-8",
    )
    pdd_stats = ParseStats()
    parse_pdd_ufs(pdd_csv, stats=pdd_stats)
    assert pdd_stats.dropped_pii_count == 1

    # Hints exigem len(s) >= 2 (ignora sigla de 1 char) e mostram candidatos próximos
    with pytest.raises(RuntimeError, match="CPFL_PIRATININGA ~"):
        validate_circuit_breakers(
            [
                {"id": "1", "sigla": "C", "b1": {"conv": {"tusd": 1, "te": 1}, "fio_b": 1}},
                {
                    "id": "2",
                    "sigla": "CPFL-OUTRA",
                    "b1": {"conv": {"tusd": 1, "te": 1}, "fio_b": 1},
                },
            ],
            archive_bytes=100,
            min_distribuidoras=1,
            require_top_concessionarias=True,
        )
