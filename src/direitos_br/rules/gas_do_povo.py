"""Regras do Programa Gás do Povo (Lei nº 15.348/2026)."""

from __future__ import annotations

from direitos_br.models import EligibilityStatus, HouseholdProfile, ProgramResult
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import (
    cadunico_is_current,
    format_brl,
    household_cadunico_income,
    per_capita_display,
    within_per_capita_limit,
)


def evaluate_gas_do_povo(
    profile: HouseholdProfile,
    params: StatutoryParams,
) -> ProgramResult:
    """Avalia elegibilidade e cota anual de recargas do Programa Gás do Povo."""
    gas = params.gas_do_povo
    total_membros = len(profile.membros)
    renda_total = household_cadunico_income(profile, params)
    renda_pc = per_capita_display(renda_total, total_membros)
    ate_meio_sm = within_per_capita_limit(
        renda_total, total_membros, gas.limite_per_capita_cadunico
    )
    cad_atualizado = cadunico_is_current(profile, gas.cadunico_max_meses_atualizacao)

    pendencias: list[str] = []
    if not profile.cadunico_inscrito:
        pendencias.append("Inscrição no CadÚnico obrigatória.")
    elif profile.cadunico_meses_desde_atualizacao > gas.cadunico_max_meses_atualizacao:
        pendencias.append(
            f"CadÚnico desatualizado há {profile.cadunico_meses_desde_atualizacao} meses "
            f"(máximo: {gas.cadunico_max_meses_atualizacao} meses)."
        )
    if profile.cadunico_em_averiguacao:
        pendencias.append("Cadastro em averiguação cadastral no CadÚnico.")
    if not profile.cpf_responsavel_regular:
        pendencias.append("CPF da pessoa responsável familiar com pendência na Receita Federal.")

    if total_membros < gas.minimo_membros_familia:
        return ProgramResult(
            programa_id="gas_do_povo",
            nome="Programa Gás do Povo",
            status=EligibilityStatus.INELIGIBLE,
            valor_mensal_estimado=None,
            valor_anual_estimado=None,
            base_legal=gas.legal_basis,
            resumo=(
                f"Família unipessoal ({total_membros} pessoa): o Programa Gás do Povo exige "
                f"no mínimo {gas.minimo_membros_familia} integrantes no mesmo CadÚnico."
            ),
            detalhes={"total_membros": total_membros, "recargas_por_ano": 0},
            pendencias=pendencias,
            proximos_passos=[],
        )

    if not ate_meio_sm:
        return ProgramResult(
            programa_id="gas_do_povo",
            nome="Programa Gás do Povo",
            status=EligibilityStatus.INELIGIBLE,
            valor_mensal_estimado=None,
            valor_anual_estimado=None,
            base_legal=gas.legal_basis,
            resumo=(
                f"Renda per capita de {format_brl(renda_pc)} supera o limite de 1/2 SM "
                f"({format_brl(gas.limite_per_capita_cadunico)})."
            ),
            detalhes={"total_membros": total_membros, "recargas_por_ano": 0},
            pendencias=pendencias,
            proximos_passos=[],
        )

    recargas_ano = (
        gas.recargas_ano_4_ou_mais_membros if total_membros >= 4 else gas.recargas_ano_2_a_3_membros
    )

    if cad_atualizado and profile.cpf_responsavel_regular:
        status = EligibilityStatus.ELIGIBLE
        passos = [
            "Consultar disponibilidade mensal do vale-recarga no app Meu Social ou Disque 121 "
            "e trocar o botijão de 13 kg diretamente em revenda credenciada (sujeito à "
            "priorização e disponibilidade orçamentária)."
        ]
    else:
        status = EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
        passos = [
            "Regularizar o CadÚnico no CRAS (atualização <= 24 meses) e/ou regularizar o CPF "
            "da pessoa responsável familiar na Receita Federal."
        ]

    resumo = (
        f"Elegível ao Programa Gás do Povo com direito a até {recargas_ano} recargas gratuitas "
        f"de botijão 13 kg/ano ({total_membros} membros, renda per capita {format_brl(renda_pc)} "
        f"<= {format_brl(gas.limite_per_capita_cadunico)})."
    )

    return ProgramResult(
        programa_id="gas_do_povo",
        nome="Programa Gás do Povo",
        status=status,
        valor_mensal_estimado=None,
        valor_anual_estimado=None,
        base_legal=gas.legal_basis,
        resumo=resumo,
        detalhes={
            "total_membros": total_membros,
            "recargas_por_ano": recargas_ano,
            "renda_per_capita": str(renda_pc),
            "cadunico_atualizado": cad_atualizado,
        },
        pendencias=pendencias,
        proximos_passos=passos,
    )
