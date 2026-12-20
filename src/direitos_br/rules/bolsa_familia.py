"""Regras do Programa Bolsa Família, Regra de Proteção e simulador de transição de emprego."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from direitos_br.models import (
    BolsaFamiliaResult,
    EligibilityStatus,
    HouseholdProfile,
    JobTransitionSimulationResult,
    ProgramResult,
)
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import (
    cadunico_is_current,
    format_brl,
    household_cadunico_income,
    per_capita_display,
    quantize_brl,
    within_per_capita_limit,
)


def _compute_benefit_components(
    profile: HouseholdProfile,
    params: StatutoryParams,
) -> tuple[Decimal, Decimal, Decimal, Decimal, Decimal]:
    bf = params.bolsa_familia
    total_membros = len(profile.membros)

    brc = quantize_brl(Decimal(total_membros) * bf.brc_por_pessoa)
    bco = quantize_brl(max(Decimal("0.00"), bf.piso_familiar - brc))

    qtd_bpi = sum(1 for m in profile.membros if m.idade < 7)
    bpi = quantize_brl(Decimal(qtd_bpi) * bf.bpi_menor_7_anos)

    qtd_7_a_17 = sum(1 for m in profile.membros if 7 <= m.idade <= 17)
    qtd_gestantes = sum(1 for m in profile.membros if m.gestante)
    qtd_bebes_6m = sum(
        1 for m in profile.membros if m.idade_meses is not None and m.idade_meses <= 6
    )
    qtd_nutrizes = sum(1 for m in profile.membros if m.nutriz)
    qtd_nutriz_ou_bebe = max(qtd_bebes_6m, qtd_nutrizes)

    bvf = quantize_brl(
        Decimal(qtd_7_a_17 + qtd_gestantes + qtd_nutriz_ou_bebe) * bf.bvf_7_a_17_gestante_nutriz
    )
    valor_integral = quantize_brl(brc + bco + bpi + bvf)
    return brc, bco, bpi, bvf, valor_integral


def _protection_bounds(
    coorte: Literal["post_2025_07", "pre_2025_07"],
    params: StatutoryParams,
) -> tuple[Decimal, int]:
    bf = params.bolsa_familia
    if coorte == "pre_2025_07":
        return bf.regra_protecao_legada_limite_per_capita, bf.regra_protecao_legada_meses
    return bf.regra_protecao_atual_limite_per_capita, bf.regra_protecao_atual_meses


def evaluate_bolsa_familia(
    profile: HouseholdProfile,
    params: StatutoryParams,
) -> BolsaFamiliaResult:
    """Avalia elegibilidade e calcula composição do Bolsa Família (pré e pós out/2026)."""
    bf = params.bolsa_familia
    total_membros = len(profile.membros)
    renda_familiar = household_cadunico_income(profile, params)
    renda_pc = per_capita_display(renda_familiar, total_membros)

    brc, bco, bpi, bvf, valor_integral = _compute_benefit_components(profile, params)
    coorte = profile.bolsa_familia_coorte_protecao
    limite_protecao, meses_max_protecao = _protection_bounds(coorte, params)

    cad_atualizado = cadunico_is_current(profile, bf.cadunico_max_meses_atualizacao)
    pendencias: list[str] = []
    if not profile.cadunico_inscrito:
        pendencias.append("Família não inscrita no CadÚnico.")
    elif profile.cadunico_meses_desde_atualizacao > bf.cadunico_max_meses_atualizacao:
        pendencias.append(
            f"CadÚnico desatualizado há {profile.cadunico_meses_desde_atualizacao} meses "
            f"(limite: {bf.cadunico_max_meses_atualizacao} meses)."
        )
    if profile.cadunico_em_averiguacao:
        pendencias.append("CadÚnico em averiguação cadastral.")
    if not profile.cpf_responsavel_regular:
        pendencias.append("CPF da pessoa responsável familiar com pendência na Receita Federal.")

    retorno_garantido_elegivel = (
        profile.saiu_bolsa_familia_ha_meses is not None
        and profile.saiu_bolsa_familia_ha_meses <= bf.retorno_garantido_meses
        and not profile.recebe_bolsa_familia_atualmente
    )

    within_entry = within_per_capita_limit(
        renda_familiar, total_membros, bf.limite_entrada_per_capita
    )
    within_protection = within_per_capita_limit(renda_familiar, total_membros, limite_protecao)

    regime: Literal[
        "entrada_integral",
        "regra_de_protecao",
        "retorno_garantido_elegivel",
        "inelegivel",
    ] = "inelegivel"
    valor_mensal = Decimal("0.00")
    meses_restantes = 0
    proximos_passos: list[str] = []

    if within_entry:
        valor_mensal = valor_integral
        if retorno_garantido_elegivel:
            regime = "retorno_garantido_elegivel"
            proximos_passos.append(
                f"Solicitar reingresso prioritário no CRAS via Retorno Garantido "
                f"(até {bf.retorno_garantido_meses} meses após o desligamento)."
            )
        else:
            regime = "entrada_integral"

        if pendencias:
            status = EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
            proximos_passos.append(
                "Regularizar CadÚnico/CPF no CRAS mais próximo para evitar bloqueio ou "
                "habilitar a concessão."
            )
        elif profile.recebe_bolsa_familia_atualmente:
            status = EligibilityStatus.ALREADY_RECEIVING
            proximos_passos.append(
                "Manter CadÚnico atualizado a cada 24 meses e condicionalidades de "
                "saúde e educação."
            )
        else:
            status = EligibilityStatus.ELIGIBLE
            proximos_passos.append(
                "Procurar o CRAS com documento com foto e CPF de todos os membros para "
                "cadastramento/atualização no CadÚnico."
            )
        resumo = (
            f"Elegível ao valor integral de {format_brl(valor_mensal)}/mês "
            f"(renda per capita {format_brl(renda_pc)} <= "
            f"{format_brl(bf.limite_entrada_per_capita)})."
        )
    elif within_protection and profile.recebe_bolsa_familia_atualmente:
        if profile.meses_em_regra_protecao < meses_max_protecao:
            regime = "regra_de_protecao"
            valor_mensal = quantize_brl(valor_integral * bf.regra_protecao_percentual)
            meses_restantes = meses_max_protecao - profile.meses_em_regra_protecao
            if pendencias:
                status = EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
                proximos_passos.append(
                    "Regularizar pendência cadastral no CRAS para preservar a Regra de Proteção."
                )
            else:
                status = EligibilityStatus.ALREADY_RECEIVING
                proximos_passos.append(
                    f"Benefício mantido em 50% ({format_brl(valor_mensal)}/mês) pela Regra de "
                    f"Proteção por até mais {meses_restantes} meses (coorte {coorte})."
                )
            resumo = (
                f"Em Regra de Proteção (50% = {format_brl(valor_mensal)}/mês, "
                f"{meses_restantes} meses restantes de {meses_max_protecao}; renda per capita "
                f"{format_brl(renda_pc)} <= {format_brl(limite_protecao)})."
            )
        else:
            status = EligibilityStatus.INELIGIBLE
            resumo = (
                f"Prazo máximo da Regra de Proteção ({meses_max_protecao} meses) concluído. "
                f"Família conta com Retorno Garantido por {bf.retorno_garantido_meses} meses."
            )
            proximos_passos.append(
                f"Caso a renda volte a cair para até {format_brl(bf.limite_entrada_per_capita)} "
                f"por pessoa em até {bf.retorno_garantido_meses} meses, procurar o CRAS para "
                "Retorno Garantido."
            )
    else:
        status = EligibilityStatus.INELIGIBLE
        if not profile.recebe_bolsa_familia_atualmente and within_protection:
            resumo = (
                f"Renda per capita de {format_brl(renda_pc)} supera o limite de entrada "
                f"({format_brl(bf.limite_entrada_per_capita)}). A Regra de Proteção até "
                f"{format_brl(limite_protecao)} aplica-se apenas a famílias já beneficiárias."
            )
        else:
            resumo = (
                f"Renda per capita de {format_brl(renda_pc)} supera os limites do Bolsa Família "
                f"(entrada {format_brl(bf.limite_entrada_per_capita)} / proteção "
                f"{format_brl(limite_protecao)})."
            )
        if profile.recebe_bolsa_familia_atualmente:
            proximos_passos.append(
                f"Desligamento com direito ao Retorno Garantido por até "
                f"{bf.retorno_garantido_meses} meses caso a renda per capita volte a cair."
            )

    if not cad_atualizado and status == EligibilityStatus.ELIGIBLE:
        status = EligibilityStatus.ELIGIBLE_PENDING_CADUNICO

    aviso_bf = (
        "Atenção contra golpes e boatos: não existe 13º salário federal do Bolsa Família "
        "(Lei nº 14.601/2023) e o empréstimo consignado com desconto no benefício está "
        "proibido/extinto (alternativa oficial de crédito produtivo no CadÚnico: Acredita no "
        "Primeiro Passo, Lei nº 14.995/2024). Desconfie de links por SMS ou WhatsApp"
    )
    if params.meta.version >= "2026-10":
        aviso_bf += "; o calendário oficial de 2027 aguarda publicação pelo MDS."
    else:
        aviso_bf += "."
    proximos_passos.append(aviso_bf)

    valor_anual = quantize_brl(valor_mensal * Decimal(12))
    return BolsaFamiliaResult(
        status=status,
        versao_parametros=params.meta.version,
        total_membros=total_membros,
        renda_familiar_considerada=quantize_brl(renda_familiar),
        renda_per_capita=renda_pc,
        limite_entrada_per_capita=bf.limite_entrada_per_capita,
        limite_protecao_per_capita=limite_protecao,
        brc=brc,
        bco=bco,
        bpi=bpi,
        bvf=bvf,
        valor_integral=valor_integral,
        valor_mensal=valor_mensal,
        valor_anual=valor_anual,
        regime=regime,
        coorte_protecao=coorte,
        meses_maximos_protecao=meses_max_protecao,
        meses_restantes_protecao=meses_restantes,
        retorno_garantido_aplicavel=retorno_garantido_elegivel,
        base_legal=bf.legal_basis,
        resumo=resumo,
        pendencias=pendencias,
        proximos_passos=proximos_passos,
    )


def bolsa_familia_to_program_result(result: BolsaFamiliaResult) -> ProgramResult:
    """Converte o resultado detalhado do Bolsa Família para o formato unificado de check-up."""
    return ProgramResult(
        programa_id="bolsa_familia",
        nome="Programa Bolsa Família",
        status=result.status,
        valor_mensal_estimado=result.valor_mensal,
        valor_anual_estimado=result.valor_anual,
        base_legal=result.base_legal,
        resumo=result.resumo,
        detalhes={
            "regime": result.regime,
            "coorte_protecao": result.coorte_protecao,
            "brc": str(result.brc),
            "bco": str(result.bco),
            "bpi": str(result.bpi),
            "bvf": str(result.bvf),
            "valor_integral": str(result.valor_integral),
            "renda_per_capita": str(result.renda_per_capita),
            "meses_restantes_protecao": result.meses_restantes_protecao,
            "retorno_garantido_aplicavel": result.retorno_garantido_aplicavel,
        },
        pendencias=result.pendencias,
        proximos_passos=result.proximos_passos,
    )


def simulate_bolsa_familia_job_transition(
    profile: HouseholdProfile,
    salario_bruto_proposto: Decimal,
    params: StatutoryParams,
    coorte_protecao: Literal["post_2025_07", "pre_2025_07"] | None = None,
) -> JobTransitionSimulationResult:
    """Simula ganho líquido e impacto em outros programas ao aceitar emprego formal."""
    if salario_bruto_proposto < Decimal("0.00"):
        raise ValueError("Salário bruto proposto não pode ser negativo.")

    bf = params.bolsa_familia
    total_membros = len(profile.membros)
    coorte = (
        coorte_protecao if coorte_protecao is not None else profile.bolsa_familia_coorte_protecao
    )
    limite_protecao, meses_max_protecao = _protection_bounds(coorte, params)

    eval_atual = evaluate_bolsa_familia(profile, params)
    renda_atual = eval_atual.renda_familiar_considerada
    renda_pc_atual = eval_atual.renda_per_capita

    bf_atual = (
        quantize_brl(profile.bolsa_familia_valor_atual)
        if profile.bolsa_familia_valor_atual > Decimal("0.00")
        else eval_atual.valor_mensal
    )
    renda_total_atual = quantize_brl(renda_atual + bf_atual)

    renda_pos = quantize_brl(renda_atual + salario_bruto_proposto)
    renda_pc_pos = per_capita_display(renda_pos, total_membros)

    regime_pos: Literal[
        "integral",
        "regra_de_protecao",
        "encerramento_com_retorno_garantido",
    ]
    if within_per_capita_limit(renda_pos, total_membros, bf.limite_entrada_per_capita):
        regime_pos = "integral"
        bf_durante_protecao = eval_atual.valor_integral
        meses_protecao = 0
        bf_apos_protecao = eval_atual.valor_integral
    elif within_per_capita_limit(renda_pos, total_membros, limite_protecao):
        regime_pos = "regra_de_protecao"
        bf_durante_protecao = quantize_brl(eval_atual.valor_integral * bf.regra_protecao_percentual)
        meses_protecao = meses_max_protecao
        bf_apos_protecao = Decimal("0.00")
    else:
        regime_pos = "encerramento_com_retorno_garantido"
        bf_durante_protecao = Decimal("0.00")
        meses_protecao = 0
        bf_apos_protecao = Decimal("0.00")

    renda_total_durante = quantize_brl(renda_pos + bf_durante_protecao)
    ganho_durante = quantize_brl(renda_total_durante - renda_total_atual)
    renda_total_apos = quantize_brl(renda_pos + bf_apos_protecao)
    ganho_apos = quantize_brl(renda_total_apos - renda_total_atual)

    vale_a_pena = ganho_durante > Decimal("0.00") and ganho_apos >= Decimal("0.00")

    alertas: list[str] = []
    sm = params.salario_minimo
    if within_per_capita_limit(renda_atual, total_membros, sm.um_quarto) and not (
        within_per_capita_limit(renda_pos, total_membros, sm.um_quarto)
    ):
        alertas.append(
            f"Renda per capita ultrapassa 1/4 SM ({format_brl(sm.um_quarto)}): "
            "pode impactar critério administrativo do BPC/LOAS (avaliar Auxílio-Inclusão se PcD)."
        )
    if within_per_capita_limit(renda_atual, total_membros, sm.meio) and not (
        within_per_capita_limit(renda_pos, total_membros, sm.meio)
    ):
        alertas.append(
            f"Renda per capita ultrapassa 1/2 SM ({format_brl(sm.meio)}): "
            "migra da TSEE 80 kWh gratuita para Desconto Social (120 kWh CDE, até 1 SM/capita) "
            "e cessa elegibilidade para Água Social, Gás do Povo e Pé-de-Meia."
        )
    if within_per_capita_limit(renda_atual, total_membros, sm.valor) and not (
        within_per_capita_limit(renda_pos, total_membros, sm.valor)
    ):
        alertas.append(
            f"Renda per capita ultrapassa 1 SM ({format_brl(sm.valor)}): "
            "encerra também o Desconto Social de energia elétrica."
        )
    if renda_atual <= sm.dois and renda_pos > sm.dois:
        alertas.append(
            f"Renda familiar total ultrapassa 2 SM ({format_brl(sm.dois)}): "
            "encerra elegibilidade à ID Jovem."
        )

    if regime_pos == "integral":
        resumo = (
            f"Com salário de {format_brl(salario_bruto_proposto)}, a família permanece dentro "
            f"da linha de entrada ({format_brl(renda_pc_pos)}/pessoa) e mantém 100% do "
            f"Bolsa Família ({format_brl(bf_durante_protecao)}). "
            f"Ganho líquido: +{format_brl(ganho_durante)}/mês."
        )
    elif regime_pos == "regra_de_protecao":
        resumo = (
            f"Aciona Regra de Proteção (coorte {coorte}, {meses_protecao} meses): Bolsa Família "
            f"passa para {format_brl(bf_durante_protecao)}/mês (50%) e renda total vai para "
            f"{format_brl(renda_total_durante)}/mês (variação: {format_brl(ganho_durante)}/mês "
            f"durante a proteção; {format_brl(ganho_apos)}/mês após encerramento)."
        )
    else:
        resumo = (
            f"Renda per capita de {format_brl(renda_pc_pos)} supera o teto da Regra de Proteção "
            f"({format_brl(limite_protecao)}). O Bolsa Família é encerrado com Retorno Garantido "
            f"por {bf.retorno_garantido_meses} meses; renda mensal líquida varia "
            f"{format_brl(ganho_apos)}/mês."
        )

    return JobTransitionSimulationResult(
        versao_parametros=params.meta.version,
        coorte_protecao=coorte,
        salario_bruto_proposto=quantize_brl(salario_bruto_proposto),
        renda_familiar_atual=quantize_brl(renda_atual),
        renda_per_capita_atual=renda_pc_atual,
        bolsa_familia_atual=bf_atual,
        renda_total_atual=renda_total_atual,
        renda_familiar_pos_emprego=renda_pos,
        renda_per_capita_pos_emprego=renda_pc_pos,
        regime_pos_emprego=regime_pos,
        meses_duracao_regra_protecao=meses_protecao,
        bolsa_familia_durante_protecao=bf_durante_protecao,
        renda_total_durante_protecao=renda_total_durante,
        ganho_liquido_mensal_durante_protecao=ganho_durante,
        renda_total_apos_protecao=renda_total_apos,
        ganho_liquido_mensal_apos_protecao=ganho_apos,
        retorno_garantido_meses=bf.retorno_garantido_meses,
        vale_a_pena_financeiramente=vale_a_pena,
        alertas_outros_programas=alertas,
        resumo=resumo,
        base_legal=bf.legal_basis,
    )
