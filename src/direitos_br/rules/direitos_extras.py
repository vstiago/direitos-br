"""Regras para Farmácia Popular, ID Jovem, Carteira do Idoso e Isenção ENEM/Concursos."""

from __future__ import annotations

from direitos_br.models import EligibilityStatus, HouseholdProfile, ProgramResult
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import (
    cadunico_is_current,
    format_brl,
    household_cadunico_income,
    member_cadunico_income,
    per_capita_display,
    within_per_capita_limit,
)


def evaluate_farmacia_popular(
    profile: HouseholdProfile,
    params: StatutoryParams,
) -> ProgramResult:
    """Avalia Farmácia Popular (41 itens gratuitos, fraldas geriátricas e Dignidade Menstrual)."""
    ext = params.extras
    total_membros = len(profile.membros)
    renda_total = household_cadunico_income(profile, params)
    renda_pc = per_capita_display(renda_total, total_membros)
    cad_atualizado = cadunico_is_current(profile, max_months=24)

    membros_cpf_regular = [idx for idx, m in enumerate(profile.membros) if m.cpf_regular]
    fraldas_indices = [
        idx
        for idx, m in enumerate(profile.membros)
        if m.cpf_regular and (m.idade >= ext.farmacia_popular_fralda_idade_min or m.pcd)
    ]

    dignidade_indices: list[int] = []
    ate_218 = within_per_capita_limit(
        renda_total, total_membros, ext.dignidade_menstrual_limite_per_capita_geral
    )
    ate_meio_sm = within_per_capita_limit(
        renda_total, total_membros, ext.dignidade_menstrual_limite_per_capita_estudante
    )
    for idx, m in enumerate(profile.membros):
        if (
            m.cpf_regular
            and m.pessoa_que_menstrua
            and ext.dignidade_menstrual_idade_min <= m.idade <= ext.dignidade_menstrual_idade_max
            and (
                profile.situacao_rua
                or (profile.cadunico_inscrito and ate_218)
                or (profile.cadunico_inscrito and m.estudante_ensino_medio_publico and ate_meio_sm)
            )
        ):
            dignidade_indices.append(idx)

    pendencias: list[str] = []
    if len(membros_cpf_regular) < total_membros:
        pendencias.append("Há membro(s) com CPF irregular na Receita Federal.")

    if not membros_cpf_regular:
        return ProgramResult(
            programa_id="farmacia_popular",
            nome="Farmácia Popular & Dignidade Menstrual",
            status=EligibilityStatus.INELIGIBLE,
            base_legal=ext.legal_basis_farmacia_popular,
            resumo="Retirada na Farmácia Popular exige CPF em situação regular.",
            detalhes={},
            pendencias=pendencias,
            proximos_passos=["Regularizar CPF na Receita Federal."],
        )

    partes: list[str] = [
        f"Acesso universal aos {ext.farmacia_popular_itens_gratuitos} medicamentos/insumos "
        "gratuitos com CPF e receita médica (SUS ou particular)"
    ]
    if fraldas_indices:
        partes.append(
            f"fraldas geriátricas gratuitas para {len(fraldas_indices)} membro(s) "
            "(60+ ou PcD com laudo/receita)"
        )
    if dignidade_indices:
        partes.append(
            f"absorventes gratuitos pelo Programa Dignidade Menstrual para "
            f"{len(dignidade_indices)} pessoa(s)"
        )

    status = EligibilityStatus.ELIGIBLE
    if dignidade_indices and not cad_atualizado and not profile.situacao_rua:
        pendencias.append(
            "Dignidade Menstrual requer CadÚnico atualizado para emissão de autorização no "
            "Meu SUS Digital."
        )

    return ProgramResult(
        programa_id="farmacia_popular",
        nome="Farmácia Popular & Dignidade Menstrual",
        status=status,
        base_legal=ext.legal_basis_farmacia_popular,
        resumo="; ".join(partes) + ".",
        detalhes={
            "itens_gratuitos": ext.farmacia_popular_itens_gratuitos,
            "membros_fraldas_indices": fraldas_indices,
            "membros_dignidade_menstrual_indices": dignidade_indices,
            "renda_per_capita": str(renda_pc),
        },
        pendencias=pendencias,
        proximos_passos=[
            "Apresentar documento com foto, CPF e receita válida em farmácia credenciada; "
            "para Dignidade Menstrual, emitir autorização no Meu SUS Digital ou UBS."
        ],
    )


def evaluate_id_jovem(
    profile: HouseholdProfile,
    params: StatutoryParams,
) -> ProgramResult:
    """Avalia ID Jovem (15 a 29 anos, CadÚnico e renda familiar total <= 2 SM)."""
    ext = params.extras
    renda_total = household_cadunico_income(profile, params)
    cad_atualizado = cadunico_is_current(profile, max_months=24)

    jovens_indices = [
        idx
        for idx, m in enumerate(profile.membros)
        if ext.id_jovem_idade_min <= m.idade <= ext.id_jovem_idade_max
    ]

    pendencias: list[str] = []
    if not profile.cadunico_inscrito:
        pendencias.append("Inscrição no CadÚnico obrigatória.")
    elif profile.cadunico_meses_desde_atualizacao > 24:
        pendencias.append(
            f"CadÚnico desatualizado há {profile.cadunico_meses_desde_atualizacao} meses (máx. 24)."
        )
    if profile.cadunico_em_averiguacao:
        pendencias.append("CadÚnico em averiguação cadastral.")

    renda_ok = renda_total <= ext.id_jovem_limite_renda_familiar_total
    if not jovens_indices or not renda_ok:
        motivo = (
            "Nenhum membro na faixa etária de 15 a 29 anos."
            if not jovens_indices
            else (
                f"Renda familiar total ({format_brl(renda_total)}) excede 2 SM "
                f"({format_brl(ext.id_jovem_limite_renda_familiar_total)})."
            )
        )
        return ProgramResult(
            programa_id="id_jovem",
            nome="ID Jovem (Identidade Jovem)",
            status=EligibilityStatus.INELIGIBLE,
            base_legal=ext.legal_basis_id_jovem,
            resumo=motivo,
            detalhes={"membros_elegiveis_indices": [], "renda_familiar_total": str(renda_total)},
            pendencias=pendencias,
            proximos_passos=[],
        )

    status = (
        EligibilityStatus.ELIGIBLE
        if cad_atualizado
        else EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
    )
    return ProgramResult(
        programa_id="id_jovem",
        nome="ID Jovem (Identidade Jovem)",
        status=status,
        base_legal=ext.legal_basis_id_jovem,
        resumo=(
            f"{len(jovens_indices)} jovem(ns) entre {ext.id_jovem_idade_min} e "
            f"{ext.id_jovem_idade_max} anos elegível(is) (renda familiar total "
            f"{format_brl(renda_total)} <= 2 SM = "
            f"{format_brl(ext.id_jovem_limite_renda_familiar_total)})."
        ),
        detalhes={
            "membros_elegiveis_indices": jovens_indices,
            "renda_familiar_total": str(renda_total),
            "limite_renda_familiar_total": str(ext.id_jovem_limite_renda_familiar_total),
        },
        pendencias=pendencias,
        proximos_passos=[
            "Emitir a carteira digital gratuita no aplicativo/portal ID Jovem usando o NIS "
            "para meia-entrada cultural e vagas gratuitas/com desconto em transporte interestadual."
        ],
    )


def evaluate_carteira_pessoa_idoso(
    profile: HouseholdProfile,
    params: StatutoryParams,
) -> ProgramResult:
    """Avalia Carteira da Pessoa Idosa (60+ anos, renda individual <= 2 SM, CadÚnico)."""
    ext = params.extras
    cad_atualizado = cadunico_is_current(profile, max_months=24)
    elegiveis_indices: list[int] = []
    idosos_acima_renda: list[int] = []

    for idx, m in enumerate(profile.membros):
        if m.idade >= ext.carteira_idoso_idade_min:
            renda_individual = member_cadunico_income(m, params)
            if renda_individual <= ext.carteira_idoso_limite_renda_individual:
                elegiveis_indices.append(idx)
            else:
                idosos_acima_renda.append(idx)

    pendencias: list[str] = []
    if not profile.cadunico_inscrito:
        pendencias.append("Inscrição no CadÚnico obrigatória para emissão da Carteira.")
    elif profile.cadunico_meses_desde_atualizacao > 24:
        pendencias.append(
            f"CadÚnico desatualizado há {profile.cadunico_meses_desde_atualizacao} meses (máx. 24)."
        )
    if profile.cadunico_em_averiguacao:
        pendencias.append("CadÚnico em averiguação cadastral.")

    if not elegiveis_indices:
        motivo = (
            f"Renda individual superior a 2 SM "
            f"({format_brl(ext.carteira_idoso_limite_renda_individual)})."
            if idosos_acima_renda
            else "Nenhum membro com 60 anos ou mais informado."
        )
        return ProgramResult(
            programa_id="carteira_pessoa_idoso",
            nome="Carteira da Pessoa Idosa",
            status=EligibilityStatus.INELIGIBLE,
            base_legal=ext.legal_basis_carteira_idoso,
            resumo=motivo,
            detalhes={"membros_elegiveis_indices": []},
            pendencias=pendencias,
            proximos_passos=[],
        )

    status = (
        EligibilityStatus.ELIGIBLE
        if cad_atualizado
        else EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
    )
    return ProgramResult(
        programa_id="carteira_pessoa_idoso",
        nome="Carteira da Pessoa Idosa",
        status=status,
        base_legal=ext.legal_basis_carteira_idoso,
        resumo=(
            f"{len(elegiveis_indices)} pessoa(s) com 60+ anos elegível(is) "
            f"(renda individual <= 2 SM = "
            f"{format_brl(ext.carteira_idoso_limite_renda_individual)})."
        ),
        detalhes={
            "membros_elegiveis_indices": elegiveis_indices,
            "limite_renda_individual": str(ext.carteira_idoso_limite_renda_individual),
        },
        pendencias=pendencias,
        proximos_passos=[
            "Emitir gratuitamente pelo portal carteiraidoso.cidadania.gov.br com Gov.br "
            "(ou presencialmente no CRAS) para gratuidade/desconto de 50% em passagens "
            "interestaduais."
        ],
    )


def evaluate_isencao_concursos_enem(
    profile: HouseholdProfile,
    params: StatutoryParams,
) -> ProgramResult:
    """Avalia isenção de taxa em concursos federais e ENEM (Lei nº 13.656/2018)."""
    ext = params.extras
    total_membros = len(profile.membros)
    renda_total = household_cadunico_income(profile, params)
    renda_pc = per_capita_display(renda_total, total_membros)
    cad_atualizado = cadunico_is_current(profile, max_months=24)

    ate_meio_sm = within_per_capita_limit(
        renda_total, total_membros, ext.isencao_concursos_limite_per_capita
    )
    doadores_indices = [idx for idx, m in enumerate(profile.membros) if m.doador_medula_ossea]

    pendencias: list[str] = []
    if ate_meio_sm and not profile.cadunico_inscrito and not doadores_indices:
        pendencias.append("Inscrição no CadÚnico necessária para isenção por critério de renda.")
    elif (
        ate_meio_sm and profile.cadunico_inscrito and profile.cadunico_meses_desde_atualizacao > 24
    ):
        pendencias.append(
            f"CadÚnico desatualizado há {profile.cadunico_meses_desde_atualizacao} meses (máx. 24)."
        )

    if doadores_indices or (ate_meio_sm and cad_atualizado):
        motivos: list[str] = []
        if ate_meio_sm and cad_atualizado:
            motivos.append(
                f"CadÚnico atualizado com renda per capita <= 1/2 SM "
                f"({format_brl(ext.isencao_concursos_limite_per_capita)})"
            )
        if doadores_indices:
            motivos.append(
                f"doador(a) de medula óssea no REDOME (membro(s) {doadores_indices}, "
                "independente de renda)"
            )
        return ProgramResult(
            programa_id="isencao_concursos_enem",
            nome="Isenção de Taxa em Concursos Federais e ENEM",
            status=EligibilityStatus.ELIGIBLE,
            base_legal=ext.legal_basis_isencao_concursos,
            resumo=f"Elegível à isenção total de taxa por: {' e '.join(motivos)}.",
            detalhes={
                "elegivel_por_cadunico": ate_meio_sm and cad_atualizado,
                "doadores_medula_indices": doadores_indices,
                "renda_per_capita": str(renda_pc),
            },
            pendencias=pendencias,
            proximos_passos=[
                "Informar o NIS (CadÚnico) ou anexar comprovante/carteirinha REDOME dentro do "
                "prazo de solicitação de isenção previsto no edital do concurso ou do ENEM."
            ],
        )

    if ate_meio_sm:
        return ProgramResult(
            programa_id="isencao_concursos_enem",
            nome="Isenção de Taxa em Concursos Federais e ENEM",
            status=EligibilityStatus.ELIGIBLE_PENDING_CADUNICO,
            base_legal=ext.legal_basis_isencao_concursos,
            resumo=(
                f"Renda per capita ({format_brl(renda_pc)}) <= 1/2 SM, mas requer CadÚnico "
                "inscrito e atualizado para solicitar isenção via NIS."
            ),
            detalhes={
                "elegivel_por_cadunico": False,
                "doadores_medula_indices": [],
                "renda_per_capita": str(renda_pc),
            },
            pendencias=pendencias,
            proximos_passos=[
                "Realizar ou atualizar inscrição no CadÚnico no CRAS antes da inscrição."
            ],
        )

    return ProgramResult(
        programa_id="isencao_concursos_enem",
        nome="Isenção de Taxa em Concursos Federais e ENEM",
        status=EligibilityStatus.INELIGIBLE,
        base_legal=ext.legal_basis_isencao_concursos,
        resumo=(
            f"Renda per capita ({format_brl(renda_pc)}) supera 1/2 SM "
            f"({format_brl(ext.isencao_concursos_limite_per_capita)}) "
            "e não há doador de medula óssea."
        ),
        detalhes={
            "elegivel_por_cadunico": False,
            "doadores_medula_indices": [],
            "renda_per_capita": str(renda_pc),
        },
        pendencias=[],
        proximos_passos=[],
    )
