"""Testes das calculadoras de MEI (2026/2027 LC 238) e Comparador CLT vs. PJ."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from direitos_br.models import ComparadorCltPjInput, MeiCategoria, MeiInput
from direitos_br.params import load_params
from direitos_br.rules.mei_clt_pj import evaluate_comparador_clt_pj, evaluate_mei

REF_2026 = date(2026, 10, 15)
REF_2027 = date(2027, 1, 15)


@pytest.mark.parametrize(
    ("categoria", "das_inss", "das_icms", "das_iss", "das_total", "limite_anual"),
    [
        ("comercio_industria", "81.05", "1.00", "0.00", "82.05", "81000.00"),
        ("servicos", "81.05", "0.00", "5.00", "86.05", "81000.00"),
        ("comercio_e_servicos", "81.05", "1.00", "5.00", "87.05", "81000.00"),
        ("caminhoneiro_icms", "194.52", "1.00", "0.00", "195.52", "251600.00"),
        ("caminhoneiro_iss", "194.52", "0.00", "5.00", "199.52", "251600.00"),
        ("caminhoneiro_ambos", "194.52", "1.00", "5.00", "200.52", "251600.00"),
    ],
)
def test_mei_todas_categorias_2026_valores_oficiais(
    categoria: MeiCategoria,
    das_inss: str,
    das_icms: str,
    das_iss: str,
    das_total: str,
    limite_anual: str,
) -> None:
    params = load_params(REF_2026)
    res = evaluate_mei(MeiInput(categoria=categoria), params, REF_2026)
    assert res.das_inss == Decimal(das_inss)
    assert res.das_icms == Decimal(das_icms)
    assert res.das_iss == Decimal(das_iss)
    assert res.das_mensal_total == Decimal(das_total)
    assert res.limite_anual_integral == Decimal(limite_anual)
    assert res.max_empregados == 1
    assert res.enquadramento_status == "regular"


def test_mei_proporcional_desenquadramento_irpf_e_transicao_2027() -> None:
    params_26 = load_params(REF_2026)

    # Parcela isenta IRPF (32% servicos) sobre R$ 80.000 e R$ 15.000 de despesas
    irpf_mei = evaluate_mei(
        MeiInput(
            categoria="servicos",
            faturamento_anual_acumulado=Decimal("80000.00"),
            despesas_comprovadas_anuais=Decimal("15000.00"),
        ),
        params_26,
        REF_2026,
    )
    assert irpf_mei.lucro_evidenciado == Decimal("65000.00")
    assert irpf_mei.parcela_isenta_irpf == Decimal("25600.00")
    assert irpf_mei.parcela_tributavel_irpf == Decimal("39400.00")

    # Excesso <= 20% proporcional em abertura (5 meses -> 33.750 / 40.500)
    exc20 = evaluate_mei(
        MeiInput(
            categoria="servicos",
            faturamento_anual_acumulado=Decimal("35000.00"),
            meses_atividade_no_ano=5,
        ),
        params_26,
        REF_2026,
    )
    assert exc20.limite_proporcional == Decimal("33750.00")
    assert exc20.limite_tolerancia_20_porcento == Decimal("40500.00")
    assert exc20.valor_excedente == Decimal("1250.00")
    assert exc20.enquadramento_status == "excesso_ate_20_porcento"

    # Excesso > 20% gera desenquadramento retroativo
    retro = evaluate_mei(
        MeiInput(categoria="servicos", faturamento_anual_acumulado=Decimal("98000.00")),
        params_26,
        REF_2026,
    )
    assert retro.limite_tolerancia_20_porcento == Decimal("97200.00")
    assert retro.enquadramento_status == "desenquadramento_retroativo"

    # Tabela provisoria 2027 (LC 238/2026: R$ 110 mil, 2 empregados, SM R$ 1.744)
    params_27 = load_params(REF_2027)
    res_27 = evaluate_mei(
        MeiInput(categoria="servicos", faturamento_anual_acumulado=Decimal("95000.00")),
        params_27,
        REF_2027,
    )
    assert res_27.provisional is True
    assert res_27.das_inss == Decimal("87.20")
    assert res_27.das_mensal_total == Decimal("92.20")
    assert res_27.limite_anual_integral == Decimal("110000.00")
    assert res_27.max_empregados == 2
    assert res_27.enquadramento_status == "regular"


def test_comparador_clt_pj_simples_fator_r_anexo5_mei_e_pii() -> None:
    params = load_params(REF_2026)

    # Faturamento 25.000/mês (RBT12 300k, 2a faixa Anexo III -> 8,08%, DAS 2.020,00)
    fator_r = evaluate_comparador_clt_pj(
        ComparadorCltPjInput(
            salario_clt_bruto=Decimal("12000.00"),
            beneficios_clt_mensais=Decimal("1000.00"),
            faturamento_pj_mensal=Decimal("25000.00"),
            regime_pj="simples_fator_r",
            custos_fixos_pj_mensais=Decimal("300.00"),
        ),
        params,
        REF_2026,
    )
    assert fator_r.pj_rbt12_estimado == Decimal("300000.00")
    assert fator_r.pj_anexo_aplicado == "anexo_3"
    assert fator_r.pj_fator_r_percentual == Decimal("28.00")
    assert fator_r.pj_pro_labore_mensal == Decimal("7000.00")
    assert fator_r.pj_inss_pro_labore_mensal == Decimal("770.00")
    assert fator_r.pj_aliquota_efetiva_das_percentual == Decimal("8.08")
    assert fator_r.pj_das_mensal == Decimal("2020.00")
    assert fator_r.regime_mais_vantajoso == "pj"

    # Mesmo faturamento no Anexo V (18% - R$ 4.500 -> 16,50%, DAS 4.125,00)
    anexo5 = evaluate_comparador_clt_pj(
        ComparadorCltPjInput(
            salario_clt_bruto=Decimal("12000.00"),
            faturamento_pj_mensal=Decimal("25000.00"),
            regime_pj="simples_anexo_5",
        ),
        params,
        REF_2026,
    )
    assert anexo5.pj_anexo_aplicado == "anexo_5"
    assert anexo5.pj_aliquota_efetiva_das_percentual == Decimal("16.50")
    assert anexo5.pj_das_mensal == Decimal("4125.00")
    assert anexo5.pj_pro_labore_mensal == Decimal("1621.00")
    assert anexo5.pj_irrf_pro_labore_mensal == Decimal("0.00")

    # MEI acima do teto anual emite alerta explicito
    mei_cmp = evaluate_comparador_clt_pj(
        ComparadorCltPjInput(
            salario_clt_bruto=Decimal("5000.00"),
            faturamento_pj_mensal=Decimal("10000.00"),
            regime_pj="mei",
        ),
        params,
        REF_2026,
    )
    assert mei_cmp.pj_anexo_aplicado == "mei"
    assert mei_cmp.pj_das_mensal == Decimal("86.05")
    assert any("excede o teto geral do MEI" in a for a in mei_cmp.alerts)

    with pytest.raises(ValidationError):
        MeiInput(categoria="servicos", cpf="12345678900")  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        ComparadorCltPjInput(
            salario_clt_bruto=Decimal("5000.00"),
            faturamento_pj_mensal=Decimal("8000.00"),
            nome="Joao",  # type: ignore[call-arg]
        )
