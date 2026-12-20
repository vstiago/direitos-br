"""Regras do Programa Pé-de-Meia (Regular e EJA — Lei 14.818/2024 + Portaria MEC 169/2026)."""

from __future__ import annotations

from decimal import Decimal

from direitos_br.models import EligibilityStatus, HouseholdProfile, ProgramResult
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import (
    cadunico_is_current,
    format_brl,
    household_cadunico_income,
    per_capita_display,
    quantize_brl,
    within_per_capita_limit,
)


def evaluate_pe_de_meia(
    profile: HouseholdProfile,
    params: StatutoryParams,
) -> ProgramResult:
    """Avalia elegibilidade e incentivos anuais do Pé-de-Meia por estudante."""
    pdm = params.pe_de_meia
    total_membros = len(profile.membros)
    renda_total = household_cadunico_income(profile, params)
    renda_pc = per_capita_display(renda_total, total_membros)
    ate_meio_sm = within_per_capita_limit(
        renda_total, total_membros, pdm.limite_per_capita_cadunico
    )
    cad_atualizado = cadunico_is_current(profile, max_months=24)

    pendencias: list[str] = []
    if not profile.cadunico_inscrito:
        pendencias.append("Família precisa estar inscrita no CadÚnico.")
    elif profile.cadunico_meses_desde_atualizacao > 24:
        pendencias.append(
            f"CadÚnico desatualizado há {profile.cadunico_meses_desde_atualizacao} meses."
        )
    if profile.cadunico_em_averiguacao:
        pendencias.append("CadÚnico em averiguação cadastral.")

    estudantes_detalhes: list[dict[str, str | int | bool]] = []
    total_anual = Decimal("0.00")
    elegiveis_count = 0

    for idx, member in enumerate(profile.membros):
        if not member.estudante_ensino_medio_publico:
            continue

        modalidade = (
            "regular"
            if member.modalidade_ensino_medio == "nenhuma"
            else member.modalidade_ensino_medio
        )
        idade_ok = (
            (pdm.regular_idade_min <= member.idade <= pdm.regular_idade_max)
            if modalidade == "regular"
            else (pdm.eja_idade_min <= member.idade <= pdm.eja_idade_max)
        )
        if not idade_ok:
            continue
        if not member.cpf_regular:
            pendencias.append(f"Estudante (membro {idx}) precisa regularizar o CPF.")
            continue

        if modalidade == "regular":
            matricula = pdm.regular_matricula
            frequencia = (
                pdm.regular_frequencia_parcela * Decimal(pdm.regular_frequencia_parcelas_ano)
                if member.frequencia_escolar_adequada
                else Decimal("0.00")
            )
            conclusao = pdm.regular_conclusao
            enem = pdm.regular_enem if member.ano_ensino_medio == 3 else Decimal("0.00")
        else:
            matricula = pdm.eja_matricula
            frequencia = (
                pdm.eja_frequencia_parcela * Decimal(pdm.eja_frequencia_parcelas_semestre)
                if member.frequencia_escolar_adequada
                else Decimal("0.00")
            )
            conclusao = pdm.eja_conclusao
            enem = pdm.eja_enem if member.ano_ensino_medio == 3 else Decimal("0.00")

        subtotal = quantize_brl(matricula + frequencia + conclusao + enem)
        total_anual = quantize_brl(total_anual + subtotal)
        elegiveis_count += 1
        estudantes_detalhes.append(
            {
                "membro_indice": idx,
                "modalidade": modalidade,
                "idade": member.idade,
                "matricula": str(matricula),
                "frequencia_anual_ou_semestral": str(quantize_brl(frequencia)),
                "conclusao": str(conclusao),
                "enem": str(enem),
                "total_estimado": str(subtotal),
            }
        )

    if elegiveis_count == 0 or not ate_meio_sm:
        motivo = (
            f"Renda per capita ({format_brl(renda_pc)}) supera 1/2 SM "
            f"({format_brl(pdm.limite_per_capita_cadunico)})."
            if not ate_meio_sm
            else "Nenhum estudante do ensino médio público na faixa etária elegível "
            "(Regular 14-24 / EJA 19-24) com CPF regular."
        )
        return ProgramResult(
            programa_id="pe_de_meia",
            nome="Pé-de-Meia",
            status=EligibilityStatus.INELIGIBLE,
            valor_mensal_estimado=Decimal("0.00"),
            valor_anual_estimado=Decimal("0.00"),
            base_legal=pdm.legal_basis,
            resumo=motivo,
            detalhes={"estudantes": estudantes_detalhes},
            pendencias=pendencias,
            proximos_passos=[],
        )

    status = (
        EligibilityStatus.ELIGIBLE
        if cad_atualizado
        else EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
    )
    valor_mensal_medio = quantize_brl(total_anual / Decimal(12))
    resumo = (
        f"{elegiveis_count} estudante(s) elegível(is) ao Pé-de-Meia, totalizando até "
        f"{format_brl(total_anual)} no ciclo (matrícula + frequência + conclusão/ENEM)."
    )
    passos = [
        "Conferir situação de pagamento no aplicativo Jornada do Estudante (MEC) e conta "
        "Caixa Tem; garantir frequência >= 80% e participação no ENEM no 3º ano.",
    ]
    if params.meta.version >= "2026-10":
        passos.append(
            "Janelas oficiais de pagamento (Portaria MEC nº 169/2026): 9ª parcela frequência "
            "em 21-28/12/2026; 10ª parcela em 25/01-01/02/2027; Conclusão R$ 1.000 + ENEM "
            "R$ 200 em 22/02-01/03/2027 (saque dos R$ 1.000 somente após concluir o 3º ano)."
        )
    if status == EligibilityStatus.ELIGIBLE_PENDING_CADUNICO:
        passos.insert(0, "Inscrever ou atualizar o CadÚnico no CRAS com o CPF do(a) estudante.")

    return ProgramResult(
        programa_id="pe_de_meia",
        nome="Pé-de-Meia",
        status=status,
        valor_mensal_estimado=valor_mensal_medio,
        valor_anual_estimado=total_anual,
        base_legal=pdm.legal_basis,
        resumo=resumo,
        detalhes={"estudantes": estudantes_detalhes, "renda_per_capita": str(renda_pc)},
        pendencias=pendencias,
        proximos_passos=passos,
    )
