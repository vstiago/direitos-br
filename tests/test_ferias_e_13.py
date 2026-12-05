"""Testes das calculadoras isoladas de Férias CLT (c/ abono pecuniário) e 13º Salário."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from direitos_br.models import DecimoTerceiroInput, FeriasInput
from direitos_br.params import load_params
from direitos_br.rules.ferias_decimo_terceiro import (
    evaluate_decimo_terceiro,
    evaluate_ferias,
)

REF_DATE = date(2026, 10, 15)


def test_ferias_com_abono_pecuniario_isento_inss_e_irrf() -> None:
    params = load_params(REF_DATE)
    res = evaluate_ferias(
        FeriasInput(
            salario_bruto=Decimal("3000.00"),
            dias_gozo=20,
            dias_abono_pecuniario=10,
        ),
        params,
        REF_DATE,
    )

    assert res.valor_ferias_gozadas == Decimal("2000.00")
    assert res.terco_ferias_gozadas == Decimal("666.67")
    assert res.base_tributavel == Decimal("2666.67")
    assert res.valor_abono_pecuniario == Decimal("1000.00")
    assert res.terco_abono_pecuniario == Decimal("333.33")
    assert res.total_abono_isento == Decimal("1333.33")
    assert res.total_bruto == Decimal("4000.00")
    assert res.inss_descontado == Decimal("215.69")
    assert res.irrf_devido == Decimal("0.00")
    assert res.valor_liquido == Decimal("3784.31")


def test_ferias_com_adiantamento_13_e_validacoes() -> None:
    params = load_params(REF_DATE)
    res = evaluate_ferias(
        FeriasInput(
            salario_bruto=Decimal("6000.00"),
            media_variaveis=Decimal("300.00"),
            dias_gozo=30,
            dias_abono_pecuniario=0,
            adiantar_primeira_parcela_13=True,
        ),
        params,
        REF_DATE,
    )
    assert res.remuneracao_base == Decimal("6300.00")
    assert res.valor_ferias_gozadas == Decimal("6300.00")
    assert res.terco_ferias_gozadas == Decimal("2100.00")
    assert res.base_tributavel == Decimal("8400.00")
    assert res.adiantamento_primeira_parcela_13 == Decimal("3150.00")
    # Adiantamento de 13º entra no líquido sem incidir INSS/IRRF nas férias
    assert res.inss_descontado == Decimal("977.51")

    with pytest.raises(ValidationError):
        FeriasInput(salario_bruto=Decimal("3000.00"), dias_gozo=25, dias_abono_pecuniario=10)

    with pytest.raises(ValidationError):
        FeriasInput(salario_bruto=Decimal("3000.00"), cpf="12345678900")  # type: ignore[call-arg]


def test_decimo_terceiro_lei_15270_isencao_gradual_e_teto() -> None:
    params = load_params(REF_DATE)

    # Até R$ 5.000: IRRF zerado pela Lei 15.270/2025 (art. 3º-A § 3º)
    isento = evaluate_decimo_terceiro(
        DecimoTerceiroInput(salario_bruto=Decimal("5000.00"), meses_trabalhados=12),
        params,
        REF_DATE,
    )
    assert isento.valor_bruto_total == Decimal("5000.00")
    assert isento.primeira_parcela == Decimal("2500.00")
    assert isento.inss_descontado == Decimal("501.51")
    assert isento.reducao_lei_15270_faixa == "isencao_total"
    assert isento.reducao_lei_15270_aplicada == Decimal("312.89")
    assert isento.irrf_devido == Decimal("0.00")
    assert isento.valor_liquido_total == Decimal("4498.49")
    assert isento.segunda_parcela_liquida == Decimal("1998.49")
    assert isento.fgts_total_empregador == Decimal("400.00")

    # Faixa gradual R$ 6.500
    gradual = evaluate_decimo_terceiro(
        DecimoTerceiroInput(salario_bruto=Decimal("6500.00"), meses_trabalhados=12),
        params,
        REF_DATE,
    )
    assert gradual.reducao_lei_15270_faixa == "reducao_gradual"
    assert gradual.reducao_lei_15270_aplicada == Decimal("113.18")
    assert gradual.irrf_devido == Decimal("569.92")
    assert gradual.valor_liquido_total == Decimal("5218.57")

    # Acima de R$ 7.350 + proporcional + adiantamento customizado
    prop = evaluate_decimo_terceiro(
        DecimoTerceiroInput(
            salario_bruto=Decimal("10000.00"),
            media_variaveis=Decimal("2000.00"),
            meses_trabalhados=6,
            adiantamento_ja_recebido=Decimal("2800.00"),
        ),
        params,
        REF_DATE,
    )
    assert prop.valor_bruto_total == Decimal("6000.00")
    assert prop.primeira_parcela == Decimal("2800.00")

    with pytest.raises(ValidationError):
        DecimoTerceiroInput(salario_bruto=Decimal("5000.00"), nome="Ana")  # type: ignore[call-arg]
