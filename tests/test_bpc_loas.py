"""Testes de auditoria em trilha dupla do BPC/LOAS e Auxílio-Inclusão."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from direitos_br.models import EligibilityStatus, HouseholdProfile, PersonProfile
from direitos_br.params import load_params
from direitos_br.rules.bpc_loas import evaluate_bpc_loas


def test_bpc_admin_eligible_and_exact_boundary() -> None:
    params = load_params(date(2026, 10, 1))
    # 3 membros, limite exato = 3 * 405.25 = 1215.75
    at_limit = HouseholdProfile(
        membros=[
            PersonProfile(idade=66),
            PersonProfile(idade=35, renda_mensal=Decimal("1215.75")),
            PersonProfile(idade=10),
        ]
    )
    res_ok = evaluate_bpc_loas(at_limit, params)
    assert res_ok.bpc_programa.status == EligibilityStatus.ELIGIBLE
    assert res_ok.bpc_programa.valor_mensal_estimado == Decimal("1621.00")
    assert res_ok.bpc_programa.valor_anual_estimado == Decimal("19452.00")

    # 1 centavo acima (1215.76 / 3 = 405.2533...) deve falhar na comparação exata!
    over_limit = HouseholdProfile(
        membros=[
            PersonProfile(idade=66),
            PersonProfile(idade=35, renda_mensal=Decimal("1215.76")),
            PersonProfile(idade=10),
        ]
    )
    res_fail = evaluate_bpc_loas(over_limit, params)
    assert res_fail.bpc_programa.status == EligibilityStatus.INELIGIBLE
    assert res_fail.auditorias_membros[0].trilha_administrativa.elegivel is False


def test_bpc_statute_exclusions_art20_par14_par9_and_inclusao() -> None:
    params = load_params(date(2026, 10, 1))
    # Idoso 70 anos candidato + outro idoso 68 com aposentadoria de 1 SM (excluído art. 20 §14º)
    # + jovem aprendiz R$ 900 (excluído art. 20 §9º) + PcD com Auxílio-Inclusão (excluído art. 26-A)
    profile = HouseholdProfile(
        membros=[
            PersonProfile(idade=70),
            PersonProfile(idade=68, recebe_aposentadoria_ate_1sm=True),
            PersonProfile(idade=17, renda_aprendiz_ou_estagio=Decimal("900.00")),
            PersonProfile(idade=28, pcd=True, recebe_auxilio_inclusao=True),
        ]
    )
    res = evaluate_bpc_loas(profile, params)
    # Somente o membro 0 é elegível ao BPC; membro 3 já recebe Auxílio-Inclusão (inacumulável)
    assert res.bpc_programa.status == EligibilityStatus.ELIGIBLE
    assert res.bpc_programa.valor_mensal_estimado == Decimal("1621.00")
    assert res.bpc_programa.detalhes["elegiveis_administrativo"] == 1
    audit_idoso = res.auditorias_membros[0]
    assert audit_idoso.membro_indice == 0
    assert audit_idoso.trilha_administrativa.renda_considerada == Decimal("0.00")
    assert len(audit_idoso.trilha_administrativa.itens_excluidos) >= 3


def test_bpc_dual_track_bolsa_familia_and_medical_expenses_judicial() -> None:
    params = load_params(date(2026, 10, 1))
    # 3 membros: renda trabalho R$ 650 + Bolsa Família R$ 749 = R$ 1.399 -> admin = 466.33 > 405.25
    # Na via judicial: exclui BF (749) e deduz R$ 250 de gastos médicos = 400 -> 133.33 <= 405.25
    profile = HouseholdProfile(
        membros=[
            PersonProfile(idade=67),
            PersonProfile(idade=35, renda_mensal=Decimal("650.00")),
            PersonProfile(idade=10),
        ],
        recebe_bolsa_familia_atualmente=True,
        bolsa_familia_valor_atual=Decimal("749.00"),
        despesas_medicas_continuas_nao_supridas=Decimal("250.00"),
    )
    res = evaluate_bpc_loas(profile, params)
    assert res.bpc_programa.status == EligibilityStatus.POTENTIALLY_ELIGIBLE_JUDICIAL
    audit = res.auditorias_membros[0]
    assert audit.trilha_administrativa.elegivel is False
    assert audit.trilha_administrativa.renda_considerada == Decimal("1399.00")
    assert audit.trilha_judicial.elegivel is True
    assert audit.trilha_judicial.renda_considerada == Decimal("400.00")


def test_auxilio_inclusao_eligible_and_above_2sm_limit() -> None:
    params = load_params(date(2026, 10, 1))
    eligible_profile = HouseholdProfile(
        membros=[
            PersonProfile(
                idade=26,
                pcd=True,
                recebe_bpc=True,
                proposta_emprego_formal_salario=Decimal("3242.00"),  # exatamente 2 SM
            )
        ]
    )
    res_ok = evaluate_bpc_loas(eligible_profile, params)
    assert res_ok.auxilio_inclusao_programa.status == EligibilityStatus.ELIGIBLE
    assert res_ok.auxilio_inclusao_programa.valor_mensal_estimado == Decimal("810.50")

    over_profile = HouseholdProfile(
        membros=[
            PersonProfile(
                idade=26,
                pcd=True,
                recebe_bpc=True,
                proposta_emprego_formal_salario=Decimal("3243.00"),
            )
        ]
    )
    res_over = evaluate_bpc_loas(over_profile, params)
    assert res_over.auxilio_inclusao_programa.status == EligibilityStatus.INELIGIBLE
