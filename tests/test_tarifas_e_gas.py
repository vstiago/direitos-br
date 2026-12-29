"""Testes para Luz do Povo (TSEE / Desconto Social), Água Social e Gás do Povo."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from direitos_br.models import EligibilityStatus, HouseholdProfile, PersonProfile
from direitos_br.params import load_params
from direitos_br.rules.gas_do_povo import evaluate_gas_do_povo
from direitos_br.rules.tarifas_sociais import (
    evaluate_tarifa_social_agua,
    evaluate_tarifa_social_energia,
)


def test_luz_do_povo_tier1_paths_and_tier2_desconto_social() -> None:
    params = load_params(date(2026, 10, 1))

    # Faixa 1 via aparelho médico até 3 SM (mesmo com renda per capita > 1 SM)
    medical = HouseholdProfile(
        membros=[
            PersonProfile(
                idade=45, renda_mensal=Decimal("4000.00"), usa_aparelho_medico_eletrico=True
            ),
            PersonProfile(idade=15),
        ],
        consumo_energia_kwh_mes=78,
    )
    res_med = evaluate_tarifa_social_energia(medical, params)
    assert res_med.status == EligibilityStatus.ELIGIBLE
    assert res_med.detalhes["faixa"] == "faixa_1_tsee_80kwh"

    # Família indígena/quilombola acima de 1 SM sem BPC -> inelegível (Lei nº 15.235/2025)
    indigena_acima = HouseholdProfile(
        membros=[PersonProfile(idade=40, renda_mensal=Decimal("2000.00"))],
        indigena_ou_quilombola=True,
    )
    res_ind_acima = evaluate_tarifa_social_energia(indigena_acima, params)
    assert res_ind_acima.status == EligibilityStatus.INELIGIBLE
    assert res_ind_acima.detalhes["faixa"] == "inelegivel"

    # Família indígena/quilombola <= 1/2 SM (CadÚnico) -> elegível Faixa 1
    indigena_ok = HouseholdProfile(
        membros=[PersonProfile(idade=40, renda_mensal=Decimal("800.00"))],
        indigena_ou_quilombola=True,
    )
    res_ind_ok = evaluate_tarifa_social_energia(indigena_ok, params)
    assert res_ind_ok.status == EligibilityStatus.ELIGIBLE
    assert res_ind_ok.detalhes["faixa"] == "faixa_1_tsee_80kwh"

    # Família indígena/quilombola com BPC -> elegível Faixa 1
    indigena_bpc = HouseholdProfile(
        membros=[PersonProfile(idade=68, recebe_bpc=True)],
        indigena_ou_quilombola=True,
    )
    res_ind_bpc = evaluate_tarifa_social_energia(indigena_bpc, params)
    assert res_ind_bpc.status == EligibilityStatus.ELIGIBLE
    assert res_ind_bpc.detalhes["faixa"] == "faixa_1_tsee_80kwh"

    # Faixa 2 Desconto Social (CDE até 120 kWh): per capita > 810.50 e <= 1621.00
    tier2 = HouseholdProfile(
        membros=[
            PersonProfile(idade=35, renda_mensal=Decimal("2400.00")),
            PersonProfile(idade=32),
        ],
        consumo_energia_kwh_mes=110,
    )
    res_t2 = evaluate_tarifa_social_energia(tier2, params)
    assert res_t2.status == EligibilityStatus.ELIGIBLE
    assert res_t2.detalhes["faixa"] == "faixa_2_desconto_social_120kwh"
    # Não tem direito à Água Social porque per capita (1200) > 1/2 SM (810.50) e sem BPC
    assert evaluate_tarifa_social_agua(tier2, params).status == EligibilityStatus.INELIGIBLE


def test_tarifa_social_agua_eligible_by_bpc() -> None:
    params = load_params(date(2026, 10, 1))
    # 1 pessoa recebendo BPC (1621 > 810.50), mas BPC garante Tarifa Social de Água e TSEE
    bpc_solo = HouseholdProfile(
        membros=[PersonProfile(idade=68, recebe_bpc=True)],
        consumo_agua_m3_mes=10,
    )
    agua = evaluate_tarifa_social_agua(bpc_solo, params)
    assert agua.status == EligibilityStatus.ELIGIBLE
    assert agua.detalhes["faixa_consumo_m3"] == 15
    assert (
        evaluate_tarifa_social_energia(bpc_solo, params).detalhes["faixa"] == "faixa_1_tsee_80kwh"
    )


def test_gas_do_povo_refill_tiers_and_pending_checks() -> None:
    params = load_params(date(2026, 10, 1))

    # 1 membro: inelegível no Gás do Povo
    solo = HouseholdProfile(membros=[PersonProfile(idade=40)])
    res_solo = evaluate_gas_do_povo(solo, params)
    assert res_solo.status == EligibilityStatus.INELIGIBLE

    # 3 membros: 4 recargas/ano
    fam_3 = HouseholdProfile(
        membros=[PersonProfile(idade=30), PersonProfile(idade=28), PersonProfile(idade=5)]
    )
    res_3 = evaluate_gas_do_povo(fam_3, params)
    assert res_3.status == EligibilityStatus.ELIGIBLE
    assert res_3.detalhes["recargas_por_ano"] == 4

    # 4 membros: 6 recargas/ano
    fam_4 = HouseholdProfile(
        membros=[
            PersonProfile(idade=30),
            PersonProfile(idade=28),
            PersonProfile(idade=8),
            PersonProfile(idade=4),
        ]
    )
    res_4 = evaluate_gas_do_povo(fam_4, params)
    assert res_4.status == EligibilityStatus.ELIGIBLE
    assert res_4.detalhes["recargas_por_ano"] == 6

    # CadÚnico > 24 meses ou CPF irregular -> pendente
    fam_pending = HouseholdProfile(
        membros=[PersonProfile(idade=30), PersonProfile(idade=8)],
        cadunico_meses_desde_atualizacao=25,
        cpf_responsavel_regular=False,
    )
    res_pending = evaluate_gas_do_povo(fam_pending, params)
    assert res_pending.status == EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
    assert len(res_pending.pendencias) == 2
