"""Regras determinísticas de isenção de IRPF por doença grave (Lei nº 7.713/1988)."""

from __future__ import annotations

from decimal import Decimal

from direitos_br.core.citations import (
    AVISO_LEGAL_TRIBUTARIO,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.core.money import format_brl, quantize_brl
from direitos_br.domains.tributario.models import (
    IrDoencaGraveInput,
    IrDoencaGraveResult,
    TributarioStatus,
)
from direitos_br.domains.tributario.params import TributarioParams

_URL_LEI_7713 = "https://www.planalto.gov.br/ccivil_03/leis/l7713.htm"
_URL_LEI_9250 = "https://www.planalto.gov.br/ccivil_03/leis/l9250.htm"
_URL_RFB_ISENCAO = (
    "https://www.gov.br/receitafederal/pt-br/canais_atendimento/fale-conosco/cidadao/"
    "irpf/restituicao-do-imposto-de-renda/isencao-do-irpf-por-doenca-grave"
)
_URL_MEU_INSS = "https://meu.inss.gov.br/"

_CONDICOES_LABELS: dict[str, str] = {
    "acidente_em_servico": "Moléstia ou aposentadoria/reforma por acidente em serviço",
    "molestia_profissional": "Moléstia profissional",
    "tuberculose_ativa": "Tuberculose ativa",
    "alienacao_mental": "Alienação mental",
    "esclerose_multipla": "Esclerose múltipla",
    "neoplasia_maligna": "Neoplasia maligna (câncer)",
    "cegueira": "Cegueira (inclusive monocular conforme jurisprudência)",
    "hanseniase": "Hanseníase",
    "paralisia_irreversivel": "Paralisia irreversível e incapacitante",
    "cardiopatia_grave": "Cardiopatia grave",
    "doenca_de_parkinson": "Doença de Parkinson",
    "espondiloartrose_anquilosante": "Espondiloartrose anquilosante",
    "nefropatia_grave": "Nefropatia grave",
    "hepatopatia_grave": "Hepatopatia grave",
    "doenca_de_paget": "Estados avançados da doença de Paget (osteíte deformante)",
    "contaminacao_radiacao": "Contaminação por radiação",
    "sida_aids": "Síndrome da imunodeficiência adquirida (SIDA/AIDS)",
    "fibrose_cistica": "Fibrose cística (mucoviscidose — art. 30, § 2º, Lei nº 9.250/1995)",
    "outra_nao_listada": "Outra doença fora do rol taxativo da Lei nº 7.713/1988",
}


def evaluate_ir_doenca_grave(
    inp: IrDoencaGraveInput,
    params: TributarioParams,
) -> IrDoencaGraveResult:
    """Avalia isenção de IRPF sobre proventos de inatividade/pensão por moléstia grave."""
    ir_dg = params.ir_doenca_grave
    no_rol_taxativo = (
        inp.condicao_medica != "outra_nao_listada"
        and inp.condicao_medica in ir_dg.doencas_rol_taxativo
    )
    rendimento_ativa_puro = inp.tipo_rendimento == "salario_ativa"
    rendimento_misto = inp.tipo_rendimento == "misto_aposentadoria_e_ativa"
    isencao_aplicavel = no_rol_taxativo and not rendimento_ativa_puro
    isencao_parcial = isencao_aplicavel and rendimento_misto

    meses_restituiveis = (
        min(inp.meses_desde_diagnostico_com_ir, ir_dg.prazo_restituicao_meses)
        if isencao_aplicavel
        else 0
    )
    ir_mensal = quantize_brl(inp.ir_retido_mensal_medio)
    economia_anual = (
        quantize_brl(ir_mensal * Decimal("13")) if isencao_aplicavel else Decimal("0.00")
    )
    restituicao_retroativa = (
        quantize_brl(ir_mensal * Decimal(meses_restituiveis))
        if isencao_aplicavel
        else Decimal("0.00")
    )
    teto_jef = quantize_brl(ir_dg.salario_minimo * Decimal(ir_dg.jef_teto_sm))
    cabe_jef = restituicao_retroativa <= teto_jef

    via_admin_pronta = isencao_aplicavel and inp.possui_laudo_medico_oficial
    via_judicial_dispensa = (
        isencao_aplicavel
        and (not inp.possui_laudo_medico_oficial)
        and inp.possui_laudo_medico_particular
    )

    prazos = [
        StatutoryDeadline(
            descricao="Prazo máximo de restituição retroativa de IR retido após o diagnóstico",
            prazo_quantidade=ir_dg.prazo_restituicao_anos,
            unidade="anos",
            base_legal="CTN, art. 168, I (prescrição quinquenal de 5 anos / 60 meses)",
        )
    ]
    citacoes = [
        LegalCitation(
            norma="Lei nº 7.713/1988 e Lei nº 9.250/1995",
            dispositivo="Art. 6º, XIV e XXI (Lei 7.713/88) e Art. 30, § 2º (Lei 9.250/95)",
            url_oficial=_URL_LEI_7713,
            resumo=(
                "Isenta proventos de aposentadoria, reforma, pensão e previdência complementar "
                "para portadores das 18 condições listadas, mantendo IR sobre salário ativo."
            ),
        ),
        LegalCitation(
            norma="Súmulas 598 e 627 e Temas 250 e 1.037 do STJ / STF ADI 6.025",
            dispositivo="Jurisprudência vinculante e sumulada",
            url_oficial=_URL_LEI_9250,
            resumo=(
                "Rol taxativo (Tema 250); inaplicável na ativa (Tema 1.037/ADI 6.025); dispensa "
                "contemporaneidade dos sintomas (Súmula 627) e laudo oficial em juízo (Súmula 598)."
            ),
        ),
    ]

    direitos: list[str] = []
    ressalvas: list[str] = []
    passos: list[ActionStep] = []
    cond_label = _CONDICOES_LABELS[inp.condicao_medica]

    if not no_rol_taxativo:
        status = TributarioStatus.NAO_ELEGIVEL
        direitos.append(
            "O rol do art. 6º, XIV, da Lei nº 7.713/1988 é taxativo (CTN art. 111 e STJ Tema 250), "
            "não admitindo isenção por analogia para doenças não listadas."
        )
        ressalvas.append(
            "Caso a enfermidade tenha causado sequela específica listada (como cardiopatia grave, "
            "nefropatia grave, cegueira ou paralisia irreversível), o médico pode avaliar laudo "
            "específico sobre essa condição."
        )
        passos.append(
            ActionStep(
                ordem=1,
                canal="Médico assistente / Declaração Completa IRPF",
                acao=(
                    "Embora não haja isenção automática dos proventos, despesas médicas "
                    "comprovadas continuam dedutíveis sem limite na declaração completa."
                ),
                documentos_sugeridos=["Recibos médicos", "Notas fiscais hospitalares"],
            )
        )
        resumo = (
            f"Sem enquadramento no rol taxativo para '{cond_label}': o STJ (Tema 250) veda "
            "interpretação extensiva do art. 6º, XIV, da Lei nº 7.713/1988."
        )
    elif rendimento_ativa_puro:
        status = TributarioStatus.NAO_ELEGIVEL
        direitos.append(
            f"A condição '{cond_label}' integra o rol legal, mas a isenção do art. 6º, XIV, exige "
            "cumulativamente proventos de inatividade (aposentadoria, reforma ou pensão)."
        )
        ressalvas.append(
            "STF (ADI 6.025) e STJ (Tema 1.037) consolidaram que a isenção não alcança salários ou "
            "pró-labore de trabalhador na ativa."
        )
        passos.append(
            ActionStep(
                ordem=1,
                canal="INSS / RPPS (quando houver aposentadoria)",
                acao=(
                    "Preservar laudos e exames com a data do diagnóstico; ao se aposentar, o "
                    "direito à isenção sobre os proventos nasce imediatamente."
                ),
                documentos_sugeridos=["Laudos médicos datados", "Carta de concessão futura"],
                url_oficial=_URL_MEU_INSS,
            )
        )
        resumo = (
            "Não elegível enquanto estiver somente na ativa: a isenção da Lei nº 7.713/1988 "
            "exige proventos de aposentadoria, reforma ou pensão (STF ADI 6.025 / STJ Tema 1.037)."
        )
    else:
        status = (
            TributarioStatus.ELEGIVEL_COM_RESSALVAS
            if (isencao_parcial or not inp.possui_laudo_medico_oficial)
            else TributarioStatus.ELEGIVEL
        )
        direitos.append(
            f"Isenção integral de IRRF e IRPF anual sobre proventos de inatividade/pensão ou "
            f"previdência complementar por '{cond_label}' (Lei nº 7.713/1988, art. 6º, XIV/XXI)."
        )
        direitos.append(
            "Manutenção da isenção mesmo em caso de remissão clínica, cura aparente ou controle "
            "sem sintomas atuais (Súmula 627 do STJ)."
        )
        direitos.append(
            "Rendimentos isentos sob o art. 6º, XIV e XXI também ficam excluídos da base da "
            "Tributação Mínima de Altas Rendas (Lei nº 9.250/1995, art. 16-A, § 1º, X)."
        )
        if inp.tipo_rendimento == "previdencia_privada_complementar":
            direitos.append(
                "Inclui complementação de aposentadoria e resgates periódicos de previdência "
                "privada decorrentes da inatividade (jurisprudência consolidada do STJ)."
            )
        if isencao_parcial:
            ressalvas.append(
                "Atenção: para rendimento misto, a isenção cobre APENAS os proventos de "
                "aposentadoria/pensão; salário da ativa continua tributado (STJ Tema 1.037)."
            )
        if via_admin_pronta:
            direitos.append(
                "Via administrativa pronta: com laudo médico oficial, é possível solicitar à fonte "
                "pagadora (INSS/RPPS) a suspensão imediata da retenção."
            )
        elif via_judicial_dispensa:
            ressalvas.append(
                "Sem laudo médico oficial, a via administrativa pode exigir perícia no INSS/RPPS, "
                "mas na via judicial a Súmula 598 do STJ dispensa laudo oficial se o juiz ficar "
                "convencido por exames, biópsias e relatórios particulares."
            )
        else:
            ressalvas.append(
                "Providencie relatório médico circunstanciado com histórico e data de diagnóstico "
                "ou solicite laudo pericial oficial junto à fonte pagadora."
            )

        if inp.meses_desde_diagnostico_com_ir > ir_dg.prazo_restituicao_meses:
            ressalvas.append(
                f"Informados {inp.meses_desde_diagnostico_com_ir} meses de IR retido, limitados "
                f"pela prescrição quinquenal a {ir_dg.prazo_restituicao_meses} meses (5 anos)."
            )
        if inp.doenca_em_remissao_sem_sintomas:
            ressalvas.append(
                "Se houver negativa por 'ausência de sintomas atuais ou pós-cirurgia', invoque a "
                "Súmula 627 do STJ."
            )
        if not cabe_jef:
            ressalvas.append(
                f"Restituição retroativa estimada ({format_brl(restituicao_retroativa)}) supera "
                f"o teto de 60 SM do Juizado Especial Federal ({format_brl(teto_jef)}), exigindo "
                "Vara Federal Comum (com possibilidade de renúncia ao excedente para usar o JEF)."
            )

        passos.extend(
            [
                ActionStep(
                    ordem=1,
                    canal="Meu INSS / Órgão pagador do RPPS ou Previdência",
                    acao=(
                        "Requerer 'Isenção de Imposto de Renda' anexando laudo pericial oficial "
                        "(ou agendar perícia oficial) com data do diagnóstico."
                    ),
                    documentos_sugeridos=[
                        "Laudo médico com data do diagnóstico e estágio clínico",
                        "Exames comprobatórios (biópsia, ecocardiograma, laudos laboratoriais)",
                    ],
                    url_oficial=_URL_MEU_INSS,
                ),
                ActionStep(
                    ordem=2,
                    canal="Receita Federal (DIRPF retificadora / PER/DCOMP) ou JEF / DPU",
                    acao=(
                        "Retificar as declarações dos últimos até 5 anos para reaver o IR retido "
                        "desde o diagnóstico ou ingressar no Juizado Especial Federal (<= 60 SM)."
                    ),
                    documentos_sugeridos=[
                        "Comprovantes de rendimentos dos últimos 5 anos",
                        "Cópia das declarações de IRPF já transmitidas",
                    ],
                    url_oficial=_URL_RFB_ISENCAO,
                ),
            ]
        )
        resumo = (
            f"Isenção de IRPF aplicável para '{cond_label}'"
            f"{' (apenas sobre proventos de inatividade)' if isencao_parcial else ''}. "
            f"Economia anual estimada: {format_brl(economia_anual)}; restituição retroativa "
            f"em até {meses_restituiveis} meses: {format_brl(restituicao_retroativa)}."
        )

    return IrDoencaGraveResult(
        versao_parametros=params.meta.version,
        status=status,
        no_rol_taxativo=no_rol_taxativo,
        isencao_aplicavel=isencao_aplicavel,
        isencao_parcial_apenas_inatividade=isencao_parcial,
        via_administrativa_pronta=via_admin_pronta,
        via_judicial_dispensa_laudo_oficial=via_judicial_dispensa,
        meses_restituiveis=meses_restituiveis,
        economia_anual_estimada=economia_anual,
        restituicao_retroativa_estimada=restituicao_retroativa,
        cabe_jef=cabe_jef,
        teto_jef=teto_jef,
        direitos_aplicaveis=direitos,
        prazos=prazos,
        citacoes=citacoes,
        passos_acao=passos,
        ressalvas=ressalvas,
        resumo=resumo,
        aviso_legal=AVISO_LEGAL_TRIBUTARIO,
    )


__all__ = ["evaluate_ir_doenca_grave"]
