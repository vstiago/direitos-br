"""Regras determinísticas para falta de medicamento no SUS, OuvSUS 136, DPE e STF."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from direitos_br.core.citations import (
    AVISO_LEGAL_SAUDE,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.core.money import format_brl, quantize_brl
from direitos_br.domains.saude.models import (
    CompetenciaJudicialInfo,
    FaltaSusInput,
    FaltaSusResult,
    SaudeStatus,
)
from direitos_br.domains.saude.params import SaudeParams
from direitos_br.params import StatutoryParams

_URL_OUVSUS = (
    "https://www.gov.br/pt-br/servicos/cadastrar-manifestacao-na-ouvidoria-geral-do-sus-ouvsus"
)
_URL_STF_SV60 = "https://noticias.stf.jus.br/postsnoticias/stf-aprova-sumula-vinculante-sobre-acordos-interfederativos-em-acoes-de-medicamentos/"
_URL_STF_SV61 = "https://noticias.stf.jus.br/postsnoticias/stf-aprova-sumula-vinculante-sobre-medicamentos-nao-incorporados-ao-sus/"
_URL_CF88 = "https://www.planalto.gov.br/ccivil_03/constituicao/constituicao.htm"


def evaluate_competencia_judicial_sus(
    inp: FaltaSusInput,
    saude_params: SaudeParams,
    salario_minimo: Decimal,
) -> CompetenciaJudicialInfo:
    """Enquadra competência judicial e ressarcimento (STF SVs 60/61, Tema 500 e Juizados 60 SM)."""
    fs = saude_params.falta_sus
    limite_210 = quantize_brl(salario_minimo * Decimal(fs.stf_t1234_competencia_federal_sm_anual))
    limite_7 = quantize_brl(salario_minimo * Decimal(fs.stf_t1234_ressarcimento_uniao_min_sm_anual))
    limite_60 = quantize_brl(salario_minimo * Decimal(fs.juizado_fazenda_limite_sm))
    custo = quantize_brl(inp.custo_anual_estimado_pmvg)
    e_oncologico = inp.medicamento_oncologico or inp.componente_incorporado == "oncologia_sus"
    nao_inc_onco = (
        inp.situacao_medicamento == "oncologico_incorporado_ou_fora"
        and inp.componente_incorporado == "nao_aplica"
    )

    justica: Literal["justica_estadual", "justica_federal"]
    defensoria: Literal["dpe", "dpu"]

    if inp.situacao_medicamento == "sem_registro_anvisa":
        justica = "justica_federal"
        defensoria = "dpu"
        polo = "União (STF Tema 500 — medicamento sem registro na Anvisa)"
        ressarcimento = 100
        orientacao = (
            "Medicamento sem registro na Anvisa: ação deve tramitar obrigatoriamente na Justiça "
            "Federal contra a União, que custeia 100% em caso de deferimento excepcional."
        )
    elif inp.situacao_medicamento == "nao_incorporado_com_anvisa" or nao_inc_onco:
        if custo >= limite_210:
            justica = "justica_federal"
            defensoria = "dpu"
            polo = "União (STF Tema 1.234 / SV 60 — custo anual >= 210 SM)"
            ressarcimento = 100
            orientacao = (
                f"Tratamento anual ({format_brl(custo)}) igual ou superior a 210 SM "
                f"({format_brl(limite_210)}): competência da Justiça Federal com custeio integral "
                "pela União."
            )
        else:
            justica = "justica_estadual"
            defensoria = "dpe"
            polo = "Estado e/ou Município (STF Tema 1.234 / SV 60 — custo anual < 210 SM)"
            if custo > limite_7:
                ressarcimento = (
                    fs.stf_t1234_ressarcimento_oncologico_pct
                    if e_oncologico
                    else fs.stf_t1234_ressarcimento_geral_pct
                )
                regra_onco = " (regra provisória oncológicos)" if e_oncologico else ""
                orientacao = (
                    f"Tratamento anual ({format_brl(custo)}) entre 7 SM ({format_brl(limite_7)}) e "
                    f"210 SM ({format_brl(limite_210)}): Justiça Estadual (DPE), com ressarcimento "
                    f"de {ressarcimento}% pela União{regra_onco}."
                )
            else:
                ressarcimento = 0
                orientacao = (
                    f"Tratamento anual ({format_brl(custo)}) até 7 SM ({format_brl(limite_7)}): "
                    "competência da Justiça Estadual contra Estado/Município sem ressarcimento "
                    "automático da União."
                )
    else:
        if inp.componente_incorporado in ("ceaf_1a_uniao", "cesaf_estrategico"):
            justica = "justica_federal"
            defensoria = "dpu"
            polo = "União e Estado/DF (medicamento incorporado de aquisição centralizada MS)"
            ressarcimento = 100
            orientacao = (
                "Medicamento incorporado em falta de aquisição centralizada pelo Ministério da "
                "Saúde (CEAF Grupo 1A ou CESAF): competência federal/solidária conforme pactuação "
                "no STF Tema 1.234."
            )
        else:
            justica = "justica_estadual"
            defensoria = "dpe"
            polo = (
                "Município / Distrito Federal (CBAF — Atenção Básica)"
                if inp.componente_incorporado == "cbaf_municipal"
                else "Estado / Distrito Federal (CEAF Grupo 1B/2 ou Oncologia CACON/UNACON)"
            )
            ressarcimento = (
                fs.stf_t1234_ressarcimento_oncologico_pct
                if e_oncologico and custo > limite_7
                else 0
            )
            orientacao = (
                "Medicamento já incorporado ao SUS em falta de abastecimento: ação na Justiça "
                "Estadual contra o ente responsável pela dispensação (ou ambos solidariamente "
                "conforme pactuação CIT/Tema 1.234)."
            )

    juizado_ok = custo <= limite_60
    if juizado_ok:
        rito: Literal[
            "juizado_especial_fazenda_publica",
            "juizado_especial_federal",
            "vara_fazenda_ou_federal_comum",
        ] = (
            "juizado_especial_federal"
            if justica == "justica_federal"
            else "juizado_especial_fazenda_publica"
        )
    else:
        rito = "vara_fazenda_ou_federal_comum"

    perfil_dpe = (
        inp.renda_familiar_mensal
        <= quantize_brl(salario_minimo * Decimal(fs.defensoria_renda_referencia_sm))
        or inp.incapacidade_financeira_paciente
    )

    return CompetenciaJudicialInfo(
        justica_competente=justica,
        juizado_especial_cabivel=juizado_ok,
        rito_juizado=rito,
        ente_polo_passivo_principal=polo,
        defensoria_indicada=defensoria,
        perfil_renda_defensoria_orientativo=perfil_dpe,
        limite_210_sm_brl=limite_210,
        limite_7_sm_brl=limite_7,
        limite_60_sm_brl=limite_60,
        percentual_ressarcimento_uniao=ressarcimento,
        orientacao_competencia=orientacao,
    )


def evaluate_falta_sus(
    inp: FaltaSusInput,
    saude_params: SaudeParams,
    social_params: StatutoryParams,
    reference_date: date,
) -> FaltaSusResult:
    """Avalia falta/atraso de medicamento no SUS e roteia Ouvidoria 136, Defensoria e STF."""
    fs = saude_params.falta_sus
    sm = social_params.salario_minimo.valor
    custo = quantize_brl(inp.custo_anual_estimado_pmvg)
    custo_sm = quantize_brl(custo / sm)
    comp = evaluate_competencia_judicial_sus(inp, saude_params, sm)

    tema6_flags = [
        (
            "Negativa ou protocolo administrativo prévio",
            inp.possui_negativa_ou_protocolo_administrativo,
        ),
        (
            "Ilegalidade CONITEC, ausência de pedido ou mora (>180+90d)",
            inp.ilegalidade_ou_mora_conitec,
        ),
        ("Impossibilidade de substituição por fármaco na RENAME", inp.sem_substituto_no_sus),
        (
            "Evidência científica de alto nível (ECR/meta-análise)",
            inp.evidencia_cientifica_alto_nivel,
        ),
        (
            "Laudo médico circunstanciado de imprescindibilidade",
            inp.laudo_imprescindibilidade_clinica,
        ),
        ("Incapacidade financeira do paciente/família", inp.incapacidade_financeira_paciente),
    ]
    tema6_cumpridos = sum(1 for _, ok in tema6_flags if ok)
    tema6_total = len(tema6_flags)

    fundamentos: list[str] = [
        "Art. 196 da CF/1988: acesso universal e igualitário às ações e serviços de saúde.",
    ]
    pendencias: list[str] = []
    dossie: list[str] = [
        "Receita médica atualizada (princípio ativo pela DCB, posologia e carimbo/CRM)",
        "Relatório médico detalhado (quadro clínico, urgência, tratamentos prévios no SUS)",
        "Protocolo ou declaração por escrito de falta/negativa emitida pela farmácia do SUS",
        "Protocolo da manifestação na Ouvidoria-Geral do SUS (Disque 136 / Fala.BR)",
        "Documentos de renda e residência (para atendimento gratuito na Defensoria Pública)",
    ]
    prazos: list[StatutoryDeadline] = [
        StatutoryDeadline(
            descricao="Prazo de resposta da Ouvidoria-Geral do SUS (Disque 136 / Fala.BR)",
            prazo_quantidade=fs.ouvidoria_prazo_resposta_dias,
            unidade="dias_corridos",
            base_legal="Lei nº 13.460/2017, art. 16 (prorrogável por +30 dias justificadamente)",
        )
    ]

    nao_inc_onco = (
        inp.situacao_medicamento == "oncologico_incorporado_ou_fora"
        and inp.componente_incorporado == "nao_aplica"
    )

    if inp.situacao_medicamento == "sem_registro_anvisa":
        requisitos_t500 = [
            (
                "Pedido de registro em mora na Anvisa ou doença rara sem substituto",
                inp.mora_anvisa_ou_doenca_rara_sem_substituto,
            ),
            (
                "Registro em agência reguladora estrangeira renomada (FDA/EMA)",
                inp.registro_agencia_estrangeira_renomada,
            ),
            (
                "Inexistência de substituto terapêutico registrado no país",
                inp.sem_substituto_no_sus,
            ),
            (
                "Laudo médico fundamentado de imprescindibilidade",
                inp.laudo_imprescindibilidade_clinica,
            ),
            ("Incapacidade financeira de arcar com o custo", inp.incapacidade_financeira_paciente),
        ]
        faltantes_t500 = [desc for desc, ok in requisitos_t500 if not ok]
        if not inp.possui_negativa_ou_protocolo_administrativo:
            pendencias.append(
                "Registrar pedido administrativo prévio perante a rede pública/União."
            )
        for item in faltantes_t500:
            pendencias.append(f"Tema 500/STF pendente: {item}.")
        fundamentos.append(
            "STF Tema 500 (RE 657.718): ausência de registro Anvisa impede dispensação judicial, "
            "salvo requisitos cumulativos estritos em ação na Justiça Federal contra a União."
        )
        dossie.append("Comprovação de registro em agência estrangeira renomada e pedido na Anvisa")
        status = (
            SaudeStatus.VIA_JUDICIAL_EXCEPCIONAL
            if not pendencias
            else SaudeStatus.REQUER_DOCUMENTACAO
        )
        resumo = (
            "Medicamento sem registro Anvisa: exceção estrita pelo Tema 500/STF (DPU / Justiça "
            "Federal)."
            if not pendencias
            else f"Medicamento sem registro Anvisa com {len(pendencias)} requisito(s) pendente(s) "
            "para enquadramento no Tema 500/STF."
        )
    elif inp.situacao_medicamento == "nao_incorporado_com_anvisa" or nao_inc_onco:
        fundamentos.append(
            "STF Súmula Vinculante nº 61 (Tema 6 — RE 566.471): fornecimento judicial de "
            "fármaco com registro Anvisa fora da RENAME exige 6 requisitos cumulativos + consulta "
            "ao NATJUS."
        )
        fundamentos.append(
            "STF Súmula Vinculante nº 60 (Tema 1.234 — RE 1.366.243): define Justiça Federal (>= "
            "210 SM/ano) vs. Estadual (< 210 SM/ano) e ressarcimento interfederativo."
        )
        prazos.append(
            StatutoryDeadline(
                descricao=(
                    "Prazo legal de avaliação de incorporação pela CONITEC (+90d prorrogação)"
                ),
                prazo_quantidade=fs.conitec_prazo_analise_dias,
                unidade="dias_corridos",
                base_legal="Lei nº 8.080/1990, art. 19-R",
            )
        )
        dossie.append(
            "Estudos científicos de alto nível (ensaios clínicos randomizados, revisão "
            "sistemática ou meta-análise) para subsidiar nota técnica do NATJUS"
        )
        for desc, ok in tema6_flags:
            if not ok:
                pendencias.append(f"Requisito Tema 6 pendente: {desc}.")
        status = (
            SaudeStatus.VIA_JUDICIAL_EXCEPCIONAL
            if tema6_cumpridos == tema6_total
            else SaudeStatus.REQUER_DOCUMENTACAO
        )
        resumo = (
            f"Via judicial excepcional viável: {tema6_cumpridos}/{tema6_total} requisitos da SV nº "
            f"61/STF atendidos ({comp.orientacao_competencia})."
            if tema6_cumpridos == tema6_total
            else f"Medicamento fora da RENAME: {tema6_cumpridos}/{tema6_total} requisitos do Tema "
            "6/STF preenchidos; complete as pendências documentais antes do ajuizamento."
        )
    else:
        fundamentos.append(
            "Medicamento já incorporado à RENAME/PCDT tem fornecimento obrigatório pelo SUS; "
            "desabastecimento ou atraso configura descumprimento administrativo de dever estatal."
        )
        if not inp.possui_negativa_ou_protocolo_administrativo:
            pendencias.append(
                "Exigir comprovante/declaração por escrito da falta ou protocolo de entrada "
                "(LME/receita) diretamente no balcão da farmácia do SUS."
            )
        if not inp.ja_registrou_ouvidoria_136:
            pendencias.append(
                "Registrar reclamação na Ouvidoria-Geral do SUS (Disque 136 ou Fala.BR) e na "
                "Ouvidoria estadual/municipal para formalizar o atraso."
            )
        if inp.urgencia_risco_vida_ou_agravamento:
            fundamentos.append(
                "Urgência clínica declarada: admite pedido imediato de tutela de urgência "
                "(liminar, art. 300 do CPC) na Defensoria Pública sem aguardar os 30 dias."
            )
        status = (
            SaudeStatus.DIREITO_CONFIGURADO
            if (
                inp.possui_negativa_ou_protocolo_administrativo
                or inp.urgencia_risco_vida_ou_agravamento
            )
            else SaudeStatus.REQUER_DOCUMENTACAO
        )
        resumo = (
            "Medicamento incorporado em falta no SUS: dever imediato de regularização pelo "
            "ente responsável ou busca de tutela de urgência via DPE/DPU/MP."
            if status == SaudeStatus.DIREITO_CONFIGURADO
            else "Documente a falta do medicamento incorporado na unidade e no Disque 136 para "
            "subsidiar atendimento rápido na Defensoria Pública."
        )

    if inp.medicamento_oncologico or inp.componente_incorporado == "oncologia_sus":
        prazos.append(
            StatutoryDeadline(
                descricao="Prazo máximo para início do tratamento oncológico no SUS após laudo",
                prazo_quantidade=fs.oncologia_prazo_inicio_tratamento_dias,
                unidade="dias_corridos",
                base_legal=(
                    "Lei nº 12.732/2012, art. 2º (e 30 dias para exames pela Lei 13.896/2019)"
                ),
            )
        )

    canal_defensoria = (
        "Defensoria Pública da União (DPU)"
        if comp.defensoria_indicada == "dpu"
        else "Defensoria Pública do Estado (DPE) ou Ministério Público"
    )
    passos = [
        ActionStep(
            ordem=1,
            canal="Farmácia do SUS / Secretaria Municipal ou Estadual de Saúde",
            acao=(
                "Solicitar por escrito a justificativa da falta de estoque ou negativa (com "
                "data, carimbo e número de protocolo)."
            ),
            documentos_sugeridos=["Receita médica", "Protocolo LME (se CEAF)"],
        ),
        ActionStep(
            ordem=2,
            canal="Ouvidoria-Geral do SUS (Disque 136 / Fala.BR)",
            acao=(
                "Ligar gratuitamente para 136 ou registrar reclamação na Ouvidoria do SUS "
                "(prazo de resposta de até 30 dias, não impeditivo de tutela urgente)."
            ),
            documentos_sugeridos=["Receita médica", "Local da unidade em falta"],
            url_oficial=_URL_OUVSUS,
        ),
        ActionStep(
            ordem=3,
            canal=canal_defensoria,
            acao=(
                f"Procurar a {canal_defensoria} (atendimento urgente se houver risco clínico) para "
                f"ajuizamento com pedido liminar (art. 300 do CPC) em: {comp.rito_juizado}."
            ),
            documentos_sugeridos=dossie[:4],
        ),
    ]

    citacoes = [
        LegalCitation(
            norma="Constituição Federal de 1988",
            dispositivo="Art. 196 (Direito à Saúde e dever do Estado)",
            url_oficial=_URL_CF88,
            resumo="A saúde é direito de todos e dever do Estado mediante políticas sociais.",
        ),
        LegalCitation(
            norma="STF Súmula Vinculante nº 60 (Tema 1.234 — RE 1.366.243)",
            dispositivo="Acordos interfederativos, competência e ressarcimento em medicamentos",
            url_oficial=_URL_STF_SV60,
            resumo=(
                f"Fixa patamares de {fs.stf_t1234_competencia_federal_sm_anual} SM (Justiça "
                f"Federal/União) e {fs.stf_t1234_ressarcimento_uniao_min_sm_anual} SM ("
                f"ressarcimento de {fs.stf_t1234_ressarcimento_geral_pct}% ou "
                f"{fs.stf_t1234_ressarcimento_oncologico_pct}%)."
            ),
        ),
        LegalCitation(
            norma="STF Súmula Vinculante nº 61 (Tema 6 — RE 566.471)",
            dispositivo="Critérios cumulativos para fármacos registrados fora da RENAME",
            url_oficial=_URL_STF_SV61,
            resumo="Exige 6 requisitos cumulativos e consulta prévia obrigatória ao NATJUS.",
        ),
    ]

    is_tema6_applicable = inp.situacao_medicamento == "nao_incorporado_com_anvisa" or nao_inc_onco

    return FaltaSusResult(
        status=status,
        custo_anual_estimado=custo,
        custo_anual_em_salarios_minimos=custo_sm,
        requisitos_tema6_cumpridos=tema6_cumpridos if is_tema6_applicable else 0,
        requisitos_tema6_total=tema6_total if is_tema6_applicable else 0,
        competencia_judicial=comp,
        resumo=resumo,
        fundamentos_principais=fundamentos,
        pendencias=pendencias,
        documentos_dossie_defensoria=dossie,
        prazos_legais=prazos,
        passos_praticos=passos,
        citacoes=citacoes,
        versao_parametros=saude_params.meta.version,
        data_referencia=reference_date,
        provisional=saude_params.meta.provisional,
        aviso_legal=AVISO_LEGAL_SAUDE,
    )


__all__ = [
    "evaluate_competencia_judicial_sus",
    "evaluate_falta_sus",
]
