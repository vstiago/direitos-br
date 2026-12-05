"""Auditoria de renda em trilha dupla para BPC/LOAS e elegibilidade ao Auxílio-Inclusão."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from direitos_br.models import (
    BpcAndInclusaoResult,
    BpcAuditTrack,
    BpcMemberAudit,
    EligibilityStatus,
    HouseholdProfile,
    PersonProfile,
    ProgramResult,
)
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import (
    cadunico_is_current,
    format_brl,
    per_capita_display,
    quantize_brl,
    within_per_capita_limit,
)


def _audit_tracks_for_member(
    candidate_index: int,
    candidate: PersonProfile,
    profile: HouseholdProfile,
    params: StatutoryParams,
) -> tuple[BpcAuditTrack, BpcAuditTrack]:
    bpc = params.bpc_loas
    total_membros = len(profile.membros)
    limite_pc = bpc.limite_per_capita_administrativo

    base_total = Decimal("0.00")
    incluidos_base: list[str] = []
    excluidos_base: list[str] = []

    for idx, member in enumerate(profile.membros):
        if member.renda_mensal > Decimal("0.00"):
            base_total += member.renda_mensal
            incluidos_base.append(
                f"Membro {idx} (idade {member.idade}): renda mensal "
                f"{format_brl(member.renda_mensal)}"
            )
        if member.renda_aprendiz_ou_estagio > Decimal("0.00"):
            excluidos_base.append(
                f"Membro {idx}: renda de aprendiz/estágio "
                f"{format_brl(member.renda_aprendiz_ou_estagio)} "
                "excluída (Lei 8.742/1993, art. 20, §9º)."
            )
        if member.recebe_auxilio_inclusao:
            excluidos_base.append(
                f"Membro {idx}: Auxílio-Inclusão excluído do cálculo familiar "
                "(Lei 8.742/1993, art. 26-A / Lei 14.176/2021)."
            )
        if member.recebe_bpc and idx != candidate_index:
            if member.idade >= bpc.idade_minima_idoso or member.pcd:
                excluidos_base.append(
                    f"Membro {idx}: outro BPC de idoso/PcD excluído "
                    "(Lei 8.742/1993, art. 20, §14º)."
                )
            else:
                base_total += bpc.valor_mensal
                incluidos_base.append(f"Membro {idx}: BPC {format_brl(bpc.valor_mensal)}")
        if member.recebe_aposentadoria_ate_1sm:
            apos_val = (
                member.valor_aposentadoria_ate_1sm
                if member.valor_aposentadoria_ate_1sm is not None
                else params.salario_minimo.valor
            )
            if (
                idx != candidate_index
                and apos_val <= params.salario_minimo.valor
                and (member.idade >= bpc.idade_minima_idoso or member.pcd)
            ):
                excluidos_base.append(
                    f"Membro {idx}: benefício previdenciário de até 1 SM ({format_brl(apos_val)}) "
                    "excluído (Lei 8.742/1993, art. 20, §14º)."
                )
            elif idx != candidate_index:
                base_total += apos_val
                incluidos_base.append(f"Membro {idx}: aposentadoria/pensão {format_brl(apos_val)}")

    # Trilha 1: Administrativa INSS (inclui Bolsa Família pelo Decreto 12.534/2025)
    admin_incluidos = list(incluidos_base)
    admin_excluidos = list(excluidos_base)
    admin_total = base_total
    if profile.bolsa_familia_valor_atual > Decimal("0.00"):
        admin_total += profile.bolsa_familia_valor_atual
        admin_incluidos.append(
            f"Bolsa Família ({format_brl(profile.bolsa_familia_valor_atual)}) computado na via "
            "administrativa (Decreto nº 12.534/2025)."
        )
    if profile.despesas_medicas_continuas_nao_supridas > Decimal("0.00"):
        admin_excluidos.append(
            f"Despesas médicas contínuas "
            f"({format_brl(profile.despesas_medicas_continuas_nao_supridas)}) "
            "não são deduzidas na análise administrativa padrão do INSS."
        )

    admin_ok = within_per_capita_limit(admin_total, total_membros, limite_pc)
    admin_pc = per_capita_display(admin_total, total_membros)
    admin_track = BpcAuditTrack(
        elegivel=admin_ok,
        renda_considerada=quantize_brl(admin_total),
        renda_per_capita=admin_pc,
        limite_per_capita=limite_pc,
        itens_incluidos=admin_incluidos,
        itens_excluidos=admin_excluidos,
        observacao=(
            f"Critério administrativo INSS (<= 1/4 SM = {format_brl(limite_pc)}/capita) "
            f"{'atendido' if admin_ok else 'não atendido'} com per capita de "
            f"{format_brl(admin_pc)}."
        ),
    )

    # Trilha 2: Judicial (exclui Bolsa Família e deduz despesas médicas contínuas não supridas)
    judicial_incluidos = list(incluidos_base)
    judicial_excluidos = list(excluidos_base)
    judicial_total = base_total

    if profile.bolsa_familia_valor_atual > Decimal("0.00"):
        judicial_excluidos.append(
            f"Bolsa Família ({format_brl(profile.bolsa_familia_valor_atual)}) excluído na via "
            "judicial (entendimento consolidado TNU/STF de proteção ao mínimo existencial)."
        )
    if profile.despesas_medicas_continuas_nao_supridas > Decimal("0.00"):
        judicial_total = max(
            Decimal("0.00"),
            judicial_total - profile.despesas_medicas_continuas_nao_supridas,
        )
        judicial_excluidos.append(
            f"Dedução de despesas médicas contínuas não supridas pelo SUS: "
            f"-{format_brl(profile.despesas_medicas_continuas_nao_supridas)} "
            "(STF Tema 27 / STJ Tema 185)."
        )

    judicial_ok = within_per_capita_limit(judicial_total, total_membros, limite_pc)
    judicial_pc = per_capita_display(judicial_total, total_membros)
    judicial_track = BpcAuditTrack(
        elegivel=judicial_ok,
        renda_considerada=quantize_brl(judicial_total),
        renda_per_capita=judicial_pc,
        limite_per_capita=limite_pc,
        itens_incluidos=judicial_incluidos,
        itens_excluidos=judicial_excluidos,
        observacao=(
            f"Critério judicial (<= 1/4 SM com deduções e exclusão do Bolsa Família) "
            f"{'atendido' if judicial_ok else 'não atendido'} com per capita de "
            f"{format_brl(judicial_pc)}."
        ),
    )
    return admin_track, judicial_track


def evaluate_bpc_loas(
    profile: HouseholdProfile,
    params: StatutoryParams,
) -> BpcAndInclusaoResult:
    """Executa auditoria de trilha dupla para BPC/LOAS e avalia Auxílio-Inclusão."""
    bpc = params.bpc_loas
    valor_anual_bpc = quantize_brl(bpc.valor_mensal * Decimal(bpc.parcelas_anuais))
    cad_atualizado = cadunico_is_current(profile, bpc.cadunico_max_meses_atualizacao)

    pendencias_cad: list[str] = []
    if not profile.cadunico_inscrito:
        pendencias_cad.append("CadÚnico obrigatório para requerimento e manutenção do BPC/LOAS.")
    elif profile.cadunico_meses_desde_atualizacao > bpc.cadunico_max_meses_atualizacao:
        pendencias_cad.append(
            f"CadÚnico desatualizado há {profile.cadunico_meses_desde_atualizacao} meses "
            f"(máximo: {bpc.cadunico_max_meses_atualizacao} meses)."
        )
    if profile.cadunico_em_averiguacao:
        pendencias_cad.append("CadÚnico em averiguação cadastral.")
    if not profile.cpf_responsavel_regular:
        pendencias_cad.append("CPF da pessoa responsável familiar irregular na Receita Federal.")

    auditorias: list[BpcMemberAudit] = []
    elegiveis_admin = 0
    elegiveis_pendentes = 0
    elegiveis_judiciais = 0
    ja_recebendo_bpc = 0
    elegiveis_inclusao = 0

    for idx, member in enumerate(profile.membros):
        is_idoso = member.idade >= bpc.idade_minima_idoso
        criterio: Literal["idoso_65_mais", "pcd", "nao_enquadrado"]
        if is_idoso:
            criterio = "idoso_65_mais"
        elif member.pcd:
            criterio = "pcd"
        else:
            criterio = "nao_enquadrado"

        admin_track, judicial_track = _audit_tracks_for_member(idx, member, profile, params)

        elegivel_inclusao = False
        valor_inclusao: Decimal | None = None
        motivo_inclusao = ""
        if member.recebe_auxilio_inclusao:
            motivo_inclusao = "Já recebe Auxílio-Inclusão."
        elif (
            member.pcd and member.recebe_bpc and member.proposta_emprego_formal_salario is not None
        ):
            salario = member.proposta_emprego_formal_salario
            if Decimal("0.00") < salario <= bpc.auxilio_inclusao_limite_remuneracao:
                elegivel_inclusao = True
                valor_inclusao = bpc.auxilio_inclusao_valor
                elegiveis_inclusao += 1
                motivo_inclusao = (
                    f"Titular de BPC PcD com salário formal proposto de {format_brl(salario)} "
                    f"(<= 2 SM = {format_brl(bpc.auxilio_inclusao_limite_remuneracao)})."
                )
            elif salario > bpc.auxilio_inclusao_limite_remuneracao:
                motivo_inclusao = (
                    f"Salário proposto ({format_brl(salario)}) excede o teto de 2 SM "
                    f"({format_brl(bpc.auxilio_inclusao_limite_remuneracao)}) do Auxílio-Inclusão."
                )

        if criterio == "nao_enquadrado":
            continue

        member_status: EligibilityStatus
        valor_m: Decimal | None = None
        valor_a: Decimal | None = None

        if member.recebe_bpc:
            member_status = EligibilityStatus.ALREADY_RECEIVING
            valor_m = bpc.valor_mensal
            valor_a = valor_anual_bpc
            ja_recebendo_bpc += 1
        elif member.recebe_aposentadoria_ate_1sm or member.recebe_auxilio_inclusao:
            member_status = EligibilityStatus.INELIGIBLE
        elif admin_track.elegivel:
            valor_m = bpc.valor_mensal
            valor_a = valor_anual_bpc
            if pendencias_cad or not member.cpf_regular or not cad_atualizado:
                member_status = EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
                elegiveis_pendentes += 1
            else:
                member_status = EligibilityStatus.ELIGIBLE
                elegiveis_admin += 1
        elif judicial_track.elegivel:
            member_status = EligibilityStatus.POTENTIALLY_ELIGIBLE_JUDICIAL
            valor_m = bpc.valor_mensal
            valor_a = valor_anual_bpc
            elegiveis_judiciais += 1
        else:
            member_status = EligibilityStatus.INELIGIBLE

        auditorias.append(
            BpcMemberAudit(
                membro_indice=idx,
                idade=member.idade,
                pcd=member.pcd,
                criterio_enquadramento=criterio,
                status=member_status,
                trilha_administrativa=admin_track,
                trilha_judicial=judicial_track,
                valor_mensal_bpc=valor_m,
                valor_anual_bpc=valor_a,
                elegivel_auxilio_inclusao=elegivel_inclusao,
                valor_mensal_auxilio_inclusao=valor_inclusao,
                motivo_auxilio_inclusao=motivo_inclusao,
            )
        )

    bpc_pendencias = list(pendencias_cad)
    for idx, member in enumerate(profile.membros):
        if (member.idade >= bpc.idade_minima_idoso or member.pcd) and not member.cpf_regular:
            bpc_pendencias.append(f"Membro {idx} com CPF irregular na Receita Federal.")

    bpc_passos: list[str] = []
    if elegiveis_admin > 0:
        bpc_status = EligibilityStatus.ELIGIBLE
        bpc_valor_m = quantize_brl(bpc.valor_mensal * Decimal(elegiveis_admin))
        bpc_valor_a = quantize_brl(valor_anual_bpc * Decimal(elegiveis_admin))
        bpc_resumo = (
            f"{elegiveis_admin} membro(s) elegível(is) pela via administrativa do INSS "
            f"({format_brl(bpc.valor_mensal)}/mês por beneficiário, 12 parcelas/ano — sem 13º)."
        )
        bpc_passos.append(
            "Requerer pelo Meu INSS ou telefone 135 após garantir CadÚnico atualizado e biometria."
        )
    elif elegiveis_pendentes > 0:
        bpc_status = EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
        bpc_valor_m = quantize_brl(bpc.valor_mensal * Decimal(elegiveis_pendentes))
        bpc_valor_a = quantize_brl(valor_anual_bpc * Decimal(elegiveis_pendentes))
        bpc_resumo = (
            f"{elegiveis_pendentes} membro(s) cumprem critério de renda no INSS, mas dependem "
            "de regularização no CadÚnico/CPF."
        )
        bpc_passos.append("Atualizar o CadÚnico no CRAS antes de protocolar o pedido no Meu INSS.")
    elif elegiveis_judiciais > 0:
        bpc_status = EligibilityStatus.POTENTIALLY_ELIGIBLE_JUDICIAL
        bpc_valor_m = quantize_brl(bpc.valor_mensal * Decimal(elegiveis_judiciais))
        bpc_valor_a = quantize_brl(valor_anual_bpc * Decimal(elegiveis_judiciais))
        bpc_resumo = (
            f"{elegiveis_judiciais} membro(s) potencialmente elegível(is) pela via judicial "
            "(exclusão do Bolsa Família e/ou dedução de despesas médicas contínuas não supridas)."
        )
        bpc_passos.append(
            "Protocolar requerimento no INSS para obter negativa formal e buscar a Defensoria "
            "Pública da União (DPU) ou Juizado Especial Federal com laudos e recibos médicos."
        )
    elif ja_recebendo_bpc > 0:
        bpc_status = EligibilityStatus.ALREADY_RECEIVING
        bpc_valor_m = quantize_brl(bpc.valor_mensal * Decimal(ja_recebendo_bpc))
        bpc_valor_a = quantize_brl(valor_anual_bpc * Decimal(ja_recebendo_bpc))
        bpc_resumo = (
            f"{ja_recebendo_bpc} membro(s) já recebem BPC/LOAS ({format_brl(bpc_valor_m)}/mês)."
        )
        bpc_passos.append("Manter CadÚnico atualizado a cada 24 meses para evitar bloqueio.")
    else:
        bpc_status = EligibilityStatus.INELIGIBLE
        bpc_valor_m = Decimal("0.00")
        bpc_valor_a = Decimal("0.00")
        if auditorias:
            bpc_resumo = (
                "Há membro(s) idoso(s)/PcD, mas sem enquadramento de renda nas trilhas "
                "administrativa e judicial (ou já recebe benefício previdenciário inacumulável)."
            )
        else:
            bpc_resumo = "Nenhum membro com 65+ anos ou pessoa com deficiência informado no grupo."

    bpc_programa = ProgramResult(
        programa_id="bpc_loas",
        nome="BPC / LOAS",
        status=bpc_status,
        valor_mensal_estimado=bpc_valor_m,
        valor_anual_estimado=bpc_valor_a,
        base_legal=bpc.legal_basis,
        resumo=bpc_resumo,
        detalhes={
            "valor_unitario_mensal": str(bpc.valor_mensal),
            "parcelas_anuais": bpc.parcelas_anuais,
            "limite_per_capita": str(bpc.limite_per_capita_administrativo),
            "elegiveis_administrativo": elegiveis_admin,
            "elegiveis_pendentes_cadunico": elegiveis_pendentes,
            "potencial_judicial": elegiveis_judiciais,
            "ja_recebendo": ja_recebendo_bpc,
        },
        pendencias=bpc_pendencias,
        proximos_passos=bpc_passos,
    )

    ja_inclusao = sum(1 for m in profile.membros if m.recebe_auxilio_inclusao)
    if elegiveis_inclusao > 0:
        inc_status = EligibilityStatus.ELIGIBLE
        inc_valor_m = quantize_brl(bpc.auxilio_inclusao_valor * Decimal(elegiveis_inclusao))
        inc_valor_a = quantize_brl(inc_valor_m * Decimal(12))
        inc_resumo = (
            f"{elegiveis_inclusao} titular(es) de BPC PcD elegível(is) ao Auxílio-Inclusão de "
            f"{format_brl(bpc.auxilio_inclusao_valor)}/mês ao ingressar em emprego formal até 2 SM."
        )
        inc_passos = [
            "Solicitar Auxílio-Inclusão no Meu INSS ou Central 135 ao iniciar contrato formal "
            "(o BPC fica suspenso e pode ser reativado sem nova perícia se o emprego terminar)."
        ]
    elif ja_inclusao > 0:
        inc_status = EligibilityStatus.ALREADY_RECEIVING
        inc_valor_m = quantize_brl(bpc.auxilio_inclusao_valor * Decimal(ja_inclusao))
        inc_valor_a = quantize_brl(inc_valor_m * Decimal(12))
        inc_resumo = (
            f"{ja_inclusao} membro(s) já recebem Auxílio-Inclusão ({format_brl(inc_valor_m)}/mês)."
        )
        inc_passos = ["Manter remuneração formal dentro do limite de 2 SM e CadÚnico atualizado."]
    else:
        inc_status = EligibilityStatus.INELIGIBLE
        inc_valor_m = Decimal("0.00")
        inc_valor_a = Decimal("0.00")
        inc_resumo = (
            "Aplicável a pessoa com deficiência que já recebe BPC e inicia atividade "
            f"remunerada com salário de até "
            f"{format_brl(bpc.auxilio_inclusao_limite_remuneracao)} (2 SM)."
        )
        inc_passos = []

    auxilio_inclusao_programa = ProgramResult(
        programa_id="auxilio_inclusao",
        nome="Auxílio-Inclusão",
        status=inc_status,
        valor_mensal_estimado=inc_valor_m,
        valor_anual_estimado=inc_valor_a,
        base_legal="Lei nº 14.176/2021; Lei nº 8.742/1993, art. 26-A",
        resumo=inc_resumo,
        detalhes={
            "valor_unitario_mensal": str(bpc.auxilio_inclusao_valor),
            "limite_remuneracao_formal": str(bpc.auxilio_inclusao_limite_remuneracao),
            "elegiveis": elegiveis_inclusao,
        },
        pendencias=[],
        proximos_passos=inc_passos,
    )

    return BpcAndInclusaoResult(
        versao_parametros=params.meta.version,
        bpc_programa=bpc_programa,
        auxilio_inclusao_programa=auxilio_inclusao_programa,
        auditorias_membros=auditorias,
    )
