"""Testes unitários, versionamento normativo, CLI, HTTP e Zero-PII do domínio `tributario`."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from click.testing import CliRunner
from pydantic import ValidationError
from starlette.testclient import TestClient

from direitos_br.cli import main
from direitos_br.domains.tributario import (
    CashbackReformaInput,
    IrDoencaGraveInput,
    IrpfAnualInput,
    TributarioStatus,
    list_tributario_parameter_versions,
    load_tributario_params,
    run_cashback_reforma,
    run_ir_doenca_grave,
    run_irpf_anual,
)
from direitos_br.http_app import create_http_app


def _assert_no_double_brl(payload: object) -> None:
    assert "R$ R$" not in str(payload)


def test_tributario_params_version_date_routing() -> None:
    versions = list_tributario_parameter_versions()
    assert [v.version for v in versions] == ["2026-01", "2026-10", "2027-01"]
    assert versions[0].provisional is False
    assert versions[1].provisional is False
    assert versions[2].provisional is True

    jan26 = load_tributario_params(date(2026, 6, 15))
    assert jan26.meta.version == "2026-01"
    assert jan26.cashback_reforma.cashback_cbs_ativo is False
    assert len(jan26.ir_doenca_grave.doencas_rol_taxativo) == 18

    out26 = load_tributario_params(date(2026, 11, 1))
    assert out26.meta.version == "2026-10"
    assert out26.cashback_reforma.cashback_cbs_ativo is False

    jan27 = load_tributario_params(date(2027, 1, 15))
    assert jan27.meta.version == "2027-01"
    assert jan27.meta.provisional is True
    assert jan27.cashback_reforma.cashback_cbs_ativo is True

    with pytest.raises(ValueError, match="anterior à primeira tabela"):
        load_tributario_params(date(2025, 12, 31))


def test_ir_doenca_grave_rules() -> None:
    elegivel = run_ir_doenca_grave(
        IrDoencaGraveInput(
            condicao_medica="neoplasia_maligna",
            tipo_rendimento="aposentadoria_inss_rpps",
            possui_laudo_medico_oficial=True,
            ir_retido_mensal_medio=Decimal("650.00"),
            meses_desde_diagnostico_com_ir=80,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert elegivel.status == TributarioStatus.ELEGIVEL
    assert elegivel.no_rol_taxativo is True
    assert elegivel.isencao_aplicavel is True
    assert elegivel.via_administrativa_pronta is True
    assert elegivel.meses_restituiveis == 60
    assert elegivel.economia_anual_estimada == Decimal("8450.00")
    assert elegivel.restituicao_retroativa_estimada == Decimal("39000.00")
    assert elegivel.cabe_jef is True
    _assert_no_double_brl(elegivel.model_dump())

    ativa = run_ir_doenca_grave(
        IrDoencaGraveInput(
            condicao_medica="cardiopatia_grave",
            tipo_rendimento="salario_ativa",
            ir_retido_mensal_medio=Decimal("1000.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert ativa.status == TributarioStatus.NAO_ELEGIVEL
    assert ativa.no_rol_taxativo is True
    assert ativa.isencao_aplicavel is False

    misto_sumulas = run_ir_doenca_grave(
        IrDoencaGraveInput(
            condicao_medica="fibrose_cistica",
            tipo_rendimento="misto_aposentadoria_e_ativa",
            possui_laudo_medico_oficial=False,
            possui_laudo_medico_particular=True,
            doenca_em_remissao_sem_sintomas=True,
            ir_retido_mensal_medio=Decimal("2500.00"),
            meses_desde_diagnostico_com_ir=60,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert misto_sumulas.status == TributarioStatus.ELEGIVEL_COM_RESSALVAS
    assert misto_sumulas.isencao_aplicavel is True
    assert misto_sumulas.isencao_parcial_apenas_inatividade is True
    assert misto_sumulas.via_judicial_dispensa_laudo_oficial is True
    assert misto_sumulas.cabe_jef is False
    assert any("Súmula 627" in r for r in misto_sumulas.ressalvas)

    fora_rol = run_ir_doenca_grave(
        IrDoencaGraveInput(
            condicao_medica="outra_nao_listada",
            tipo_rendimento="aposentadoria_inss_rpps",
        ),
        reference_date=date(2026, 11, 1),
    )
    assert fora_rol.status == TributarioStatus.NAO_ELEGIVEL
    assert fora_rol.no_rol_taxativo is False
    assert fora_rol.isencao_aplicavel is False


def test_irpf_anual_rules_and_lei_15270_reduction() -> None:
    isento_60k = run_irpf_anual(
        IrpfAnualInput(rendimentos_tributaveis_anuais=Decimal("58000.00")),
        reference_date=date(2026, 11, 1),
    )
    assert isento_60k.imposto_devido_simplificado == Decimal("0.00")
    assert isento_60k.desconto_simplificado == Decimal("11600.00")
    assert isento_60k.reducao_lei_15270_simplificado > Decimal("0.00")

    transicao = run_irpf_anual(
        IrpfAnualInput(rendimentos_tributaveis_anuais=Decimal("75000.00")),
        reference_date=date(2026, 11, 1),
    )
    assert transicao.reducao_lei_15270_simplificado > Decimal("0.00")
    assert transicao.imposto_devido_simplificado < transicao.imposto_tabela_simplificado

    completa_vence = run_irpf_anual(
        IrpfAnualInput(
            rendimentos_tributaveis_anuais=Decimal("120000.00"),
            contribuicao_previdencia_oficial=Decimal("12000.00"),
            numero_dependentes=2,
            despesas_medicas_anuais=Decimal("18000.00"),
            despesas_educacao_anuais=Decimal("12000.00"),
            qtd_pessoas_educacao=2,
            contribuicao_pgbl_anual=Decimal("20000.00"),
            irrf_retido_ou_carne_leao_anual=Decimal("9500.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert completa_vence.modelo_mais_vantajoso == "completo"
    assert completa_vence.desconto_simplificado == Decimal("17640.00")
    assert completa_vence.deducao_educacao_aproveitada == Decimal("7123.00")
    assert completa_vence.deducao_pgbl_aproveitada == Decimal("14400.00")
    assert completa_vence.economia_escolha > Decimal("0.00")
    assert completa_vence.saldo_completo < Decimal("0.00")

    altas_rendas = run_irpf_anual(
        IrpfAnualInput(
            rendimentos_tributaveis_anuais=Decimal("100000.00"),
            outros_rendimentos_isentos_ou_exclusivos_anuais=Decimal("600000.00"),
            aposentado_65_mais=True,
            contribuicao_pgbl_anual=Decimal("5000.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert altas_rendas.alerta_altas_rendas is True
    assert altas_rendas.status == TributarioStatus.ELEGIVEL_COM_RESSALVAS
    assert altas_rendas.deducao_pgbl_aproveitada == Decimal("5000.00")
    _assert_no_double_brl(altas_rendas.model_dump())


def test_cashback_reforma_rules_across_years() -> None:
    prep_2026 = run_cashback_reforma(
        CashbackReformaInput(
            inscrito_cadunico=True,
            cpf_regular=True,
            reside_no_brasil=True,
            renda_familiar_mensal=Decimal("1621.00"),
            membros_familia=3,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert prep_2026.status == TributarioStatus.AGUARDANDO_VIGENCIA
    assert prep_2026.criterios_elegiveis is True
    assert prep_2026.cashback_cbs_ativo_na_data is False
    assert prep_2026.cashback_mensal_vigente_na_data == Decimal("0.00")
    assert prep_2026.cashback_mensal_fase_2027_cbs > Decimal("0.00")
    assert prep_2026.cashback_mensal_fase_plena_cbs_ibs > prep_2026.cashback_mensal_fase_2027_cbs

    ativo_2027 = run_cashback_reforma(
        CashbackReformaInput(
            inscrito_cadunico=True,
            renda_familiar_mensal=Decimal("1621.00"),
            membros_familia=3,
        ),
        reference_date=date(2027, 1, 15),
    )
    assert ativo_2027.status == TributarioStatus.ELEGIVEL
    assert ativo_2027.cashback_cbs_ativo_na_data is True
    assert ativo_2027.cashback_mensal_vigente_na_data == ativo_2027.cashback_mensal_fase_2027_cbs
    assert any("10.40%" in r for r in ativo_2027.ressalvas)
    assert any("01/03/2027" in r for r in ativo_2027.ressalvas)

    sem_cadunico = run_cashback_reforma(
        CashbackReformaInput(
            inscrito_cadunico=False,
            renda_familiar_mensal=Decimal("1000.00"),
            membros_familia=3,
        ),
        reference_date=date(2027, 1, 15),
    )
    assert sem_cadunico.status == TributarioStatus.NAO_ELEGIVEL
    assert sem_cadunico.criterios_elegiveis is False


@pytest.mark.parametrize(
    "pii_key",
    [
        "numero_recibo_irpf",
        "recibo_irpf",
        "titulo_eleitoral",
        "laudo_numero",
        "chave_nfe",
        "numero_nfe",
        "cpf",
        "nome",
    ],
)
def test_tributario_zero_pii_rejection(pii_key: str) -> None:
    with pytest.raises(ValidationError):
        IrDoencaGraveInput.model_validate({"condicao_medica": "neoplasia_maligna", pii_key: "X"})
    with pytest.raises(ValidationError):
        IrpfAnualInput.model_validate({"rendimentos_tributaveis_anuais": "50000", pii_key: "X"})
    with pytest.raises(ValidationError):
        CashbackReformaInput.model_validate({"renda_familiar_mensal": "1500", pii_key: "X"})


def test_tributario_cli_and_http(tmp_path: Path) -> None:
    runner = CliRunner()

    res_params = runner.invoke(main, ["tributario", "params", "--date", "2026-11-01"])
    assert res_params.exit_code == 0
    assert "2026-10" in res_params.output

    res_dg = runner.invoke(
        main,
        [
            "tributario",
            "ir-doenca-grave",
            "--condicao",
            "neoplasia_maligna",
            "--tipo-rendimento",
            "aposentadoria_inss_rpps",
            "--laudo-oficial",
            "--ir-retido-mensal",
            "500.00",
            "--meses-retroativos",
            "12",
            "--date",
            "2026-11-01",
            "--json",
        ],
    )
    assert res_dg.exit_code == 0, res_dg.output
    assert json.loads(res_dg.output)["restituicao_retroativa_estimada"] == "6000.00"

    res_irpf = runner.invoke(
        main,
        [
            "tributario",
            "irpf-anual",
            "--rendimentos",
            "120000.00",
            "--previdencia-oficial",
            "12000.00",
            "--despesas-medicas",
            "15000.00",
            "--date",
            "2026-11-01",
            "--json",
        ],
    )
    assert res_irpf.exit_code == 0, res_irpf.output
    assert json.loads(res_irpf.output)["modelo_mais_vantajoso"] == "completo"

    res_cb = runner.invoke(
        main,
        ["tributario", "cashback", "--date", "2027-01-15", "--json"],
    )
    assert res_cb.exit_code == 0, res_cb.output
    assert json.loads(res_cb.output)["status"] == "elegivel"

    bad_json = tmp_path / "pii_trib.json"
    bad_json.write_text('{"numero_recibo_irpf": "123456"}', "utf-8")
    res_pii = runner.invoke(main, ["tributario", "irpf-anual", "--input-json", str(bad_json)])
    assert res_pii.exit_code != 0

    app = create_http_app(serve_web=False)
    with TestClient(app) as client:
        assert client.get("/api/v1/tributario/params").status_code == 200
        r_dg = client.post(
            "/api/v1/tributario/ir-doenca-grave?data_referencia=2026-11-01",
            json={"condicao_medica": "cardiopatia_grave", "ir_retido_mensal_medio": "400.00"},
        )
        assert r_dg.status_code == 200
        assert r_dg.json()["economia_anual_estimada"] == "5200.00"

        r_ir = client.post(
            "/api/v1/tributario/irpf-anual",
            json={"rendimentos_tributaveis_anuais": "58000.00"},
        )
        assert r_ir.status_code == 200
        assert r_ir.json()["imposto_devido_simplificado"] == "0.00"

        r_cb = client.post(
            "/api/v1/tributario/cashback?data_referencia=2027-01-15",
            json={"inscrito_cadunico": True, "renda_familiar_mensal": "1500.00"},
        )
        assert r_cb.status_code == 200
        assert r_cb.json()["cashback_cbs_ativo_na_data"] is True

        r_pii = client.post(
            "/api/v1/tributario/irpf-anual",
            json={"rendimentos_tributaveis_anuais": "50000.00", "chave_nfe": "SECRET999"},
        )
        assert r_pii.status_code == 422
        assert "SECRET999" not in r_pii.text
