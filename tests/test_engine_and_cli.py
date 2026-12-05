"""Testes integrados do orquestrador checkup e dos comandos Click CLI."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from click.testing import CliRunner

from direitos_br.cli import main
from direitos_br.engine import run_checkup
from direitos_br.models import HouseholdProfile, PersonProfile


def test_run_checkup_counts_all_11_programs() -> None:
    profile = HouseholdProfile(
        membros=[
            PersonProfile(idade=30, renda_mensal=Decimal("300.00"), pessoa_que_menstrua=True),
            PersonProfile(
                idade=17,
                estudante_ensino_medio_publico=True,
                modalidade_ensino_medio="regular",
                ano_ensino_medio=3,
            ),
            PersonProfile(idade=4),
        ]
    )
    report = run_checkup(profile, reference_date=date(2026, 10, 1))
    assert report.versao_parametros == "2026-10"
    assert len(report.programas) == 11
    assert report.total_elegiveis >= 6


def test_cli_params_demo_checkup_and_pii_rejection(tmp_path: Path) -> None:
    runner = CliRunner()

    res_params = runner.invoke(main, ["params", "--list"])
    assert res_params.exit_code == 0
    assert "2026-01" in res_params.output
    assert "2026-10" in res_params.output
    assert "2027-01 [PROVISÓRIO]" in res_params.output

    res_demo = runner.invoke(main, ["demo", "--date", "2026-10-01", "--json"])
    assert res_demo.exit_code == 0
    parsed_demo = json.loads(res_demo.output)
    assert len(parsed_demo) == 3
    caso2_bpc = next(
        p for p in parsed_demo[1]["checkup"]["programas"] if p["programa_id"] == "bpc_loas"
    )
    assert caso2_bpc["status"] == "potentially_eligible_judicial"

    valid_file = tmp_path / "familia.json"
    valid_file.write_text(
        json.dumps(
            {
                "membros": [
                    {"idade": 35, "renda_mensal": "200.00"},
                    {"idade": 5},
                ]
            }
        ),
        encoding="utf-8",
    )
    res_checkup = runner.invoke(
        main,
        ["checkup", "--input", str(valid_file), "--date", "2026-10-01", "--json"],
    )
    assert res_checkup.exit_code == 0
    report_json = json.loads(res_checkup.output)
    assert report_json["versao_parametros"] == "2026-10"
    assert len(report_json["programas"]) == 11

    pii_file = tmp_path / "pii.json"
    pii_file.write_text(
        json.dumps(
            {
                "membros": [{"idade": 35, "cpf": "12345678900"}],
            }
        ),
        encoding="utf-8",
    )
    res_pii = runner.invoke(main, ["checkup", "--input", str(pii_file)])
    assert res_pii.exit_code != 0
    assert "zero-PII" in res_pii.output


def test_cli_phase2_commands(tmp_path: Path) -> None:
    runner = CliRunner()

    sd_file = tmp_path / "sd.json"
    sd_file.write_text(
        json.dumps({"media_ultimos_3_salarios": "2500.00", "meses_trabalhados_janela": 24}),
        encoding="utf-8",
    )
    res_sd = runner.invoke(
        main, ["seguro-desemprego", "--input", str(sd_file), "--date", "2026-10-01", "--json"]
    )
    assert res_sd.exit_code == 0
    assert json.loads(res_sd.output)["quantidade_parcelas"] == 5

    ab_file = tmp_path / "abono.json"
    ab_file.write_text(
        json.dumps(
            {
                "anos_cadastro_pis_pasep": 6,
                "meses_trabalhados_ano_base": 4,
                "remuneracao_media_mensal_ano_base": "2200.00",
            }
        ),
        encoding="utf-8",
    )
    res_ab = runner.invoke(
        main, ["abono-salarial", "--input", str(ab_file), "--date", "2026-10-01", "--json"]
    )
    assert res_ab.exit_code == 0
    assert json.loads(res_ab.output)["valor_abono"] == "541.00"

    inss_file = tmp_path / "inss.json"
    inss_file.write_text(
        json.dumps({"sexo": "F", "idade_anos": 63, "tempo_contribuicao_anos": "30.0"}),
        encoding="utf-8",
    )
    res_inss = runner.invoke(
        main, ["inss", "--input", str(inss_file), "--date", "2027-01-01", "--json"]
    )
    assert res_inss.exit_code == 0
    inss_json = json.loads(res_inss.output)
    assert inss_json["versao_parametros"] == "2027-01"
    assert inss_json["provisional"] is True

    pronaf_file = tmp_path / "pronaf.json"
    pronaf_file.write_text(
        json.dumps(
            {
                "renda_bruta_anual_familiar": "40000.00",
                "producao_alimentos_cesta_basica_ou_organicos": True,
            }
        ),
        encoding="utf-8",
    )
    res_pronaf = runner.invoke(
        main, ["pronaf", "--input", str(pronaf_file), "--date", "2026-10-01", "--json"]
    )
    assert res_pronaf.exit_code == 0
    assert json.loads(res_pronaf.output)["elegivel_enquadramento_geral"] is True
