"""Regras determinísticas de Educação Superior.

Cobre ProUni, FIES / FIES Social e Pé-de-Meia Licenciaturas.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from direitos_br.models import (
    EligibilityStatus,
    PeDeMeiaLicenciaturasInput,
    PeDeMeiaLicenciaturasResult,
    ProuniFiesInput,
    ProuniFiesResult,
)
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl, quantize_brl

ZERO = Decimal("0.00")


def evaluate_prouni_fies(
    inp: ProuniFiesInput,
    params: StatutoryParams,
    reference_date: date | None = None,
) -> ProuniFiesResult:
    """Avalia simultaneamente elegibilidade ao ProUni (100%/50%) e FIES / FIES Social."""
    ref_date = reference_date if reference_date is not None else date.today()
    ed = params.educacao_superior
    membros_dec = Decimal(inp.numero_membros_familia)
    renda_total = quantize_brl(inp.renda_familiar_bruta_mensal)
    renda_pc = quantize_brl(renda_total / membros_dec)
    alerts: list[str] = []

    if params.meta.provisional:
        alerts.append(
            "Tabela normativa provisória para o exercício: tetos vinculados ao salário mínimo "
            "e editais MEC/CAPES de 2027 aguardam publicação oficial."
        )

    # --- ProUni ---
    prouni_motivos: list[str] = []
    is_prof = inp.perfil_escolar_prouni == "professor_rede_publica"
    if inp.participou_como_treineiro:
        prouni_motivos.append(
            "Notas obtidas como treineiro no ENEM não podem ser utilizadas no ProUni."
        )
    if not (ed.prouni_ano_enem_min <= inp.ano_enem <= ed.prouni_ano_enem_max):
        prouni_motivos.append(
            f"ProUni aceita apenas uma das duas últimas edições do ENEM "
            f"({ed.prouni_ano_enem_min} ou {ed.prouni_ano_enem_max} nesta vigência)."
        )
    if inp.media_enem < ed.prouni_nota_minima_enem:
        prouni_motivos.append(
            f"Média no ENEM ({quantize_brl(inp.media_enem)}) inferior ao mínimo de "
            f"{ed.prouni_nota_minima_enem} pontos."
        )
    if inp.nota_redacao <= ZERO:
        prouni_motivos.append("Nota da redação no ENEM precisa ser superior a zero.")

    if is_prof:
        if not inp.curso_licenciatura_ou_pedagogia:
            prouni_motivos.append(
                "Professor da rede pública sem comprovação de renda só concorre pelo ProUni "
                "em cursos de licenciatura ou Pedagogia."
            )
    elif inp.possui_diploma_superior:
        prouni_motivos.append(
            "ProUni exige não possuir diploma de curso superior concluído (exceto "
            "professores da rede pública em licenciatura/Pedagogia)."
        )

    prouni_dispensa_renda = is_prof
    prouni_bolsa_tipo: Literal["integral_100", "parcial_50", "nao_elegivel"] = "nao_elegivel"
    prouni_bolsa_pct = 0

    if is_prof:
        if not prouni_motivos:
            prouni_status = EligibilityStatus.ELIGIBLE
            prouni_bolsa_tipo = "integral_100"
            prouni_bolsa_pct = 100
        else:
            prouni_status = EligibilityStatus.INELIGIBLE
    else:
        if renda_total <= ed.prouni_limite_integral_per_capita * membros_dec:
            candidate_tipo: Literal["integral_100", "parcial_50"] = "integral_100"
            candidate_pct = 100
        elif renda_total <= ed.prouni_limite_parcial_per_capita * membros_dec:
            candidate_tipo = "parcial_50"
            candidate_pct = 50
        else:
            candidate_tipo = "parcial_50"
            candidate_pct = 0
            prouni_motivos.append(
                f"Renda familiar per capita ({format_brl(renda_pc)}) superior ao teto de "
                f"3 salários mínimos ({format_brl(ed.prouni_limite_parcial_per_capita)}) "
                "para o ProUni."
            )

        if not prouni_motivos:
            prouni_status = EligibilityStatus.ELIGIBLE
            prouni_bolsa_tipo = candidate_tipo
            prouni_bolsa_pct = candidate_pct
        else:
            prouni_status = EligibilityStatus.INELIGIBLE

    if (
        prouni_status == EligibilityStatus.ELIGIBLE
        and inp.perfil_escolar_prouni == "particular_sem_bolsa"
    ):
        alerts.append(
            "Candidato egresso de escola particular sem bolsa concorre apenas após esgotadas "
            "as vagas prioritárias de rede pública, bolsistas e PcD (Lei nº 14.350/2022)."
        )

    # --- FIES / FIES Social ---
    fies_motivos: list[str] = []
    if inp.participou_como_treineiro:
        fies_motivos.append("Participação apenas como treineiro não é aceita no FIES.")
    if inp.ano_enem < ed.fies_ano_enem_minimo:
        fies_motivos.append(f"FIES exige edição do ENEM a partir de {ed.fies_ano_enem_minimo}.")
    if inp.media_enem < ed.fies_nota_minima_enem:
        fies_motivos.append(
            f"Média no ENEM ({quantize_brl(inp.media_enem)}) inferior ao mínimo de "
            f"{ed.fies_nota_minima_enem} pontos."
        )
    if inp.nota_redacao <= ZERO:
        fies_motivos.append("Nota da redação no ENEM precisa ser superior a zero.")
    if inp.possui_contrato_fies_em_aberto:
        fies_motivos.append(
            "Candidato com contrato FIES ativo/em aberto precisa quitar ou encerrar o "
            "financiamento anterior."
        )
    if renda_total > ed.fies_limite_per_capita * membros_dec:
        fies_motivos.append(
            f"Renda familiar per capita ({format_brl(renda_pc)}) superior ao teto de "
            f"3 salários mínimos ({format_brl(ed.fies_limite_per_capita)}) do FIES."
        )

    fies_modalidade: Literal["fies_social", "fies_regular", "nao_elegivel"] = "nao_elegivel"
    fies_ate_100 = False
    fies_dispensa_cpsa = False

    if fies_motivos:
        fies_status = EligibilityStatus.INELIGIBLE
    else:
        is_social_income = renda_total <= ed.fies_social_limite_per_capita * membros_dec
        if is_social_income:
            if inp.cadunico_ativo:
                fies_status = EligibilityStatus.ELIGIBLE
                fies_modalidade = "fies_social"
                fies_ate_100 = True
                fies_dispensa_cpsa = True
            elif renda_total < ed.fies_renda_familiar_minima_regular:
                fies_status = EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
                fies_modalidade = "fies_social"
                fies_ate_100 = True
                fies_dispensa_cpsa = True
                alerts.append(
                    "Renda familiar bruta total abaixo de 1 salário mínimo requer inscrição ativa "
                    "no CadÚnico para liberar o FIES Social (dispensa de renda mínima e "
                    "comprovação na CPSA)."
                )
            else:
                fies_status = EligibilityStatus.ELIGIBLE
                fies_modalidade = "fies_regular"
                alerts.append(
                    "Com inscrição ativa no CadÚnico no CRAS, esta renda per capita (<= 0,5 SM) "
                    "enquadra no FIES Social com reserva de vagas (50%), até 100% de "
                    "financiamento e dispensa de comprovação de renda na CPSA."
                )
        elif renda_total < ed.fies_renda_familiar_minima_regular:
            fies_motivos.append(
                f"FIES regular exige renda familiar mensal bruta mínima de 1 salário mínimo "
                f"({format_brl(ed.fies_renda_familiar_minima_regular)})."
            )
            fies_status = EligibilityStatus.INELIGIBLE
        else:
            fies_status = EligibilityStatus.ELIGIBLE
            fies_modalidade = "fies_regular"

    if inp.possui_diploma_superior and fies_status in (
        EligibilityStatus.ELIGIBLE,
        EligibilityStatus.ELIGIBLE_PENDING_CADUNICO,
    ):
        alerts.append(
            "Candidato com curso superior concluído só pode obter FIES se não tiver sido "
            "beneficiado anteriormente pelo financiamento (ou se já quitou integralmente)."
        )

    pode_combinar = prouni_bolsa_tipo == "parcial_50" and fies_status == EligibilityStatus.ELIGIBLE
    elegivel_pdm_lic = (
        inp.curso_licenciatura_ou_pedagogia
        and not inp.participou_como_treineiro
        and inp.media_enem >= ed.pe_de_meia_lic_nota_minima_enem
        and inp.nota_redacao > ZERO
    )

    if pode_combinar:
        alerts.append(
            "É possível combinar bolsa parcial de 50% do ProUni com financiamento pelo FIES "
            "para os outros 50% na mesma instituição participante."
        )
    if elegivel_pdm_lic:
        alerts.append(
            f"Nota ENEM >= {ed.pe_de_meia_lic_nota_minima_enem} em licenciatura: verifique "
            "também o Pé-de-Meia Licenciaturas (R$ 1.050,00/mês pela CAPES via "
            "Sisu/ProUni/FIES presencial)."
        )

    proximos_passos: list[str] = []
    if prouni_status == EligibilityStatus.ELIGIBLE:
        proximos_passos.append(
            f"Inscrever-se no Portal Acesso Único (ProUni) para bolsa de {prouni_bolsa_pct}% "
            "dentro do cronograma semestral do MEC."
        )
    if fies_status == EligibilityStatus.ELIGIBLE:
        if fies_modalidade == "fies_social":
            proximos_passos.append(
                "Inscrever-se no Portal Acesso Único na modalidade FIES Social (até 100% "
                "dos encargos financiados, sem comprovação de renda na CPSA)."
            )
        else:
            proximos_passos.append(
                "Inscrever-se no FIES pelo Portal Acesso Único e preparar comprovantes de renda "
                "familiar para validação na CPSA da faculdade."
            )
    elif fies_status == EligibilityStatus.ELIGIBLE_PENDING_CADUNICO:
        proximos_passos.append(
            "Atualizar ou realizar inscrição no CadÚnico junto ao CRAS antes do edital para "
            "liberar o FIES Social com até 100% de financiamento."
        )

    if not proximos_passos:
        proximos_passos.append(
            "Conferir os requisitos pendentes de nota do ENEM ou faixa de renda para o próximo "
            "edital semestral do MEC."
        )

    audit_trail = [
        f"Renda familiar bruta: {format_brl(renda_total)} ÷ {inp.numero_membros_familia} "
        f"membro(s) = {format_brl(renda_pc)} per capita.",
        f"ProUni: status={prouni_status.value}, bolsa={prouni_bolsa_tipo} ({prouni_bolsa_pct}%), "
        f"ENEM {inp.ano_enem} (média {quantize_brl(inp.media_enem)}, "
        f"redação {quantize_brl(inp.nota_redacao)}).",
        f"FIES: status={fies_status.value}, modalidade={fies_modalidade}, "
        f"ate_100={fies_ate_100}, dispensa_cpsa={fies_dispensa_cpsa}.",
    ]

    return ProuniFiesResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=ref_date,
        renda_per_capita=renda_pc,
        prouni_status=prouni_status,
        prouni_bolsa_tipo=prouni_bolsa_tipo,
        prouni_bolsa_percentual=prouni_bolsa_pct,
        prouni_dispensa_renda_professor=prouni_dispensa_renda,
        prouni_motivos=prouni_motivos,
        fies_status=fies_status,
        fies_modalidade=fies_modalidade,
        fies_financiamento_ate_100=fies_ate_100,
        fies_dispensa_comprovacao_cpsa=fies_dispensa_cpsa,
        fies_motivos=fies_motivos,
        pode_combinar_prouni_parcial_com_fies=pode_combinar,
        elegivel_pe_de_meia_licenciaturas_indicativo=elegivel_pdm_lic,
        proximos_passos=proximos_passos,
        alerts=alerts,
        legal_basis=[ed.legal_basis_prouni, ed.legal_basis_fies],
        audit_trail=audit_trail,
    )


def evaluate_pe_de_meia_licenciaturas(
    inp: PeDeMeiaLicenciaturasInput,
    params: StatutoryParams,
    reference_date: date | None = None,
) -> PeDeMeiaLicenciaturasResult:
    """Simula elegibilidade e valores acumulados do Pé-de-Meia Licenciaturas (CAPES)."""
    ref_date = reference_date if reference_date is not None else date.today()
    ed = params.educacao_superior
    motivos: list[str] = []
    alerts: list[str] = []

    if params.meta.provisional:
        alerts.append(
            "Tabela normativa provisória para o exercício: aguarda publicação do Edital CAPES 2027."
        )

    if inp.participou_como_treineiro:
        motivos.append(
            "Notas obtidas como treineiro no ENEM não são aceitas no Pé-de-Meia Licenciaturas."
        )
    if inp.forma_ingresso not in ("sisu", "prouni", "fies"):
        motivos.append("Ingresso precisa ocorrer via Sisu, ProUni ou FIES em edital aderente.")
    if not inp.curso_licenciatura_presencial:
        motivos.append(
            "Benefício restrito a cursos presenciais de licenciatura (EAD não elegível)."
        )
    if inp.media_enem < ed.pe_de_meia_lic_nota_minima_enem:
        motivos.append(
            f"Média no ENEM ({quantize_brl(inp.media_enem)}) inferior à nota de corte mínima de "
            f"{ed.pe_de_meia_lic_nota_minima_enem} pontos."
        )
    if inp.nota_redacao <= ZERO:
        motivos.append("Nota da redação no ENEM precisa ser superior a zero.")
    if not inp.instituicao_habilitada_mec:
        motivos.append(
            "Instituição de Ensino Superior precisa estar habilitada/aderente ao edital CAPES/MEC."
        )

    elegivel = len(motivos) == 0
    if elegivel:
        meses = min(inp.duracao_curso_meses, ed.pe_de_meia_lic_max_meses)
        bolsa_mensal = ed.pe_de_meia_lic_bolsa_mensal
        poupanca_mensal = ed.pe_de_meia_lic_poupanca_mensal
        total_mensal = ed.pe_de_meia_lic_total_mensal
        total_saque_livre = quantize_brl(bolsa_mensal * Decimal(meses))
        total_poupanca = quantize_brl(poupanca_mensal * Decimal(meses))
        total_acumulado = quantize_brl(total_mensal * Decimal(meses))
        status = EligibilityStatus.ELIGIBLE

        alerts.append("O Pé-de-Meia Licenciaturas não possui limite de renda familiar per capita.")
        alerts.append(
            f"A poupança acumulada de {format_brl(poupanca_mensal)}/mês só é liberada após "
            "conclusão do curso e ingresso como docente na rede pública de educação básica em "
            f"até {ed.pe_de_meia_lic_prazo_ingresso_docencia_anos} anos "
            "(sob pena de não saque/ressarcimento em descumprimento)."
        )
        alerts.append(
            "Seleção e pagamento dependem da adesão no cadastro na Plataforma Freire (CAPES) "
            "e da disponibilidade orçamentária do edital."
        )
        if inp.duracao_curso_meses > ed.pe_de_meia_lic_max_meses:
            alerts.append(
                f"O incentivo poupança é limitado ao máximo de {ed.pe_de_meia_lic_max_meses} "
                f"mensalidades regulares (duração informada: {inp.duracao_curso_meses} meses)."
            )
        proximos_passos = [
            "Cadastrar currículo na Plataforma Freire da CAPES após matrícula via "
            f"{inp.forma_ingresso.upper()} dentro do prazo do edital vigente.",
            "Manter desempenho acadêmico e integralização no prazo regular do curso.",
        ]
    else:
        meses = 0
        bolsa_mensal = ZERO
        poupanca_mensal = ZERO
        total_mensal = ZERO
        total_saque_livre = ZERO
        total_poupanca = ZERO
        total_acumulado = ZERO
        status = EligibilityStatus.INELIGIBLE
        proximos_passos = [
            "Verificar os critérios de ingresso federal presencial e nota mínima (>= 650) "
            "na próxima edição."
        ]

    audit_trail = [
        f"Ingresso: {inp.forma_ingresso.upper()} presencial={inp.curso_licenciatura_presencial} | "
        f"ENEM média {quantize_brl(inp.media_enem)} (mínimo {ed.pe_de_meia_lic_nota_minima_enem}).",
        f"Mensalidade considerada: {meses} mês(es) x ({format_brl(bolsa_mensal)} bolsa + "
        f"{format_brl(poupanca_mensal)} poupança = {format_brl(total_mensal)}/mês) "
        f"-> Total {format_brl(total_acumulado)}.",
    ]

    return PeDeMeiaLicenciaturasResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=ref_date,
        status=status,
        elegivel=elegivel,
        meses_beneficio_considerados=meses,
        bolsa_mensal_saque_livre=bolsa_mensal,
        poupanca_mensal_retida=poupanca_mensal,
        total_mensal=total_mensal,
        total_saque_livre_curso=total_saque_livre,
        total_poupanca_acumulada_curso=total_poupanca,
        total_acumulado_curso=total_acumulado,
        prazo_ingresso_rede_publica_anos=ed.pe_de_meia_lic_prazo_ingresso_docencia_anos,
        motivos_inelegibilidade=motivos,
        alerts=alerts,
        proximos_passos=proximos_passos,
        legal_basis=[ed.legal_basis_pe_de_meia_lic],
        audit_trail=audit_trail,
    )
