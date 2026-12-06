"""Regras determinísticas para roteamento nos Componentes da RENAME / SUS."""

from __future__ import annotations

from datetime import date, timedelta

from direitos_br.core.citations import (
    AVISO_LEGAL_SAUDE,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.domains.saude.models import (
    ComponenteRoteado,
    RenameInput,
    RenameResult,
    SaudeStatus,
)
from direitos_br.domains.saude.params import SaudeParams

_URL_RENAME = "https://www.gov.br/saude/pt-br/composicao/sectics/daf/rename"
_URL_CEAF = "https://www.gov.br/saude/pt-br/composicao/sectics/daf/ceaf"
_URL_CONITEC = "https://www.gov.br/conitec/pt-br"
_URL_LEI_8080 = "https://www.planalto.gov.br/ccivil_03/leis/l8080.htm"


def evaluate_rename_componente(
    inp: RenameInput,
    saude_params: SaudeParams,
    reference_date: date,
) -> RenameResult:
    """Roteia medicamento prescrito para CBAF, CESAF, CEAF (1A/1B/2/3), CACON ou via judicial."""
    rn = saude_params.rename
    pendencias: list[str] = []
    docs: list[str] = [
        "Documento oficial de identidade com foto e CPF (ou Cartão Nacional de Saúde/SUS)",
        "Prescrição médica/odontológica legível com nome do princípio ativo (DCB/DCI)",
    ]
    prazos: list[StatutoryDeadline] = []

    componente: ComponenteRoteado
    nome_componente: str
    ente_financiador: str
    ente_dispensador: str
    local_retirada: str
    exige_lme = False
    lme_valido: bool | None = None
    vigencia_meses: int | None = None

    is_nao_incorporado = (
        not inp.consta_na_rename
        or inp.componente_suspeito == "nao_incorporado"
        or inp.perfil_doenca == "fora_pcdt_ou_sem_incorporacao"
    )
    is_onco = (
        inp.componente_suspeito == "oncologia_cacon_unacon"
        or inp.perfil_doenca == "cancer_oncologia"
    )
    is_hosp = (
        inp.componente_suspeito == "hospitalar" or inp.perfil_doenca == "internacao_hospitalar"
    )
    is_ceaf = (
        inp.componente_suspeito == "ceaf_especializado"
        or inp.perfil_doenca == "doenca_rara_cronica_alto_custo"
        or inp.grupo_ceaf != "nao_informado"
    )
    is_cesaf = (
        inp.componente_suspeito == "cesaf_estrategico"
        or inp.perfil_doenca == "doenca_endemica_programa"
    )

    if is_nao_incorporado:
        componente = "nao_incorporado_conitec"
        nome_componente = "Medicamento não incorporado à RENAME / fora do PCDT"
        ente_financiador = (
            "Sem financiamento ordinário na RENAME; eventual custeio judicial segue STF "
            "Tema 1.234 (SV nº 60) ou Tema 500"
        )
        ente_dispensador = "Via administrativa estadual/federal excepcional ou cumprimento judicial"
        local_retirada = (
            "Não disponível regularmente em balcão; exige pedido administrativo prévio para "
            "registro da negativa ou avaliação pela CONITEC"
        )
        prazos.append(
            StatutoryDeadline(
                descricao="Prazo máximo de análise de incorporação pela CONITEC (prorrogável +90d)",
                prazo_quantidade=rn.conitec_prazo_analise_dias,
                unidade="dias_corridos",
                base_legal="Lei nº 8.080/1990, art. 19-R (180 + 90 dias)",
            )
        )
        docs.extend(
            [
                "Relatório médico circunstanciado demonstrando ineficácia/contraindicação das "
                "alternativas disponíveis na RENAME",
                "Protocolo de negativa administrativa na Secretaria Estadual/Municipal de Saúde",
                "Evidências científicas de alto nível (ECR / meta-análise) para ação via Tema 6",
            ]
        )
        if not inp.possui_registro_anvisa:
            status = SaudeStatus.FORA_DO_ELENCO_OU_CRITERIO
            pendencias.append(
                "Medicamento sem registro na Anvisa: fornecimento judicial é restrito ao "
                "regime excepcionalíssimo do STF Tema 500 (competência exclusiva da União)."
            )
            resumo = (
                "Fármaco sem registro na Anvisa e não incorporado ao SUS; requer avaliação sob os "
                "critérios estritos do Tema 500/STF."
            )
        else:
            status = SaudeStatus.VIA_JUDICIAL_EXCEPCIONAL
            pendencias.append(
                "Medicamento com registro na Anvisa fora da RENAME/PCDT: exige cumprimento "
                "cumulativo dos 6 requisitos da Súmula Vinculante nº 61 (STF Tema 6) após negativa "
                "administrativa."
            )
            resumo = (
                "Medicamento não incorporado à RENAME: protocole pedido formal para obter negativa "
                "escrita e utilize a ferramenta `avaliar_falta_medicamento_sus` para checar Tema 6 "
                "e competência (Estadual vs. Federal >= 210 SM)."
            )
    elif is_onco:
        componente = "oncologia_cacon_unacon"
        nome_componente = "Assistência Oncológica no SUS (CACON / UNACON — APAC/SIA-SUS)"
        ente_financiador = "Ministério da Saúde (procedimentos APAC) e gestores estadual/municipal"
        ente_dispensador = "Hospital habilitado em Oncologia (CACON / UNACON)"
        local_retirada = (
            "Unidade hospitalar ou ambulatório oncológico habilitado (CACON/UNACON) onde o "
            "paciente realiza o tratamento — antineoplásicos não costumam ser retirados em UBS"
        )
        prazos.extend(
            [
                StatutoryDeadline(
                    descricao="Prazo máximo para realização de exames diagnósticos oncológicos",
                    prazo_quantidade=30,
                    unidade="dias_corridos",
                    base_legal="Lei nº 13.896/2019 (Lei dos 30 Dias)",
                ),
                StatutoryDeadline(
                    descricao="Prazo máximo para início do primeiro tratamento após laudo",
                    prazo_quantidade=60,
                    unidade="dias_corridos",
                    base_legal="Lei nº 12.732/2012, art. 2º (Lei dos 60 Dias)",
                ),
            ]
        )
        docs.extend(
            [
                "Laudo anatomopatológico / diagnóstico oncológico",
                "Encaminhamento via regulação para CACON ou UNACON",
            ]
        )
        if not inp.possui_prescricao_dcb:
            pendencias.append("Prescrição oncológica com princípio ativo (DCB) obrigatória.")
        status = SaudeStatus.REQUER_DOCUMENTACAO if pendencias else SaudeStatus.DIREITO_CONFIGURADO
        resumo = (
            "Medicamentos oncológicos são custeados e fornecidos diretamente pelo CACON/UNACON "
            "responsável pelo tratamento, com prazos legais de 30d (exames) e 60d (tratamento)."
        )
    elif is_hosp:
        componente = "hospitalar_aih"
        nome_componente = "Assistência Farmacêutica Hospitalar (AIH / SIA-SUS)"
        ente_financiador = "Financiamento vinculado ao procedimento hospitalar/ambulatorial no SUS"
        ente_dispensador = "Hospital público ou filantrópico/conveniado ao SUS durante a internação"
        local_retirada = (
            "Farmácia hospitalar interna durante a internação ou atendimento em hospital-dia"
        )
        if not inp.possui_prescricao_dcb:
            pendencias.append("Prescrição hospitalar atualizada com princípio ativo (DCB).")
        status = SaudeStatus.REQUER_DOCUMENTACAO if pendencias else SaudeStatus.DIREITO_CONFIGURADO
        resumo = (
            "Uso hospitalar: o fornecimento cabe integralmente ao hospital durante o atendimento/"
            "internação, sem necessidade de retirada pelo paciente em farmácia ambulatorial."
        )
    elif is_ceaf:
        grupo = inp.grupo_ceaf
        if grupo == "grupo_3":
            componente = "ceaf_3"
            nome_componente = "CEAF — Grupo 3 (equivalente à Atenção Básica / REMUME)"
            ente_financiador = "Tripartite (União, Estados e Municípios)"
            ente_dispensador = "Secretaria Municipal de Saúde / Distrito Federal"
            local_retirada = "UBS ou Farmácia Básica Municipal"
            exige_lme = False
        else:
            exige_lme = True
            vigencia_meses = rn.lme_vigencia_autorizacao_meses
            if grupo == "grupo_1a":
                componente = "ceaf_1a"
                nome_componente = "CEAF — Grupo 1A (Alto Custo — Compra Centralizada MS)"
                ente_financiador = "Ministério da Saúde (aquisição centralizada pela União)"
                ente_dispensador = "Secretaria Estadual de Saúde / DF (distribuição e dispensação)"
            elif grupo == "grupo_1b":
                componente = "ceaf_1b"
                nome_componente = "CEAF — Grupo 1B (Alto Custo — Repasse Federal / Compra Estadual)"
                ente_financiador = "Ministério da Saúde (transferência de recursos aos Estados/DF)"
                ente_dispensador = "Secretaria Estadual de Saúde / DF (compra e dispensação)"
            elif grupo == "grupo_2":
                componente = "ceaf_2"
                nome_componente = "CEAF — Grupo 2 (Alto Custo — Financiamento e Compra Estadual)"
                ente_financiador = "Secretaria Estadual de Saúde / Distrito Federal"
                ente_dispensador = "Secretaria Estadual de Saúde / Distrito Federal"
            else:
                componente = "ceaf"
                nome_componente = "CEAF — Componente Especializado (Farmácia de Alto Custo)"
                ente_financiador = (
                    "Ministério da Saúde (Grupos 1A/1B) ou Estado/DF (Grupo 2), conforme PCDT"
                )
                ente_dispensador = "Secretaria Estadual de Saúde / DF (Farmácia de Alto Custo)"

            local_retirada = (
                "Farmácia do Componente Especializado (Farmácia de Alto Custo estadual) ou polo "
                "municipal conveniado para montagem do processo CEAF"
            )
            lme_valido = (
                inp.possui_lme_preenchido
                and inp.dias_desde_emissao_lme <= rn.lme_validade_protocolo_dias
            )
            docs.extend(
                [
                    "Laudo de Solicitação, Avaliação e Autorização de Medicamento (LME) "
                    "preenchido e assinado pelo médico",
                    "Exames laboratoriais/de imagem comprobatórios exigidos pelo PCDT da doença",
                    "Termo de Esclarecimento e Responsabilidade (TER/TCLE) assinado",
                    "Comprovante de residência atual (para vincular à regional de saúde)",
                ]
            )
            prazos.extend(
                [
                    StatutoryDeadline(
                        descricao="Prazo de validade do LME para protocolar o pedido no CEAF",
                        prazo_quantidade=rn.lme_validade_protocolo_dias,
                        unidade="dias_corridos",
                        data_limite=(
                            reference_date
                            + timedelta(
                                days=rn.lme_validade_protocolo_dias - inp.dias_desde_emissao_lme
                            )
                            if inp.possui_lme_preenchido
                            else None
                        ),
                        base_legal="PRC GM/MS nº 2/2017 (Anexo XXVIII) e normas CEAF/MS",
                    ),
                    StatutoryDeadline(
                        descricao="Vigência da LME autorizada até necessidade de renovação no CEAF",
                        prazo_quantidade=rn.lme_vigencia_autorizacao_meses,
                        unidade="meses",
                        base_legal="Portaria GM/MS nº 13/2020 (ampliação de 3 para 6 meses)",
                    ),
                ]
            )
            if not inp.possui_prescricao_dcb:
                pendencias.append("Prescrição em duas vias contendo denominação genérica (DCB).")
            if not inp.possui_lme_preenchido:
                pendencias.append(
                    "LME preenchido pelo médico assistente é obrigatório para abertura no CEAF."
                )
            elif inp.dias_desde_emissao_lme > rn.lme_validade_protocolo_dias:
                pendencias.append(
                    f"LME preenchido há {inp.dias_desde_emissao_lme} dias excedeu o prazo de "
                    f"{rn.lme_validade_protocolo_dias} dias para entrada no processo."
                )
            if not inp.possui_exames_pcdt:
                pendencias.append(
                    "Anexar exames exigidos no PCDT para o diagnóstico/estadiamento da condição."
                )
            if not inp.possui_termo_esclarecimento_tcle:
                pendencias.append(
                    "Anexar Termo de Esclarecimento e Responsabilidade (TCLE) assinado quando "
                    "previsto no PCDT."
                )

        if inp.receita_origem_particular:
            docs.append(
                "Observação: receita e LME emitidos por médico particular ou de plano de saúde "
                "são aceitos para protocolar pedido no CEAF, desde que atendam ao PCDT"
            )
        status = SaudeStatus.REQUER_DOCUMENTACAO if pendencias else SaudeStatus.DIREITO_CONFIGURADO
        resumo = (
            f"Roteado para {nome_componente}. Vigência da autorização de até "
            f"{rn.lme_vigencia_autorizacao_meses} meses após entrada do LME em até "
            f"{rn.lme_validade_protocolo_dias} dias."
            if exige_lme
            else f"Roteado para {nome_componente}: dispensado na atenção básica municipal (UBS)."
        )
    elif is_cesaf:
        componente = "cesaf"
        nome_componente = "CESAF — Componente Estratégico da Assistência Farmacêutica"
        ente_financiador = "Ministério da Saúde (aquisição centralizada pela União)"
        ente_dispensador = (
            "Estados e Municípios (serviços de referência, CTA/SAE, vigilância ou UBS)"
        )
        local_retirada = (
            "Serviços especializados do SUS (CTA/SAE para HIV/IST/hepatites, ambulatórios de "
            "tuberculose/hanseníase ou farmácia municipal de referência estratégica)"
        )
        docs.append("Ficha/acompanhamento do programa estratégico de saúde correspondente")
        if not inp.possui_prescricao_dcb:
            pendencias.append("Prescrição/indicação médica com DCB obrigatória.")
        status = SaudeStatus.REQUER_DOCUMENTACAO if pendencias else SaudeStatus.DIREITO_CONFIGURADO
        resumo = (
            "Roteado para o Componente Estratégico (CESAF): compra centralizada pelo Ministério "
            "da Saúde para doenças endêmicas e programas estratégicos de saúde pública."
        )
    else:
        componente = "cbaf"
        nome_componente = "CBAF — Componente Básico da Assistência Farmacêutica"
        ente_financiador = "Financiamento tripartite (União, Estados e Municípios)"
        ente_dispensador = "Secretaria Municipal de Saúde / Distrito Federal"
        local_retirada = (
            "Unidade Básica de Saúde (UBS) ou Farmácia Municipal (verificar também REMUME local)"
        )
        if not inp.possui_prescricao_dcb:
            pendencias.append("Prescrição médica/odontológica com denominação genérica (DCB).")
        if inp.receita_origem_particular:
            docs.append(
                "Observação: alguns municípios exigem validação/transcrição em UBS para receita "
                "particular na farmácia básica — na Farmácia Popular a receita particular é aceita "
                "diretamente"
            )
        status = SaudeStatus.REQUER_DOCUMENTACAO if pendencias else SaudeStatus.DIREITO_CONFIGURADO
        resumo = (
            f"Roteado para o Componente Básico (CBAF — {rn.edicao_rename}): retirada gratuita na "
            "UBS ou Farmácia Básica Municipal conforme a REMUME local."
        )

    passos = [
        ActionStep(
            ordem=1,
            canal=local_retirada,
            acao=(
                "Protocolar solicitação administrativa para obter resposta formal ou "
                "encaminhamento à CONITEC/DPE."
                if is_nao_incorporado
                else (
                    "Protocolar abertura ou renovação no CEAF (Secretaria Estadual/polo municipal) "
                    "antes do vencimento dos 90 dias do LME."
                    if exige_lme
                    else "Procurar o canal de dispensação indicado com receita pelo princípio "
                    "ativo (DCB), CPF e cartão SUS."
                )
            ),
            documentos_sugeridos=docs[:4],
            url_oficial=_URL_CEAF if exige_lme else _URL_RENAME,
        ),
        ActionStep(
            ordem=2,
            canal=(
                "Farmácia Popular Credenciada"
                if inp.consta_farmacia_popular
                else "Ouvidoria SUS (Disque 136) / Secretaria de Saúde"
            ),
            acao=(
                "Como o medicamento também está no Farmácia Popular, é possível retirá-lo "
                "gratuitamente na rede privada credenciada com CPF e receita (SUS ou particular)."
                if inp.consta_farmacia_popular
                else "Caso haja falta de estoque ou recusa imotivada, solicitar certidão/protocolo "
                "escrito da negativa e registrar manifestação no Disque 136."
            ),
            documentos_sugeridos=["Receita médica", "Protocolo da unidade"],
            url_oficial=_URL_CONITEC if is_nao_incorporado else _URL_RENAME,
        ),
    ]

    citacoes = [
        LegalCitation(
            norma=f"Lei nº 8.080/1990 (arts. 19-M a 19-U) e {rn.portaria_rename}",
            dispositivo=f"RENAME ({rn.edicao_rename}) — Componentes CBAF, CESAF e CEAF",
            url_oficial=_URL_LEI_8080,
            resumo=(
                "Define a Relação Nacional de Medicamentos Essenciais e o acesso mediante "
                "protocolos clínicos (PCDT)."
            ),
        ),
        LegalCitation(
            norma=(
                "Portarias de Consolidação GM/MS nº 2/2017 e nº 6/2017; Portaria GM/MS nº 13/2020"
            ),
            dispositivo="Anexo XXVIII (CEAF) — LME 90 dias para entrada e 6 meses de vigência",
            url_oficial=_URL_CEAF,
            resumo=(
                "Estabelece competências de financiamento/dispensação dos Grupos 1A, 1B, 2 e 3 e "
                "a vigência semestral da LME."
            ),
        ),
    ]

    return RenameResult(
        status=status,
        componente_roteado=componente,
        nome_componente=nome_componente,
        ente_financiador=ente_financiador,
        ente_dispensador=ente_dispensador,
        local_retirada=local_retirada,
        alternativa_farmacia_popular=inp.consta_farmacia_popular,
        exige_lme_pcdt=exige_lme,
        lme_valido_para_entrada=lme_valido,
        vigencia_autorizacao_meses=vigencia_meses,
        resumo=resumo,
        documentos_necessarios=docs,
        pendencias=pendencias,
        prazos_legais=prazos,
        passos_praticos=passos,
        citacoes=citacoes,
        versao_parametros=saude_params.meta.version,
        data_referencia=reference_date,
        provisional=saude_params.meta.provisional,
        aviso_legal=AVISO_LEGAL_SAUDE,
    )


__all__ = ["evaluate_rename_componente"]
