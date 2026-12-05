"""Testes das regras do Bolsa Família (pré/pós out-2026), Regra de Proteção e simulador."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from direitos_br.models import EligibilityStatus, HouseholdProfile, PersonProfile
from direitos_br.params import load_params
from direitos_br.rules.bolsa_familia import (
    evaluate_bolsa_familia,
    simulate_bolsa_familia_job_transition,
)


def test_bolsa_familia_pre_vs_post_october_2026_floor_and_bpi_bvf() -> None:
    # Família de 3 pessoas: mãe gestante + bebê 4 meses (nutriz) + criança 10 anos
    profile = HouseholdProfile(
        membros=[
            PersonProfile(idade=28, gestante=True, nutriz=True),
            PersonProfile(idade=10),
            PersonProfile(idade=0, idade_meses=4),
        ],
        cadunico_inscrito=True,
        cadunico_meses_desde_atualizacao=2,
    )

    pre = evaluate_bolsa_familia(profile, load_params(date(2026, 6, 1)))
    assert pre.status == EligibilityStatus.ELIGIBLE
    assert pre.brc == Decimal("426.00")  # 3 * 142
    assert pre.bco == Decimal("174.00")  # 600 - 426
    assert pre.bpi == Decimal("150.00")  # 1 * 150
    assert pre.bvf == Decimal("150.00")  # (1 [7-17] + 1 [gestante] + 1 [bebe/nutriz]) * 50
    assert pre.valor_integral == Decimal("900.00")
    assert pre.valor_mensal == Decimal("900.00")

    post = evaluate_bolsa_familia(profile, load_params(date(2026, 10, 1)))
    assert post.status == EligibilityStatus.ELIGIBLE
    assert post.brc == Decimal("492.00")  # 3 * 164
    assert post.bco == Decimal("199.00")  # 691 - 492
    assert post.bpi == Decimal("173.00")  # 1 * 173
    assert post.bvf == Decimal("174.00")  # 3 * 58
    assert post.valor_integral == Decimal("1038.00")
    assert post.valor_mensal == Decimal("1038.00")


def test_bolsa_familia_large_family_exceeds_floor() -> None:
    # 5 membros: BRC > piso (5 * 164 = 820 > 691 -> BCO = 0)
    profile = HouseholdProfile(
        membros=[
            PersonProfile(idade=35),
            PersonProfile(idade=33),
            PersonProfile(idade=12),
            PersonProfile(idade=9),
            PersonProfile(idade=5),
        ],
    )
    res = evaluate_bolsa_familia(profile, load_params(date(2026, 10, 1)))
    assert res.brc == Decimal("820.00")
    assert res.bco == Decimal("0.00")
    assert res.bpi == Decimal("173.00")
    assert res.bvf == Decimal("116.00")
    assert res.valor_integral == Decimal("1109.00")


def test_regra_de_protecao_coortes_e_retorno_garantido() -> None:
    params = load_params(date(2026, 10, 1))
    # 2 pessoas, renda total = 1480 -> per capita = 740.00 (acima de 706, dentro de 759)
    membros = [
        PersonProfile(idade=30, renda_mensal=Decimal("1480.00")),
        PersonProfile(idade=5),
    ]

    coorte_atual = HouseholdProfile(
        membros=membros,
        recebe_bolsa_familia_atualmente=True,
        bolsa_familia_coorte_protecao="post_2025_07",
    )
    res_atual = evaluate_bolsa_familia(coorte_atual, params)
    assert res_atual.status == EligibilityStatus.INELIGIBLE
    assert res_atual.regime == "inelegivel"

    coorte_legada = HouseholdProfile(
        membros=membros,
        recebe_bolsa_familia_atualmente=True,
        bolsa_familia_coorte_protecao="pre_2025_07",
        meses_em_regra_protecao=6,
    )
    res_legada = evaluate_bolsa_familia(coorte_legada, params)
    assert res_legada.status == EligibilityStatus.ALREADY_RECEIVING
    assert res_legada.regime == "regra_de_protecao"
    assert res_legada.meses_maximos_protecao == 24
    assert res_legada.meses_restantes_protecao == 18
    # Valor integral: piso 691 + 173 (BPI) = 864 -> 50% = 432.00
    assert res_legada.valor_mensal == Decimal("432.00")

    retorno = HouseholdProfile(
        membros=[PersonProfile(idade=30), PersonProfile(idade=5)],
        recebe_bolsa_familia_atualmente=False,
        saiu_bolsa_familia_ha_meses=18,
    )
    res_retorno = evaluate_bolsa_familia(retorno, params)
    assert res_retorno.status == EligibilityStatus.ELIGIBLE
    assert res_retorno.regime == "retorno_garantido_elegivel"
    assert res_retorno.retorno_garantido_aplicavel is True


def test_simulate_bolsa_familia_job_transition_all_regimes() -> None:
    params = load_params(date(2026, 10, 1))
    base_profile = HouseholdProfile(
        membros=[
            PersonProfile(idade=29, renda_mensal=Decimal("0.00")),
            PersonProfile(idade=8),
            PersonProfile(idade=4),
        ],
        recebe_bolsa_familia_atualmente=True,
        bolsa_familia_valor_atual=Decimal("922.00"),  # 691 + 173 + 58
    )

    # 1) Permanece na entrada integral: salário 600 -> per capita 200 <= 218
    sim_integral = simulate_bolsa_familia_job_transition(base_profile, Decimal("600.00"), params)
    assert sim_integral.regime_pos_emprego == "integral"
    assert sim_integral.bolsa_familia_durante_protecao == Decimal("922.00")
    assert sim_integral.ganho_liquido_mensal_durante_protecao == Decimal("600.00")
    assert sim_integral.vale_a_pena_financeiramente is True

    # 2) Entra na Regra de Proteção (post_2025_07, 18m): salário 1621 -> per capita 540.33 <= 706
    sim_prot = simulate_bolsa_familia_job_transition(base_profile, Decimal("1621.00"), params)
    assert sim_prot.regime_pos_emprego == "regra_de_protecao"
    assert sim_prot.meses_duracao_regra_protecao == 18
    assert sim_prot.bolsa_familia_durante_protecao == Decimal("461.00")
    assert sim_prot.renda_total_durante_protecao == Decimal("2082.00")
    assert sim_prot.ganho_liquido_mensal_durante_protecao == Decimal("1160.00")
    assert sim_prot.ganho_liquido_mensal_apos_protecao == Decimal("699.00")
    assert sim_prot.vale_a_pena_financeiramente is True
    assert any("1/4 SM" in alerta for alerta in sim_prot.alertas_outros_programas)

    # 3) Ultrapassa teto da Regra de Proteção: salário 2500 -> per capita 833.33 > 706
    sim_exit = simulate_bolsa_familia_job_transition(base_profile, Decimal("2500.00"), params)
    assert sim_exit.regime_pos_emprego == "encerramento_com_retorno_garantido"
    assert sim_exit.bolsa_familia_durante_protecao == Decimal("0.00")
    assert sim_exit.retorno_garantido_meses == 36
    assert sim_exit.vale_a_pena_financeiramente is True
    assert any("1/2 SM" in alerta for alerta in sim_exit.alertas_outros_programas)
