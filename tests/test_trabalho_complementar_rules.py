"""Testes unitários de Trabalho Complementar (Empregado Doméstico DAE e Adicionais CLT)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from direitos_br.engine import run_adicionais_clt, run_empregado_domestico
from direitos_br.models import AdicionaisCltInput, EmpregadoDomesticoInput

REF_2026_11 = date(2026, 11, 1)

V022_PII_KEYS: tuple[str, ...] = (
    "matricula_imovel",
    "inscricao_imobiliaria",
    "iptu_numero",
    "nome_locador",
    "nome_locatario",
    "nome_fiador",
    "creci",
    "numero_creci",
    "esocial_codigo",
    "codigo_acesso_esocial",
    "numero_dae",
    "nis_empregado",
)


def test_empregado_domestico_sm_dae_e_alertas() -> None:
    sm_res = run_empregado_domestico(
        EmpregadoDomesticoInput(
            salario_bruto=Decimal("1621.00"),
            dias_trabalhados_semana=5,
            dependentes_salario_familia=1,
            incluir_provisao_mensal_ferias_13=True,
        ),
        reference_date=REF_2026_11,
    )
    assert sm_res.status == "enquadramento_domestico"
    assert sm_res.caracteriza_vinculo_domestico is True
    assert sm_res.inss_patronal == Decimal("129.68")
    assert sm_res.gilrat == Decimal("12.97")
    assert sm_res.fgts_mensal == Decimal("129.68")
    assert sm_res.fgts_reserva_indenizatoria == Decimal("51.87")
    assert sm_res.total_encargos_patronais == Decimal("324.20")
    assert sm_res.salario_familia_elegivel is True
    assert sm_res.salario_familia_valor == Decimal("67.54")
    assert (
        sm_res.total_guia_dae
        == sm_res.total_encargos_patronais
        + sm_res.inss_empregado
        + sm_res.irrf_empregado
        - sm_res.salario_familia_valor
    )
    assert sm_res.provisao_mensal_ferias_13_encargos > Decimal("0.00")
    assert (
        sm_res.custo_mensal_real_com_provisoes
        == sm_res.custo_mensal_desembolso_empregador + sm_res.provisao_mensal_ferias_13_encargos
    )
    assert len(sm_res.prazos) >= 2

    diarista = run_empregado_domestico(
        EmpregadoDomesticoInput(
            salario_bruto=Decimal("1800.00"),
            dias_trabalhados_semana=2,
            incluir_provisao_mensal_ferias_13=False,
        ),
        reference_date=REF_2026_11,
    )
    assert diarista.status == "alerta_diarista"
    assert diarista.caracteriza_vinculo_domestico is False
    assert diarista.provisao_mensal_ferias_13_encargos == Decimal("0.00")

    abaixo_sm = run_empregado_domestico(
        EmpregadoDomesticoInput(salario_bruto=Decimal("1200.00")),
        reference_date=REF_2026_11,
    )
    assert abaixo_sm.status == "abaixo_salario_minimo"

    vt_res = run_empregado_domestico(
        EmpregadoDomesticoInput(
            salario_bruto=Decimal("3500.00"),
            dependentes_irrf=1,
            recebe_vale_transporte=True,
            valor_vale_transporte_mensal=Decimal("320.00"),
        ),
        reference_date=REF_2026_11,
    )
    assert vt_res.desconto_vale_transporte == Decimal("210.00")
    assert vt_res.custo_vale_transporte_empregador == Decimal("110.00")


def test_adicionais_clt_he_noturno_nao_cumulacao_dsr_e_estabilidade() -> None:
    insal_ganha = run_adicionais_clt(
        AdicionaisCltInput(
            salario_base=Decimal("1621.00"),
            grau_insalubridade="maximo_40",
            exposto_periculosidade=True,
        ),
        reference_date=REF_2026_11,
    )
    assert insal_ganha.regra_nao_cumulacao_aplicada is True
    assert insal_ganha.adicional_risco_aplicado == "insalubridade"
    assert insal_ganha.adicional_risco_valor == Decimal("648.40")
    assert insal_ganha.status == "calculado"

    peric_ganha = run_adicionais_clt(
        AdicionaisCltInput(
            salario_base=Decimal("3000.00"),
            grau_insalubridade="maximo_40",
            exposto_periculosidade=True,
            situacao_estabilidade="gestante",
            meses_restantes_estabilidade=7,
        ),
        reference_date=REF_2026_11,
    )
    assert peric_ganha.regra_nao_cumulacao_aplicada is True
    assert peric_ganha.adicional_risco_aplicado == "periculosidade"
    assert peric_ganha.adicional_risco_valor == Decimal("900.00")
    assert peric_ganha.status == "estabilidade_legal"
    assert peric_ganha.possui_estabilidade_legal is True
    assert (
        peric_ganha.indenizacao_estabilidade_estimada
        == peric_ganha.remuneracao_bruta_estimada * Decimal("7")
    )

    urb = run_adicionais_clt(
        AdicionaisCltInput(
            salario_base=Decimal("2200.00"),
            divisor_mensal=220,
            horas_extras_50=Decimal("10.00"),
            horas_extras_100=Decimal("5.00"),
            horas_noturnas_relogio=Decimal("21.00"),
            regime_noturno="urbano_22h_5h",
            dias_uteis_mes=25,
            domingos_feriados_mes=5,
        ),
        reference_date=REF_2026_11,
    )
    assert urb.valor_hora_normal == Decimal("10.00")
    assert urb.valor_horas_extras_50 == Decimal("150.00")
    assert urb.valor_horas_extras_100 == Decimal("100.00")
    assert urb.horas_noturnas_computadas == Decimal("24.00")
    assert urb.adicional_noturno_percentual == Decimal("20.00")
    assert urb.valor_adicional_noturno == Decimal("48.00")
    assert urb.dsr_sobre_variaveis == Decimal("59.60")
    assert urb.total_adicionais_mensal == Decimal("357.60")
    assert urb.fgts_sobre_adicionais == Decimal("28.61")

    rural = run_adicionais_clt(
        AdicionaisCltInput(
            salario_base=Decimal("2200.00"),
            divisor_mensal=220,
            horas_noturnas_relogio=Decimal("20.00"),
            regime_noturno="rural_pecuaria_20h_4h",
            situacao_estabilidade="pre_aposentadoria_cct",
        ),
        reference_date=REF_2026_11,
    )
    assert rural.horas_noturnas_computadas == Decimal("20.00")
    assert rural.adicional_noturno_percentual == Decimal("25.00")
    assert rural.valor_adicional_noturno == Decimal("50.00")
    assert rural.status == "verificar_cct"
    assert rural.possui_estabilidade_legal is False


@pytest.mark.parametrize("pii_key", V022_PII_KEYS)
def test_trabalho_complementar_inputs_reject_v022_pii_keys(pii_key: str) -> None:
    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        EmpregadoDomesticoInput.model_validate({"salario_bruto": "1621.00", pii_key: "SENSITIVE"})
    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        AdicionaisCltInput.model_validate({"salario_base": "2500.00", pii_key: "SENSITIVE"})
