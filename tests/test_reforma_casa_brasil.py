"""Testes unitários do simulador Reforma Casa Brasil (MCID / Caixa / Fundo Social)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from direitos_br import EligibilityStatus, ReformaCasaBrasilInput, run_reforma_casa_brasil


def test_reforma_pos_maio_2026_price_20k_72m_e_taxa_anual_equivalente() -> None:
    res = run_reforma_casa_brasil(
        ReformaCasaBrasilInput(
            renda_familiar_bruta_mensal=Decimal("4500.00"),
            valor_credito_solicitado=Decimal("20000.00"),
            prazo_meses=72,
            idade_anos=38,
            sistema_amortizacao="price",
        ),
        reference_date=date(2026, 10, 15),
    )
    assert res.parameter_version == "2026-10"
    assert res.status == EligibilityStatus.ELIGIBLE
    assert res.elegivel_programa is True
    assert res.faixa == "faixa_unica"
    assert res.taxa_mensal_pct == Decimal("0.99")
    assert res.taxa_anual_equivalente_pct == Decimal("12.55")
    assert res.parcela_price_estimada == Decimal("389.76")
    assert res.parcela_referencia_sistema == Decimal("389.76")
    assert res.comprometimento_max_mensal == Decimal("1125.00")
    assert res.valor_credito_max_pela_renda == Decimal("50000.00")
    assert res.liberacao_inicial_estimada == Decimal("18000.00")
    assert res.liberacao_final_estimada == Decimal("2000.00")
    assert res.prazo_execucao_obra_dias == 55
    assert res.elegivel_fghab is True
    assert res.fgts_amortizacao_permitida is False
    assert any("MP nº 1.382/2026" in a for a in res.alerts)
    assert "análise de crédito" in res.aviso_analise_bancaria.lower()


def test_reforma_pos_maio_2026_teto_50k_e_sac_30k() -> None:
    res_50k = run_reforma_casa_brasil(
        ReformaCasaBrasilInput(
            renda_familiar_bruta_mensal=Decimal("12000.00"),
            valor_credito_solicitado=Decimal("50000.00"),
            prazo_meses=72,
            idade_anos=40,
            sistema_amortizacao="price",
        ),
        reference_date=date(2026, 10, 15),
    )
    assert res_50k.elegivel_programa is True
    assert res_50k.parcela_price_estimada == Decimal("974.39")
    assert res_50k.liberacao_inicial_estimada == Decimal("45000.00")
    assert res_50k.liberacao_final_estimada == Decimal("5000.00")

    res_sac = run_reforma_casa_brasil(
        ReformaCasaBrasilInput(
            renda_familiar_bruta_mensal=Decimal("6000.00"),
            valor_credito_solicitado=Decimal("30000.00"),
            prazo_meses=72,
            idade_anos=35,
            sistema_amortizacao="sac",
        ),
        reference_date=date(2027, 1, 15),
    )
    assert res_sac.provisional is True
    assert res_sac.primeira_parcela_sac_estimada == Decimal("713.67")
    assert res_sac.parcela_referencia_sistema == Decimal("713.67")


def test_reforma_versionamento_jan_2026_duas_faixas_e_fghab() -> None:
    res_f1 = run_reforma_casa_brasil(
        ReformaCasaBrasilInput(
            renda_familiar_bruta_mensal=Decimal("3000.00"),
            valor_credito_solicitado=Decimal("10000.00"),
            prazo_meses=60,
            idade_anos=35,
        ),
        reference_date=date(2026, 6, 15),
    )
    assert res_f1.parameter_version == "2026-01"
    assert res_f1.faixa == "faixa_1"
    assert res_f1.taxa_mensal_pct == Decimal("1.17")
    assert res_f1.elegivel_fghab is True
    assert res_f1.valor_credito_min == Decimal("5000.00")
    assert res_f1.valor_credito_max == Decimal("30000.00")
    assert res_f1.prazo_max_meses == 60

    res_f2 = run_reforma_casa_brasil(
        ReformaCasaBrasilInput(
            renda_familiar_bruta_mensal=Decimal("7000.00"),
            valor_credito_solicitado=Decimal("25000.00"),
            prazo_meses=72,
            idade_anos=40,
        ),
        reference_date=date(2026, 6, 15),
    )
    assert res_f2.faixa == "faixa_2"
    assert res_f2.taxa_mensal_pct == Decimal("1.95")
    assert res_f2.elegivel_fghab is False
    assert res_f2.status == EligibilityStatus.INELIGIBLE
    assert any("Prazo solicitado" in m for m in res_f2.motivos_inelegibilidade)


def test_reforma_idade_mais_prazo_80_e_comprometimento_25_porcento() -> None:
    res = run_reforma_casa_brasil(
        ReformaCasaBrasilInput(
            renda_familiar_bruta_mensal=Decimal("1400.00"),
            valor_credito_solicitado=Decimal("30000.00"),
            prazo_meses=60,
            idade_anos=77,
            sistema_amortizacao="price",
        ),
        reference_date=date(2026, 10, 15),
    )
    assert res.status == EligibilityStatus.INELIGIBLE
    assert res.prazo_max_por_idade_meses == 36
    assert res.soma_idade_mais_prazo_anos == Decimal("82.00")
    assert res.valor_credito_max_pela_renda is not None
    assert res.valor_credito_max_pela_renda < Decimal("30000.00")
    assert any("80 anos" in m for m in res.motivos_inelegibilidade)
    assert any("25" in m for m in res.motivos_inelegibilidade)


def test_reforma_sem_escritura_inquilino_composicao_renda_e_impedimentos() -> None:
    res_ok = run_reforma_casa_brasil(
        ReformaCasaBrasilInput(
            renda_familiar_bruta_mensal=Decimal("4500.00"),
            valor_credito_solicitado=Decimal("15000.00"),
            prazo_meses=48,
            possui_matricula_registro=False,
            imovel_alugado_pelo_proponente=True,
            composicao_renda_familiar=True,
            canal_solicitacao="digital_caixa_tem",
        ),
        reference_date=date(2026, 10, 15),
    )
    assert res_ok.elegivel_programa is True
    assert res_ok.dispensa_matricula_escritura is True
    assert res_ok.canal_recomendado == "agencia_caixa"
    assert res_ok.status == EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
    assert any("escritura" in a.lower() for a in res_ok.alerts)
    assert any("inquilino" in p.lower() for p in res_ok.pendencias)

    res_neg = run_reforma_casa_brasil(
        ReformaCasaBrasilInput(
            renda_familiar_bruta_mensal=Decimal("15000.00"),
            valor_credito_solicitado=Decimal("5000.00"),
            prazo_meses=24,
            area_urbana=False,
            imovel_alugado_para_terceiros=True,
            area_risco_app_ou_embargada=True,
            contrato_ativo_reforma_mesmo_cpf=True,
            quantidade_servicos_selecionados=5,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert res_neg.status == EligibilityStatus.INELIGIBLE
    assert res_neg.taxa_mensal_pct is None
    assert len(res_neg.motivos_inelegibilidade) >= 7


def test_reforma_rejeita_zero_pii() -> None:
    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        ReformaCasaBrasilInput.model_validate({"cpf": "12345678900"})
