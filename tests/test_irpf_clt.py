"""Testes determinísticos de Salário Líquido CLT, INSS progressivo e IRRF (Lei 15.270/2025)."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal

import pytest
from click.testing import CliRunner
from pydantic import ValidationError

from direitos_br.cli import main as cli_main
from direitos_br.engine import run_salario_liquido
from direitos_br.models import SalarioLiquidoInput


def test_irpf_official_receita_federal_five_examples() -> None:
    ref = date(2026, 10, 15)

    # Exemplo 1 RFB: Bruto R$ 3.036,00, INSS R$ 257,73 -> Simplificado R$ 607,20 -> IRRF R$ 0,00
    ex1 = run_salario_liquido(
        SalarioLiquidoInput(salario_bruto=Decimal("3036.00"), inss_manual=Decimal("257.73")),
        reference_date=ref,
    )
    assert ex1.metodo_deducao == "simplificado"
    assert ex1.deducao_aplicada == Decimal("607.20")
    assert ex1.base_calculo_irrf == Decimal("2428.80")
    assert ex1.irrf_tabela_progressiva == Decimal("0.00")
    assert ex1.irrf_devido == Decimal("0.00")

    # Exemplo 2 RFB: Bruto 4.000, INSS 373,41 -> Tabela 114,76 -> Redução 114,76 -> R$ 0,00
    ex2 = run_salario_liquido(
        SalarioLiquidoInput(salario_bruto=Decimal("4000.00"), inss_manual=Decimal("373.41")),
        reference_date=ref,
    )
    assert ex2.metodo_deducao == "simplificado"
    assert ex2.base_calculo_irrf == Decimal("3392.80")
    assert ex2.irrf_tabela_progressiva == Decimal("114.76")
    assert ex2.reducao_lei_15270_faixa == "isencao_total"
    assert ex2.reducao_lei_15270_aplicada == Decimal("114.76")
    assert ex2.irrf_devido == Decimal("0.00")

    # Exemplo 3 RFB: Bruto 5.000, INSS 509,60 -> Tabela 312,89 -> Redução 312,89 -> R$ 0,00
    ex3 = run_salario_liquido(
        SalarioLiquidoInput(salario_bruto=Decimal("5000.00"), inss_manual=Decimal("509.60")),
        reference_date=ref,
    )
    assert ex3.metodo_deducao == "simplificado"
    assert ex3.base_calculo_irrf == Decimal("4392.80")
    assert ex3.irrf_tabela_progressiva == Decimal("312.89")
    assert ex3.reducao_lei_15270_aplicada == Decimal("312.89")
    assert ex3.irrf_devido == Decimal("0.00")

    # Exemplo 4 RFB: Bruto 6.000, INSS 649,60 -> Legal 649,60 -> Tabela 562,63 -> IRRF 382,88
    ex4 = run_salario_liquido(
        SalarioLiquidoInput(salario_bruto=Decimal("6000.00"), inss_manual=Decimal("649.60")),
        reference_date=ref,
    )
    assert ex4.metodo_deducao == "legal"
    assert ex4.deducao_aplicada == Decimal("649.60")
    assert ex4.base_calculo_irrf == Decimal("5350.40")
    assert ex4.irrf_tabela_progressiva == Decimal("562.63")
    assert ex4.reducao_lei_15270_faixa == "reducao_gradual"
    assert ex4.reducao_lei_15270_aplicada == Decimal("179.75")
    assert ex4.irrf_devido == Decimal("382.88")

    # Exemplo 5 RFB: Bruto 7.607,20, INSS 0 -> Base 7.000 -> Sem redução -> IRRF 1.016,27
    ex5 = run_salario_liquido(
        SalarioLiquidoInput(salario_bruto=Decimal("7607.20"), inss_manual=Decimal("0.00")),
        reference_date=ref,
    )
    assert ex5.metodo_deducao == "simplificado"
    assert ex5.base_calculo_irrf == Decimal("7000.00")
    assert ex5.irrf_tabela_progressiva == Decimal("1016.27")
    assert ex5.reducao_lei_15270_faixa == "sem_reducao"
    assert ex5.reducao_lei_15270_aplicada == Decimal("0.00")
    assert ex5.irrf_devido == Decimal("1016.27")


def test_progressive_inss_2026_brackets_and_auto_net_pay() -> None:
    ref = date(2026, 10, 15)

    # Salário mínimo (R$ 1.621,00): 7,5% -> INSS R$ 121,58
    sm = run_salario_liquido(SalarioLiquidoInput(salario_bruto=Decimal("1621.00")), ref)
    assert sm.inss_descontado == Decimal("121.58")
    assert sm.irrf_devido == Decimal("0.00")
    assert sm.salario_liquido == Decimal("1499.42")
    assert sm.fgts_deposito_empregador == Decimal("129.68")

    # R$ 3.000,00 -> INSS R$ 248,60, IRRF R$ 0,00
    r3k = run_salario_liquido(SalarioLiquidoInput(salario_bruto=Decimal("3000.00")), ref)
    assert r3k.inss_descontado == Decimal("248.60")
    assert r3k.irrf_devido == Decimal("0.00")
    assert r3k.salario_liquido == Decimal("2751.40")
    assert len(r3k.inss_faixas) == 3

    # R$ 5.000,00 -> INSS R$ 501,51, IRRF R$ 0,00 (isenção Lei 15.270), líquido R$ 4.498,49
    r5k = run_salario_liquido(SalarioLiquidoInput(salario_bruto=Decimal("5000.00")), ref)
    assert r5k.inss_descontado == Decimal("501.51")
    assert r5k.metodo_deducao == "simplificado"
    assert r5k.irrf_tabela_progressiva == Decimal("312.89")
    assert r5k.reducao_lei_15270_aplicada == Decimal("312.89")
    assert r5k.irrf_devido == Decimal("0.00")
    assert r5k.economia_anual_lei_15270 == Decimal("4067.57")
    assert r5k.salario_liquido == Decimal("4498.49")

    # R$ 6.500,00 -> INSS R$ 711,51, tabela R$ 683,10, redução R$ 113,18, IRRF R$ 569,92
    r65 = run_salario_liquido(SalarioLiquidoInput(salario_bruto=Decimal("6500.00")), ref)
    assert r65.inss_descontado == Decimal("711.51")
    assert r65.metodo_deducao == "legal"
    assert r65.base_calculo_irrf == Decimal("5788.49")
    assert r65.irrf_tabela_progressiva == Decimal("683.10")
    assert r65.reducao_lei_15270_aplicada == Decimal("113.18")
    assert r65.irrf_devido == Decimal("569.92")
    assert r65.salario_liquido == Decimal("5218.57")

    # Acima do teto (R$ 9.000,00) -> INSS travado em R$ 988,09, sem redução -> IRRF R$ 1.294,55
    r9k = run_salario_liquido(SalarioLiquidoInput(salario_bruto=Decimal("9000.00")), ref)
    assert r9k.inss_no_teto is True
    assert r9k.inss_descontado == Decimal("988.09")
    assert r9k.irrf_devido == Decimal("1294.55")
    assert r9k.salario_liquido == Decimal("6717.36")
    assert r9k.fgts_deposito_empregador == Decimal("720.00")


def test_lei_15270_boundary_dependents_and_pii_rejection() -> None:
    # Exatamente R$ 7.350,00 -> redução = 0,00 (arredondamento de 0,00425)
    b7350 = run_salario_liquido(
        SalarioLiquidoInput(
            salario_bruto=Decimal("7350.00"),
            numero_dependentes=2,
            pensao_alimenticia=Decimal("500.00"),
            outros_descontos_folha=Decimal("100.00"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert b7350.reducao_lei_15270_faixa == "reducao_gradual"
    assert b7350.reducao_lei_15270_aplicada == Decimal("0.00")
    assert b7350.outros_descontos == Decimal("600.00")
    assert b7350.metodo_deducao == "legal"

    # Roteamento 2027-01 provisório sinalizado
    r2027 = run_salario_liquido(
        SalarioLiquidoInput(salario_bruto=Decimal("5000.00")),
        reference_date=date(2027, 1, 15),
    )
    assert r2027.parameter_version == "2027-01"
    assert r2027.provisional is True
    assert any("provisória" in a for a in r2027.alerts)

    # Zero-PII rejeita CPF, NIS, nome etc.
    with pytest.raises(ValidationError):
        SalarioLiquidoInput.model_validate({"salario_bruto": "5000.00", "cpf": "12345678900"})


def test_salario_liquido_cli_json_and_text() -> None:
    runner = CliRunner()
    res_json = runner.invoke(
        cli_main,
        ["salario-liquido", "--bruto", "6500", "--date", "2026-10-15", "--json"],
    )
    assert res_json.exit_code == 0, res_json.output
    data = json.loads(res_json.output)
    assert data["inss_descontado"] == "711.51"
    assert data["irrf_devido"] == "569.92"
    assert data["salario_liquido"] == "5218.57"

    res_text = runner.invoke(
        cli_main,
        ["salario-liquido", "--bruto", "5000", "--dependentes", "1", "--date", "2026-10-15"],
    )
    assert res_text.exit_code == 0, res_text.output
    assert "R$ 4.498,49" in res_text.output
    assert "Lei 15.270" in res_text.output


def test_salario_familia_cota_e_limite_portaria_13_2026() -> None:
    ref = date(2026, 10, 15)

    # Bruto R$ 1.800,00 com 2 dependentes -> INSS R$ 138,39 + 2 * R$ 67,54 = R$ 1.796,69 líquido
    sf_ok = run_salario_liquido(
        SalarioLiquidoInput(
            salario_bruto=Decimal("1800.00"),
            dependentes_salario_familia=2,
        ),
        reference_date=ref,
    )
    assert sf_ok.salario_familia_elegivel is True
    assert sf_ok.salario_familia_cotas == 2
    assert sf_ok.salario_familia_valor == Decimal("135.08")
    assert sf_ok.irrf_devido == Decimal("0.00")
    assert sf_ok.salario_liquido == Decimal("1800.00") - sf_ok.inss_descontado + Decimal("135.08")

    # Limite exato R$ 1.980,38 elegível vs R$ 1.980,39 inelegível (Portaria MPS/MF nº 13/2026)
    sf_limite = run_salario_liquido(
        SalarioLiquidoInput(salario_bruto=Decimal("1980.38"), dependentes_salario_familia=1),
        reference_date=ref,
    )
    assert sf_limite.salario_familia_elegivel is True
    assert sf_limite.salario_familia_valor == Decimal("67.54")

    sf_acima = run_salario_liquido(
        SalarioLiquidoInput(salario_bruto=Decimal("1980.39"), dependentes_salario_familia=1),
        reference_date=ref,
    )
    assert sf_acima.salario_familia_elegivel is False
    assert sf_acima.salario_familia_cotas == 0
    assert sf_acima.salario_familia_valor == Decimal("0.00")
    assert any("excede o limite" in a for a in sf_acima.alerts)
