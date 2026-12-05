"""Regras da Tarifa Social de Energia Elétrica / Desconto Social e Tarifa Social de Água."""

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


def evaluate_tarifa_social_energia(
    profile: HouseholdProfile,
    params: StatutoryParams,
) -> ProgramResult:
    """Avalia Faixa 1 TSEE (100% até 80 kWh) e Faixa 2 Desconto Social (CDE até 120 kWh)."""
    tsee = params.tarifa_social_energia
    total_membros = len(profile.membros)
    renda_total = household_cadunico_income(profile, params)
    renda_pc = per_capita_display(renda_total, total_membros)
    cad_atualizado = cadunico_is_current(profile, tsee.cadunico_max_meses_atualizacao)

    tem_bpc = any(m.recebe_bpc for m in profile.membros)
    tem_aparelho_medico = any(m.usa_aparelho_medico_eletrico for m in profile.membros)

    ate_meio_sm = within_per_capita_limit(
        renda_total, total_membros, tsee.tsee_limite_per_capita_cadunico
    )
    ate_3_sm_familiar = renda_total <= tsee.tsee_limite_renda_familiar_aparelho_medico
    ate_um_sm = within_per_capita_limit(
        renda_total, total_membros, tsee.desconto_social_limite_per_capita_max
    )

    pendencias: list[str] = []
    if not profile.cadunico_inscrito and not tem_bpc:
        pendencias.append("Necessário estar inscrito no CadÚnico (ou possuir titular de BPC).")
    elif profile.cadunico_inscrito and (
        profile.cadunico_meses_desde_atualizacao > tsee.cadunico_max_meses_atualizacao
    ):
        pendencias.append(
            f"CadÚnico desatualizado há {profile.cadunico_meses_desde_atualizacao} meses "
            f"(máximo: {tsee.cadunico_max_meses_atualizacao} meses)."
        )
    if profile.cadunico_em_averiguacao:
        pendencias.append("CadÚnico em averiguação cadastral.")

    motivos_faixa_1: list[str] = []
    if ate_meio_sm:
        motivos_faixa_1.append(
            f"renda per capita <= 1/2 SM ({format_brl(tsee.tsee_limite_per_capita_cadunico)})"
        )
    if tem_bpc:
        motivos_faixa_1.append("titular de BPC/LOAS no domicílio")
    if profile.indigena_ou_quilombola:
        motivos_faixa_1.append("família indígena ou quilombola no CadÚnico")
    if tem_aparelho_medico and ate_3_sm_familiar:
        motivos_faixa_1.append(
            f"uso contínuo de aparelho médico elétrico com renda familiar <= 3 SM "
            f"({format_brl(tsee.tsee_limite_renda_familiar_aparelho_medico)})"
        )

    consumo_info = ""
    if profile.consumo_energia_kwh_mes is not None:
        consumo_info = f" Consumo informado: {profile.consumo_energia_kwh_mes} kWh/mês."

    if motivos_faixa_1:
        status = (
            EligibilityStatus.ELIGIBLE
            if (cad_atualizado or tem_bpc) and not profile.cadunico_em_averiguacao
            else EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
        )
        resumo = (
            f"Elegível à Faixa 1 — TSEE (100% gratuita até {tsee.tsee_faixa_gratuita_kwh} kWh/mês) "
            f"por: {', '.join(motivos_faixa_1)}.{consumo_info}"
        )
        passos = [
            "Concessionária aplica de forma automática pelo cruzamento com o CadÚnico/BPC; "
            "caso não conste na fatura, apresentar número do NIS/NB na distribuidora."
        ]
        faixa = "faixa_1_tsee_80kwh"
    elif ate_um_sm and not ate_meio_sm:
        status = (
            EligibilityStatus.ELIGIBLE
            if cad_atualizado
            else EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
        )
        resumo = (
            f"Elegível à Faixa 2 — Desconto Social (isenção de encargo CDE até "
            f"{tsee.desconto_social_faixa_cde_kwh} kWh/mês; "
            f"renda per capita {format_brl(renda_pc)} "
            f"entre 1/2 SM e 1 SM).{consumo_info}"
        )
        passos = [
            "Manter CadÚnico atualizado na faixa até 1 SM/capita para aplicação automática na "
            "conta de luz (Lei nº 15.235/2025)."
        ]
        faixa = "faixa_2_desconto_social_120kwh"
    else:
        status = EligibilityStatus.INELIGIBLE
        resumo = (
            f"Renda per capita de {format_brl(renda_pc)} supera os limites da TSEE "
            f"(1/2 SM) e do Desconto Social (1 SM), sem enquadramento em BPC, "
            "indígena/quilombola ou aparelho médico até 3 SM."
        )
        passos = []
        faixa = "inelegivel"

    return ProgramResult(
        programa_id="tarifa_social_energia",
        nome="Tarifa Social de Energia Elétrica / Desconto Social (Luz do Povo)",
        status=status,
        valor_mensal_estimado=None,
        valor_anual_estimado=None,
        base_legal=tsee.legal_basis,
        resumo=resumo,
        detalhes={
            "faixa": faixa,
            "tsee_faixa_gratuita_kwh": tsee.tsee_faixa_gratuita_kwh,
            "desconto_social_faixa_cde_kwh": tsee.desconto_social_faixa_cde_kwh,
            "renda_per_capita": str(renda_pc),
            "renda_familiar_total": str(renda_total),
            "consumo_kwh_informado": profile.consumo_energia_kwh_mes,
        },
        pendencias=pendencias,
        proximos_passos=passos,
    )


def evaluate_tarifa_social_agua(
    profile: HouseholdProfile,
    params: StatutoryParams,
) -> ProgramResult:
    """Avalia elegibilidade à Tarifa Social de Água e Esgoto (50% até 15 m³/mês)."""
    agua = params.tarifa_social_agua
    total_membros = len(profile.membros)
    renda_total = household_cadunico_income(profile, params)
    renda_pc = per_capita_display(renda_total, total_membros)
    cad_atualizado = cadunico_is_current(profile, agua.cadunico_max_meses_atualizacao)

    tem_bpc = any(m.recebe_bpc for m in profile.membros)
    ate_meio_sm = within_per_capita_limit(
        renda_total, total_membros, agua.limite_per_capita_cadunico
    )

    pendencias: list[str] = []
    if not profile.cadunico_inscrito and not tem_bpc:
        pendencias.append("Inscrição no CadÚnico ou titularidade de BPC é obrigatória.")
    elif profile.cadunico_inscrito and (
        profile.cadunico_meses_desde_atualizacao > agua.cadunico_max_meses_atualizacao
    ):
        pendencias.append(
            f"CadÚnico desatualizado há {profile.cadunico_meses_desde_atualizacao} meses "
            f"(limite: {agua.cadunico_max_meses_atualizacao} meses)."
        )
    if profile.cadunico_em_averiguacao:
        pendencias.append("CadÚnico em averiguação cadastral.")

    if ate_meio_sm or tem_bpc:
        status = (
            EligibilityStatus.ELIGIBLE
            if (cad_atualizado or tem_bpc) and not profile.cadunico_em_averiguacao
            else EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
        )
        consumo_txt = (
            f" Consumo informado: {profile.consumo_agua_m3_mes} m³/mês."
            if profile.consumo_agua_m3_mes is not None
            else ""
        )
        resumo = (
            f"Elegível a 50% de desconto na tarifa de água e esgoto até {agua.faixa_consumo_m3} "
            f"m³/mês (CadÚnico <= 1/2 SM ou BPC).{consumo_txt}"
        )
        passos = [
            "Verificar aplicação automática na conta de água; se ausente, solicitar na "
            "prestadora local de saneamento com comprovante do CadÚnico ou BPC."
        ]
    else:
        status = EligibilityStatus.INELIGIBLE
        resumo = (
            f"Renda per capita ({format_brl(renda_pc)}) acima de 1/2 SM "
            f"({format_brl(agua.limite_per_capita_cadunico)}) e sem beneficiário de BPC."
        )
        passos = []

    return ProgramResult(
        programa_id="tarifa_social_agua",
        nome="Tarifa Social de Água e Esgoto",
        status=status,
        valor_mensal_estimado=None,
        valor_anual_estimado=None,
        base_legal=agua.legal_basis,
        resumo=resumo,
        detalhes={
            "desconto_percentual": str(agua.desconto_percentual),
            "faixa_consumo_m3": agua.faixa_consumo_m3,
            "renda_per_capita": str(renda_pc),
            "consumo_m3_informado": profile.consumo_agua_m3_mes,
        },
        pendencias=pendencias,
        proximos_passos=passos,
    )
