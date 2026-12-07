"""Testes unitários, versionamento normativo, CLI, HTTP e Zero-PII do domínio `justica`."""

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
from direitos_br.domains.justica import (
    GratuidadeAcessoInput,
    JusticaStatus,
    PensaoAlimenticiaInput,
    list_justica_parameter_versions,
    load_justica_params,
    run_gratuidade_acesso,
    run_pensao_alimenticia,
)
from direitos_br.http_app import create_http_app


def _assert_no_double_brl(payload: object) -> None:
    assert "R$ R$" not in str(payload)


def test_justica_params_version_date_routing() -> None:
    versions = list_justica_parameter_versions()
    assert [v.version for v in versions] == ["2026-01", "2026-10", "2027-01"]
    assert versions[0].provisional is False
    assert versions[1].provisional is False
    assert versions[2].provisional is True

    jan26 = load_justica_params(date(2026, 6, 15))
    assert jan26.meta.version == "2026-01"
    assert jan26.gratuidade_acesso.dpu_renda_familiar_max_sm == Decimal("2.00")
    assert jan26.gratuidade_acesso.dpu_saude_renda_familiar_max_sm == Decimal("5.00")

    out26 = load_justica_params(date(2026, 11, 1))
    assert out26.meta.version == "2026-10"

    jan27 = load_justica_params(date(2027, 1, 15))
    assert jan27.meta.version == "2027-01"
    assert jan27.meta.provisional is True
    assert jan27.gratuidade_acesso.salario_minimo == Decimal("1744.00")

    with pytest.raises(ValueError, match="anterior à primeira tabela"):
        load_justica_params(date(2025, 12, 31))


def test_gratuidade_acesso_routing_rules() -> None:
    dpu_ok = run_gratuidade_acesso(
        GratuidadeAcessoInput(
            tipo_causa="federal_inss_caixa_rfb",
            valor_causa=Decimal("50000.00"),
            renda_familiar_mensal=Decimal("3600.00"),
            gastos_saude_ou_extraordinarios_mensais=Decimal("500.00"),
            membros_familia=3,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert dpu_ok.defensoria_competente == "DPU"
    assert dpu_ok.renda_familiar_aferida == Decimal("3100.00")
    assert dpu_ok.presuncao_defensoria_atendida is True
    assert dpu_ok.cabe_sem_advogado_1a_instancia is True
    assert "Juizado Especial Federal" in dpu_ok.orgao_judicial_indicado
    assert dpu_ok.status == JusticaStatus.DIREITO_CONFIGURADO

    dpu_saude_5sm = run_gratuidade_acesso(
        GratuidadeAcessoInput(
            tipo_causa="saude_sus_federal",
            valor_causa=Decimal("80000.00"),
            renda_familiar_mensal=Decimal("6500.00"),
            membros_familia=4,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert dpu_saude_5sm.defensoria_competente == "DPU"
    assert dpu_saude_5sm.presuncao_defensoria_atendida is True
    assert dpu_saude_5sm.cabe_sem_advogado_1a_instancia is True

    clt_abaixo_40 = run_gratuidade_acesso(
        GratuidadeAcessoInput(
            tipo_causa="trabalhista_clt",
            renda_familiar_mensal=Decimal("3000.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert clt_abaixo_40.defensoria_competente == "sindicato_oab_ou_npjs"
    assert clt_abaixo_40.clt_gratuidade_objetiva_40_rgps is True

    jec_complexa = run_gratuidade_acesso(
        GratuidadeAcessoInput(
            tipo_causa="civel_consumidor_particular",
            valor_causa=Decimal("10000.00"),
            renda_familiar_mensal=Decimal("6500.00"),
            membros_familia=2,
            demanda_pericia_complexa=True,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert jec_complexa.defensoria_competente == "DPE"
    assert jec_complexa.presuncao_defensoria_atendida is False
    assert jec_complexa.cabe_sem_advogado_1a_instancia is False
    assert jec_complexa.status == JusticaStatus.ATENCAO_PROCEDIMENTO

    familia = run_gratuidade_acesso(
        GratuidadeAcessoInput(
            tipo_causa="familia_pensao_guarda",
            valor_causa=Decimal("12000.00"),
            renda_familiar_mensal=Decimal("2000.00"),
            membros_familia=2,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert "Vara de Família" in familia.orgao_judicial_indicado
    assert familia.teto_juizado_aplicavel == Decimal("0.00")
    _assert_no_double_brl(familia.model_dump())


def test_pensao_alimenticia_scenarios() -> None:
    prisao_3m = run_pensao_alimenticia(
        PensaoAlimenticiaInput(
            cenario="execucao_atraso",
            possui_titulo_judicial_ou_acordo_homologado=True,
            valor_parcela_mensal=Decimal("600.00"),
            parcelas_atrasadas_total=3,
            ganhos_liquidos_alimentante=Decimal("3000.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert prisao_3m.status == JusticaStatus.DIREITO_CONFIGURADO
    assert prisao_3m.rito_prisao_aplicavel is True
    assert prisao_3m.parcelas_rito_prisao == 3
    assert prisao_3m.parcelas_rito_penhora == 0
    assert prisao_3m.valor_principal_rito_prisao == Decimal("1800.00")
    assert prisao_3m.teto_desconto_folha_mensal == Decimal("1500.00")
    assert prisao_3m.margem_adicional_atrasados_folha == Decimal("900.00")

    misto_6m = run_pensao_alimenticia(
        PensaoAlimenticiaInput(
            cenario="execucao_atraso",
            valor_parcela_mensal=Decimal("500.00"),
            parcelas_atrasadas_total=6,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert misto_6m.status == JusticaStatus.ELEGIVEL_COM_RESSALVAS
    assert misto_6m.parcelas_rito_prisao == 3
    assert misto_6m.parcelas_rito_penhora == 3
    assert misto_6m.valor_total_principal_atraso == Decimal("3000.00")

    sem_titulo = run_pensao_alimenticia(
        PensaoAlimenticiaInput(
            cenario="execucao_atraso",
            possui_titulo_judicial_ou_acordo_homologado=False,
            parcelas_atrasadas_total=2,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert sem_titulo.status == JusticaStatus.ATENCAO_PROCEDIMENTO
    assert sem_titulo.rito_prisao_aplicavel is False

    zero_atraso = run_pensao_alimenticia(
        PensaoAlimenticiaInput(cenario="execucao_atraso", parcelas_atrasadas_total=0),
        reference_date=date(2026, 11, 1),
    )
    assert zero_atraso.status == JusticaStatus.NAO_APLICAVEL

    reaj_sm = run_pensao_alimenticia(
        PensaoAlimenticiaInput(
            cenario="reajuste_anual",
            base_reajuste="salario_minimo",
            percentual_salario_minimo=Decimal("30.00"),
            valor_parcela_mensal=Decimal("455.40"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert reaj_sm.valor_parcela_reajustada == Decimal("486.30")
    assert reaj_sm.diferenca_reajuste_mensal == Decimal("30.90")

    reaj_ind = run_pensao_alimenticia(
        PensaoAlimenticiaInput(
            cenario="reajuste_anual",
            base_reajuste="percentual_indice",
            valor_parcela_mensal=Decimal("1000.00"),
            indice_reajuste_pct=Decimal("4.83"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert reaj_ind.valor_parcela_reajustada == Decimal("1048.30")
    assert reaj_ind.diferenca_reajuste_mensal == Decimal("48.30")

    maior_18 = run_pensao_alimenticia(
        PensaoAlimenticiaInput(
            cenario="maioridade_exoneracao",
            idade_alimentando=19,
            alimentando_estudante_tecnico_ou_superior=True,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert maior_18.exoneracao_automatica_proibida is True
    assert maior_18.status == JusticaStatus.ATENCAO_PROCEDIMENTO
    assert "Súmula 358" in maior_18.resumo

    revisao = run_pensao_alimenticia(
        PensaoAlimenticiaInput(
            cenario="revisao_valor",
            ganhos_liquidos_alimentante=Decimal("4000.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert revisao.status == JusticaStatus.ELEGIVEL_COM_RESSALVAS
    assert "Súmula 621" in revisao.resumo
    _assert_no_double_brl(revisao.model_dump())


@pytest.mark.parametrize(
    "pii_key",
    [
        "numero_vara",
        "oab",
        "numero_oab",
        "numero_autos",
        "processo_judicial",
        "certidao_nascimento",
        "certidao_casamento",
        "nome_alimentando",
        "nome_alimentante",
        "nome_filho",
        "nome_ex_conjuge",
        "cpf",
        "nome",
    ],
)
def test_justica_zero_pii_rejection(pii_key: str) -> None:
    with pytest.raises(ValidationError):
        GratuidadeAcessoInput.model_validate({"renda_familiar_mensal": "2000.00", pii_key: "X"})
    with pytest.raises(ValidationError):
        PensaoAlimenticiaInput.model_validate({"valor_parcela_mensal": "500.00", pii_key: "X"})


def test_justica_cli_and_http(tmp_path: Path) -> None:
    runner = CliRunner()

    res_params = runner.invoke(main, ["justica", "params", "--date", "2026-11-01"])
    assert res_params.exit_code == 0
    assert "2026-10" in res_params.output

    res_grat = runner.invoke(
        main,
        [
            "justica",
            "gratuidade",
            "--tipo-causa",
            "federal_inss_caixa_rfb",
            "--valor-causa",
            "30000.00",
            "--renda-familiar",
            "2500.00",
            "--membros",
            "3",
            "--date",
            "2026-11-01",
            "--json",
        ],
    )
    assert res_grat.exit_code == 0, res_grat.output
    assert json.loads(res_grat.output)["defensoria_competente"] == "DPU"

    res_pen = runner.invoke(
        main,
        [
            "justica",
            "pensao",
            "--cenario",
            "execucao_atraso",
            "--valor-parcela",
            "600.00",
            "--parcelas-atrasadas",
            "5",
            "--date",
            "2026-11-01",
            "--json",
        ],
    )
    assert res_pen.exit_code == 0, res_pen.output
    pen_data = json.loads(res_pen.output)
    assert pen_data["parcelas_rito_prisao"] == 3
    assert pen_data["parcelas_rito_penhora"] == 2

    bad_json = tmp_path / "pii_just.json"
    bad_json.write_text('{"numero_autos": "0001-22.2026.8.26.0100"}', "utf-8")
    res_pii = runner.invoke(main, ["justica", "gratuidade", "--input-json", str(bad_json)])
    assert res_pii.exit_code != 0

    app = create_http_app(serve_web=False)
    with TestClient(app) as client:
        assert client.get("/api/v1/justica/params").status_code == 200
        r_g = client.post(
            "/api/v1/justica/gratuidade?data_referencia=2026-11-01",
            json={"tipo_causa": "civel_consumidor_particular", "valor_causa": "15000.00"},
        )
        assert r_g.status_code == 200
        assert r_g.json()["cabe_sem_advogado_1a_instancia"] is True

        r_p = client.post(
            "/api/v1/justica/pensao?data_referencia=2026-11-01",
            json={"cenario": "maioridade_exoneracao", "idade_alimentando": 18},
        )
        assert r_p.status_code == 200
        assert r_p.json()["exoneracao_automatica_proibida"] is True

        r_pii = client.post(
            "/api/v1/justica/pensao",
            json={"cenario": "execucao_atraso", "nome_alimentando": "JOAO_SECRET"},
        )
        assert r_pii.status_code == 422
        assert "JOAO_SECRET" not in r_pii.text
