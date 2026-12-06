"""Regras determinísticas para o Programa Farmácia Popular do Brasil e Dignidade Menstrual."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from direitos_br.core.citations import (
    AVISO_LEGAL_SAUDE,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.core.money import format_brl, quantize_brl
from direitos_br.domains.saude.models import (
    FarmaciaPopularInput,
    FarmaciaPopularResult,
    SaudeStatus,
)
from direitos_br.domains.saude.params import SaudeParams
from direitos_br.models import EligibilityStatus, HouseholdProfile, ProgramResult
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import (
    cadunico_is_current,
    household_cadunico_income,
    per_capita_display,
    within_per_capita_limit,
)

_URL_PFPB = "https://www.gov.br/saude/pt-br/composicao/sectics/farmacia-popular"
_URL_PFPB_LEG = "https://www.gov.br/saude/pt-br/composicao/sectics/farmacia-popular/legislacao"
_URL_DIGNIDADE = (
    "https://www.gov.br/saude/pt-br/campanhas-da-saude/2024/programa-dignidade-menstrual"
)
_URL_MEU_SUS = "https://meususdigital.saude.gov.br/"
_URL_DECRETO_5090 = "https://www.planalto.gov.br/ccivil_03/_ato2004-2006/2004/decreto/d5090.htm"


def evaluate_farmacia_popular_household(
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


def evaluate_farmacia_popular_saude(
    inp: FarmaciaPopularInput,
    saude_params: SaudeParams,
    social_params: StatutoryParams,
    reference_date: date,
) -> FarmaciaPopularResult:
    """Avalia acesso detalhado ao Farmácia Popular (41 itens) e Dignidade Menstrual."""
    fp = saude_params.farmacia_popular
    criterios: list[str] = []
    pendencias: list[str] = []
    prazos: list[StatutoryDeadline] = []

    if inp.cpf_regular:
        criterios.append("CPF regular perante a Receita Federal.")
    else:
        pendencias.append(
            "CPF regular é obrigatório para qualquer dispensação no Farmácia Popular."
        )

    tipo = inp.tipo_solicitacao
    indicacao = inp.indicacao_clinica
    if tipo == "fralda_geriatrica":
        chave_exemplo = "incontinencia_fraldas"
    elif tipo == "dignidade_menstrual":
        chave_exemplo = "dignidade_menstrual"
    elif tipo == "diabetes_dcv_dapagliflozina":
        chave_exemplo = "diabetes_dcv"
    elif tipo == "anticoncepcional":
        chave_exemplo = "anticoncepcao"
    else:
        chave_exemplo = indicacao
    exemplos = fp.indicacoes_exemplos.get(
        chave_exemplo,
        "Consulte a RENAME municipal/estadual ou a unidade básica de saúde (UBS).",
    )

    fora_criterio = False
    validade_dias = fp.validade_receita_geral_dias
    doc_valido = False
    quantidade_orientativa = (
        f"Posologia mensal prescrita (retirada a cada {fp.intervalo_dispensacao_medicamento_dias} "
        "dias conforme limite máximo do programa)."
    )

    if tipo == "dignidade_menstrual":
        validade_dias = fp.validade_autorizacao_dignidade_dias
        doc_valido = (
            inp.possui_autorizacao_meu_sus
            and inp.dias_desde_emissao_autorizacao <= fp.validade_autorizacao_dignidade_dias
        )
        quantidade_orientativa = (
            f"Até {fp.dignidade_absorventes_por_ciclo_duplo} absorventes gratuitos por ciclo "
            f"duplo ({fp.dignidade_intervalo_renovacao_dias} dias)."
        )
        limite_estudante = quantize_brl(
            social_params.salario_minimo.valor * fp.dignidade_renda_per_capita_estudante_fracao_sm
        )
        ate_218 = inp.renda_familiar_total <= fp.dignidade_renda_per_capita_geral * Decimal(
            inp.numero_membros_familia
        )
        ate_meio_sm = inp.renda_familiar_total <= limite_estudante * Decimal(
            inp.numero_membros_familia
        )

        if not inp.pessoa_que_menstrua:
            fora_criterio = True
            pendencias.append(
                "Programa Dignidade Menstrual atende exclusivamente pessoas que menstruam."
            )
        if not (fp.dignidade_idade_min <= inp.idade <= fp.dignidade_idade_max):
            fora_criterio = True
            pendencias.append(
                f"Idade declarada ({inp.idade} anos) fora da faixa de "
                f"{fp.dignidade_idade_min} a {fp.dignidade_idade_max} anos."
            )

        if inp.situacao_rua:
            criterios.append(
                "Situação de rua informada: isenta do limite de renda para Dignidade Menstrual."
            )
        elif ate_218:
            criterios.append(
                "Renda familiar per capita compatível com extrema/baixa renda (<= "
                f"{format_brl(fp.dignidade_renda_per_capita_geral)}/pessoa)."
            )
            if not inp.cadunico_ativo:
                pendencias.append(
                    "Inscrição ativa no CadÚnico obrigatória para emissão no Meu SUS Digital."
                )
        elif inp.estudante_rede_publica and ate_meio_sm:
            criterios.append(
                f"Estudante da rede pública com renda per capita <= 1/2 SM "
                f"({format_brl(limite_estudante)}/pessoa)."
            )
            if not inp.cadunico_ativo:
                pendencias.append(
                    "Inscrição ativa no CadÚnico obrigatória para estudante da rede pública."
                )
        else:
            fora_criterio = True
            pendencias.append(
                "Renda familiar per capita excede "
                f"{format_brl(fp.dignidade_renda_per_capita_geral)} (geral) e 1/2 SM = "
                f"{format_brl(limite_estudante)} (estudante de escola pública)."
            )

        if inp.idade < 16 and fp.dignidade_dispensa_responsavel_menor_16:
            criterios.append(
                "Menores de 16 anos podem retirar os absorventes sem presença obrigatória "
                "de responsável legal."
            )

        if not inp.possui_autorizacao_meu_sus:
            pendencias.append(
                "Emitir Autorização do Programa Dignidade Menstrual no Meu SUS Digital ou em UBS."
            )
        elif inp.dias_desde_emissao_autorizacao > validade_dias:
            pendencias.append(
                f"Autorização emitida há {inp.dias_desde_emissao_autorizacao} dias excedeu "
                f"a validade de {validade_dias} dias; emitir nova autorização."
            )
        else:
            criterios.append(
                f"Autorização dentro do prazo de validade "
                f"({inp.dias_desde_emissao_autorizacao}/{validade_dias} dias)."
            )

        prazos.append(
            StatutoryDeadline(
                descricao="Validade da Autorização do Programa Dignidade Menstrual",
                prazo_quantidade=validade_dias,
                unidade="dias_corridos",
                data_limite=(
                    reference_date
                    + timedelta(days=validade_dias - inp.dias_desde_emissao_autorizacao)
                    if inp.possui_autorizacao_meu_sus
                    else None
                ),
                base_legal="Decreto nº 11.432/2023 e Portaria Interministerial nº 729/2023",
            )
        )
        prazos.append(
            StatutoryDeadline(
                descricao="Intervalo entre retiradas únicas de até 40 absorventes",
                prazo_quantidade=fp.dignidade_intervalo_renovacao_dias,
                unidade="dias_corridos",
                base_legal="Programa Dignidade Menstrual — ciclo duplo de 56 dias",
            )
        )

    else:
        if tipo == "anticoncepcional":
            validade_dias = fp.validade_receita_anticoncepcional_dias
        elif tipo == "fralda_geriatrica":
            validade_dias = fp.validade_receita_fralda_dias
            quantidade_orientativa = (
                f"Até {fp.fralda_max_unidades_dia} fraldas/dia (retirada máxima de "
                f"{fp.fralda_max_unidades_por_retirada} unidades a cada "
                f"{fp.fralda_intervalo_retirada_dias} dias)."
            )
            if inp.idade >= fp.fralda_idade_minima:
                criterios.append(
                    f"Idade ({inp.idade} anos) atende ao critério mínimo de "
                    f"{fp.fralda_idade_minima} anos para fraldas geriátricas gratuitas."
                )
            elif inp.pcd_com_laudo:
                criterios.append(
                    "Pessoa com deficiência com prescrição/laudo atestando necessidade de uso "
                    "de fraldas geriátricas."
                )
            else:
                fora_criterio = True
                pendencias.append(
                    f"Fralda geriátrica gratuita exige idade >= {fp.fralda_idade_minima} anos "
                    "ou condição de Pessoa com Deficiência (PcD) com laudo/prescrição."
                )
        elif tipo == "diabetes_dcv_dapagliflozina":
            validade_dias = fp.validade_receita_geral_dias
            criterios.append(
                "Dapagliflozina 10 mg passou a ser 100% gratuita pela Portaria GM/MS "
                "nº 6.613/2025 para diabetes mellitus tipo 2 associada a doença cardiovascular "
                "(conforme prescrição e diretrizes vigentes do programa)."
            )
        else:
            validade_dias = fp.validade_receita_geral_dias
            if indicacao == "outra_fora_elenco":
                fora_criterio = True
                pendencias.append(
                    "Indicação clínica fora das 12 contempladas nos 41 itens gratuitos do PFPB "
                    "(consultar roteamento RENAME em UBS ou CEAF estadual)."
                )
            else:
                criterios.append(
                    f"Indicação '{indicacao}' integra o elenco de {fp.total_itens_gratuitos} "
                    "itens 100% gratuitos (Portaria GM/MS nº 6.613/2025)."
                )

        doc_valido = (
            inp.possui_receita_valida
            and inp.origem_receita != "sem_receita"
            and inp.dias_desde_emissao_receita <= validade_dias
        )

        if not inp.possui_receita_valida or inp.origem_receita == "sem_receita":
            pendencias.append(
                "Receita médica/odontológica (SUS ou particular) válida e sem rasuras é "
                "obrigatória (ou laudo/prescrição para fralda geriátrica)."
            )
        elif inp.dias_desde_emissao_receita > validade_dias:
            pendencias.append(
                f"Receita emitida há {inp.dias_desde_emissao_receita} dias excedeu a validade de "
                f"{validade_dias} dias do PFPB."
            )
        else:
            origem_txt = "SUS" if inp.origem_receita == "sus" else "rede particular"
            criterios.append(
                f"Receita da {origem_txt} dentro da validade "
                f"({inp.dias_desde_emissao_receita}/{validade_dias} dias)."
            )

        if inp.retirada_por_terceiro:
            if inp.possui_procuracao_ou_responsavel_legal:
                criterios.append(
                    "Representante com procuração ou comprovação de responsabilidade legal "
                    "habilitado para retirada."
                )
            else:
                pendencias.append(
                    "Retirada por terceiro exige procuração pública ou particular (com firma "
                    "reconhecida ou assinatura eletrônica), sentença judicial ou comprovação de "
                    "responsabilidade pelo menor, além dos documentos do titular e representante."
                )

        prazos.append(
            StatutoryDeadline(
                descricao=(
                    "Validade da receita de anticoncepcionais no Farmácia Popular"
                    if tipo == "anticoncepcional"
                    else "Validade da receita médica/laudo no Farmácia Popular"
                ),
                prazo_quantidade=validade_dias,
                unidade="dias_corridos",
                data_limite=(
                    reference_date + timedelta(days=validade_dias - inp.dias_desde_emissao_receita)
                    if inp.possui_receita_valida and inp.origem_receita != "sem_receita"
                    else None
                ),
                base_legal=fp.legal_basis,
            )
        )

    if fora_criterio:
        status = SaudeStatus.FORA_DO_ELENCO_OU_CRITERIO
        elegivel = False
        gratuidade = 0
        resumo = (
            "Solicitação fora do elenco gratuito ou dos critérios objetivos do Farmácia Popular/"
            "Dignidade Menstrual."
        )
    elif pendencias:
        status = SaudeStatus.REQUER_DOCUMENTACAO
        elegivel = False
        gratuidade = 100
        resumo = (
            "Item coberto com 100% de gratuidade no programa, porém há pendência documental ou "
            "cadastral antes da retirada na farmácia credenciada."
        )
    else:
        status = SaudeStatus.DIREITO_CONFIGURADO
        elegivel = True
        gratuidade = 100
        resumo = (
            f"Retirada gratuita configurada (100% gratuito no Farmácia Popular — "
            f"{fp.total_itens_gratuitos} itens gratuitos em {fp.total_indicacoes} indicações)."
        )

    passos = [
        ActionStep(
            ordem=1,
            canal="Farmácia ou Drogaria Credenciada (Aqui Tem Farmácia Popular)",
            acao=(
                "Apresentar documento oficial com foto e CPF e a autorização do Meu SUS Digital "
                "(ou gerada em UBS)."
                if tipo == "dignidade_menstrual"
                else "Comparecer à farmácia com o selo do programa portando documento oficial com "
                "foto, CPF e receita médica válida (SUS ou particular, sem rasuras)."
            ),
            documentos_sugeridos=(
                [
                    "Documento oficial com foto e CPF",
                    "Autorização do Programa Dignidade Menstrual (validade 180 dias)",
                ]
                if tipo == "dignidade_menstrual"
                else [
                    "Documento oficial com foto e número do CPF",
                    f"Receita médica/laudo dentro de {validade_dias} dias (com CRM/CRO e data)",
                ]
            ),
            url_oficial=_URL_PFPB,
        ),
        ActionStep(
            ordem=2,
            canal="Meu SUS Digital / UBS / Ouvidoria SUS 136",
            acao=(
                "Emitir ou renovar a autorização pelo aplicativo Meu SUS Digital ou na UBS mais "
                "próxima; em caso de recusa indevida na farmácia, registrar reclamação no 136."
                if tipo == "dignidade_menstrual"
                else "Se o medicamento não estiver nos 41 itens ou faltar estoque, consultar o "
                "componente RENAME na UBS/Farmácia Estadual ou registrar protocolo no Disque 136."
            ),
            documentos_sugeridos=["Receita original", "Comprovante do estabelecimento"],
            url_oficial=_URL_MEU_SUS if tipo == "dignidade_menstrual" else _URL_PFPB_LEG,
        ),
    ]

    citacoes = [
        LegalCitation(
            norma="Decreto nº 5.090/2004 e Portaria GM/MS nº 6.613/2025",
            dispositivo="Programa Farmácia Popular do Brasil — gratuidade integral (41 itens)",
            url_oficial=_URL_DECRETO_5090,
            resumo="Extinguiu o copagamento e consolidou a gratuidade dos 41 itens do elenco.",
        ),
        LegalCitation(
            norma=(
                "Portaria GM/MS nº 12.091/2026 (Anexo LXXVII-A da PRC GM/MS nº 5/2017)"
                if fp.versao_regulamento == "anexo_lxxvii_a_portaria_12091_2026"
                else "Portaria de Consolidação GM/MS nº 5/2017 (Anexo LXXVII)"
            ),
            dispositivo="Regras operacionais vigentes do PFPB",
            url_oficial=_URL_PFPB_LEG,
            resumo=(
                f"Validade de receita em {fp.validade_receita_geral_dias} dias "
                f"({fp.validade_receita_anticoncepcional_dias} dias para anticoncepcionais)."
            ),
        ),
    ]
    if tipo == "dignidade_menstrual":
        citacoes.append(
            LegalCitation(
                norma="Lei nº 14.214/2021 e Decreto nº 11.432/2023",
                dispositivo="Programa Dignidade Menstrual e Portaria Interministerial nº 729/2023",
                url_oficial=_URL_DIGNIDADE,
                resumo="Absorventes gratuitos para pessoas que menstruam (10 a 49 anos) via PFPB.",
            )
        )

    return FarmaciaPopularResult(
        status=status,
        elegivel=elegivel,
        gratuidade_percentual=gratuidade,
        total_itens_gratuitos_programa=fp.total_itens_gratuitos,
        versao_regulamento=fp.versao_regulamento,
        validade_documento_dias=validade_dias,
        documento_dentro_validade=doc_valido,
        quantidade_orientativa=quantidade_orientativa,
        exemplos_elenco_indicacao=exemplos,
        resumo=resumo,
        criterios_atendidos=criterios,
        pendencias=pendencias,
        prazos_legais=prazos,
        passos_praticos=passos,
        citacoes=citacoes,
        versao_parametros=saude_params.meta.version,
        data_referencia=reference_date,
        provisional=saude_params.meta.provisional,
        aviso_legal=AVISO_LEGAL_SAUDE,
    )


__all__ = [
    "evaluate_farmacia_popular_household",
    "evaluate_farmacia_popular_saude",
]
