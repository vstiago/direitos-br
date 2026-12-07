"""Regras determinísticas de Pix MED 2.0, fraude bancária e pacote essencial gratuito."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from direitos_br.core.citations import (
    AVISO_LEGAL_FINANCEIRO,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.core.money import format_brl, quantize_brl
from direitos_br.domains.consumidor.rules.jec import evaluate_jec_routing
from direitos_br.domains.financeiro.models import (
    FinanceiroStatus,
    PixMedBancoInput,
    PixMedBancoResult,
)
from direitos_br.domains.financeiro.params import FinanceiroParams

_URL_BCB_MED = "https://www.bcb.gov.br/meubc/faqs/p/o-que-e-mecanismo-especial-de-devolucao"
_URL_RES_3919 = (
    "https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo"
    "?tipo=Resolu%C3%A7%C3%A3o&numero=3919"
)
_URL_BCB_RDR = "https://www.bcb.gov.br/meubc/registrar_reclamacao"
_URL_CDC = "https://www.planalto.gov.br/ccivil_03/leis/l8078compilado.htm"
_URL_CONSUMIDOR_GOV = "https://www.consumidor.gov.br/"


def _add_days(base_date: date | None, days: int) -> date | None:
    if base_date is None:
        return None
    return base_date + timedelta(days=days)


def _pix_action_steps(tipo: str) -> list[ActionStep]:
    if tipo == "tarifa_pacote_essencial":
        return [
            ActionStep(
                ordem=1,
                canal="SAC / Ouvidoria do Banco",
                acao=(
                    "Solicitar migração imediata para Serviços Essenciais gratuitos (Res. CMN "
                    "nº 3.919/2010) e estorno das tarifas cobradas sem contratação expressa."
                ),
                documentos_sugeridos=["Extratos das cobranças de tarifa", "Protocolo de contato"],
                url_oficial=_URL_RES_3919,
            ),
            ActionStep(
                ordem=2,
                canal="Banco Central (RDR) / Consumidor.gov.br",
                acao=(
                    "Se o banco negar o estorno ou a conversão gratuita, registrar reclamação no "
                    "Banco Central e no Consumidor.gov.br."
                ),
                documentos_sugeridos=["Número do protocolo bancário", "Extratos"],
                url_oficial=_URL_BCB_RDR,
            ),
            ActionStep(
                ordem=3,
                canal="Procon / Juizado Especial Cível (JEC)",
                acao=(
                    "Persistindo a recusa, ingressar no JEC pleiteando devolução em dobro "
                    "(art. 42 par. único CDC) e cancelamento da cesta tarifada."
                ),
                documentos_sugeridos=["Comprovantes de cobrança", "Respostas do banco/BCB"],
            ),
        ]

    return [
        ActionStep(
            ordem=1,
            canal="Banco Pagador (App / SAC — MED Pix)",
            acao=(
                "Acionar imediatamente o MED ou contestação no app do banco onde partiu o valor "
                "e anotar o número do protocolo."
            ),
            documentos_sugeridos=["Comprovante da transação Pix/cartão", "Prints e conversas"],
            url_oficial=_URL_BCB_MED,
        ),
        ActionStep(
            ordem=2,
            canal="Delegacia Civil / Delegacia Virtual (Boletim de Ocorrência)",
            acao=(
                "Registrar Boletim de Ocorrência preservando comprovantes e enviar à ouvidoria do "
                "banco."
            ),
            documentos_sugeridos=["Comprovantes bancários", "Registros do golpe ou fraude"],
        ),
        ActionStep(
            ordem=3,
            canal="Banco Central (RDR) / Consumidor.gov.br / JEC",
            acao=(
                "Caso o banco recuse o MED, ignore falha de segurança (Súmula 479 STJ) ou atrase "
                "a análise, abrir reclamação no BCB/RDR, Consumidor.gov.br ou JEC."
            ),
            documentos_sugeridos=["Protocolo do MED", "Boletim de Ocorrência", "Comprovante"],
            url_oficial=_URL_BCB_RDR,
        ),
    ]


def evaluate_pix_med_banco(
    inp: PixMedBancoInput,
    params: FinanceiroParams,
    *,
    salario_minimo: Decimal,
) -> PixMedBancoResult:
    """Avalia Pix MED 2.0, fraude bancária (Súmula 479 STJ) e pacote essencial gratuito."""
    pm = params.pix_med
    direitos: list[str] = []
    prazos: list[StatutoryDeadline] = []
    citacoes: list[LegalCitation] = []
    ressalvas: list[str] = []
    valor = quantize_brl(inp.valor_afetado)
    valor_restituicao = Decimal("0.00")
    devolucao_dobro = False
    med_elegivel = False
    prazo_med = 0
    status = FinanceiroStatus.FORA_DO_PRAZO_OU_LIMITE

    if inp.tipo_ocorrencia == "golpe_pix_vitima":
        prazo_med = pm.prazo_vitima_dias
        med_elegivel = inp.dias_desde_evento <= pm.prazo_vitima_dias
        prazos.extend(
            [
                StatutoryDeadline(
                    descricao="Prazo máximo para a vítima pedir abertura do MED no banco",
                    prazo_quantidade=pm.prazo_vitima_dias,
                    unidade="dias_corridos",
                    data_limite=_add_days(inp.data_evento, pm.prazo_vitima_dias),
                    base_legal="Regulamento do Pix (Res. BCB nº 1/2020) e Manual DICT",
                ),
                StatutoryDeadline(
                    descricao="Análise do pedido MED após bloqueio pelos bancos participantes",
                    prazo_quantidade=pm.analise_psp_dias,
                    unidade="dias_corridos",
                    base_legal="Regulamento do Pix / Guia do MED BCB",
                ),
                StatutoryDeadline(
                    descricao="Devolução dos recursos bloqueados após confirmação da fraude",
                    prazo_quantidade=pm.devolucao_apos_analise_horas,
                    unidade="horas",
                    base_legal="Regulamento do Pix / BCB",
                ),
                StatutoryDeadline(
                    descricao="Prescrição judicial contra o banco por falha de serviço (CDC)",
                    prazo_quantidade=pm.prazo_judicial_cdc_anos,
                    unidade="anos",
                    base_legal="CDC art. 27",
                ),
            ]
        )
        citacoes.extend(
            [
                LegalCitation(
                    norma="Resolução BCB nº 1/2020 e Resolução BCB nº 493/2025 (MED)",
                    dispositivo="Arts. 41-B a 41-D e 78-N",
                    url_oficial=_URL_BCB_MED,
                    resumo=(
                        "Bloqueio imediato de saldo suspeito em até 80 dias e análise em até "
                        "7 dias."
                    ),
                ),
                LegalCitation(
                    norma="Súmula 479 do STJ / CDC art. 14",
                    dispositivo="Súmula 479 STJ",
                    url_oficial=_URL_CDC,
                    resumo=(
                        "Instituições financeiras respondem objetivamente por fortuito interno "
                        "relativo a fraudes e delitos praticados por terceiros no âmbito bancário."
                    ),
                ),
            ]
        )
        if med_elegivel:
            status = (
                FinanceiroStatus.PENDENTE_ANALISE_OU_PRAZO
                if inp.contestou_no_banco
                else FinanceiroStatus.DIREITO_CONFIGURADO
            )
            valor_restituicao = valor
            direitos.append(
                f"Abertura imediata do MED no banco pagador (dentro da janela de "
                f"{pm.prazo_vitima_dias} dias — {inp.dias_desde_evento}d decorridos)."
            )
            if pm.rastreamento_multicamadas_ativo:
                direitos.append(
                    "Rastreamento multicamadas (MED 2.0 ativo): o pedido acompanha valores "
                    "repassados para outras contas além da recebedora inicial."
                )
            else:
                ressalvas.append(
                    "Na data de referência selecionada (< 26/10/2026), o circuito MED alcança "
                    "diretamente a conta recebedora de 1º nível (sem rastreio automático total)."
                )
            if inp.coacao_ou_falha_seguranca_banco:
                direitos.append(
                    "Indício de fortuito interno/falha de segurança do banco (Súmula 479 STJ): "
                    "cabe ressarcimento pela instituição mesmo sem saldo na conta do golpista."
                )
            else:
                ressalvas.append(
                    "A recuperação administrativa via MED depende da existência de saldo nas "
                    "contas envolvidas; se o banco falhou no antifraude, avalie o JEC."
                )
            acao_txt = (
                "protocolo já aberto — aguardar análise de até 7 dias e devolução em 96h"
                if inp.contestou_no_banco
                else "solicite o MED no app do banco imediatamente"
            )
            resumo = (
                f"MED elegível ({inp.dias_desde_evento}/{pm.prazo_vitima_dias} dias): "
                f"{acao_txt}; valor afetado de {format_brl(valor)}."
            )
        else:
            status = (
                FinanceiroStatus.ELEGIVEL_COM_RESSALVAS
                if inp.coacao_ou_falha_seguranca_banco
                else FinanceiroStatus.FORA_DO_PRAZO_OU_LIMITE
            )
            valor_restituicao = valor if inp.coacao_ou_falha_seguranca_banco else Decimal("0.00")
            ressalvas.append(
                f"O prazo administrativo de {pm.prazo_vitima_dias} dias do MED expirou "
                f"({inp.dias_desde_evento} dias)."
            )
            if inp.coacao_ou_falha_seguranca_banco:
                direitos.append(
                    "Permanece cabível ação judicial em até 5 anos (art. 27 CDC / Súmula 479 "
                    "STJ) por falha de segurança do banco."
                )
                resumo = (
                    f"Prazo administrativo do MED encerrado ({inp.dias_desde_evento}d > "
                    f"{pm.prazo_vitima_dias}d), mas subsiste pretensão contra o banco "
                    f"(art. 27 CDC / Súmula 479 STJ) por falha de segurança ({format_brl(valor)})."
                )
            else:
                resumo = (
                    f"Fora do prazo administrativo de {pm.prazo_vitima_dias} dias do MED; ainda é "
                    "possível registrar B.O. e avaliar responsabilidade civil em até 5 anos."
                )

    elif inp.tipo_ocorrencia == "pix_bloqueado_recebedor":
        prazo_med = pm.prazo_contestacao_recebedor_dias
        med_elegivel = inp.dias_desde_evento <= pm.prazo_contestacao_recebedor_dias
        status = (
            FinanceiroStatus.DIREITO_CONFIGURADO
            if med_elegivel
            else FinanceiroStatus.FORA_DO_PRAZO_OU_LIMITE
        )
        prazos.extend(
            [
                StatutoryDeadline(
                    descricao="Bloqueio cautelar preventivo na conta recebedora",
                    prazo_quantidade=pm.bloqueio_cautelar_horas,
                    unidade="horas",
                    base_legal="Regulamento do Pix / BCB",
                ),
                StatutoryDeadline(
                    descricao="Prazo máximo para o recebedor contestar devolução feita pelo MED",
                    prazo_quantidade=pm.prazo_contestacao_recebedor_dias,
                    unidade="dias_corridos",
                    data_limite=_add_days(inp.data_evento, pm.prazo_contestacao_recebedor_dias),
                    base_legal="IN BCB nº 766/2026 / Manual Operacional do DICT",
                ),
            ]
        )
        citacoes.append(
            LegalCitation(
                norma="Instrução Normativa BCB nº 766/2026 e Regulamento do Pix",
                dispositivo="Manual Operacional do DICT — Contestação MED",
                url_oficial=_URL_BCB_MED,
                resumo=(
                    f"Recebedor tem até {pm.prazo_contestacao_recebedor_dias} dias para "
                    "contestar devolução indevida via banco com comprovação da venda/serviço."
                ),
            )
        )
        direitos.extend(
            [
                f"Bloqueio cautelar preventivo limitado a {pm.bloqueio_cautelar_horas} horas "
                "quando não decorrente de ordem judicial ou MED confirmado.",
                f"Direito de contestar devolução indevida junto ao seu banco em até "
                f"{pm.prazo_contestacao_recebedor_dias} dias corridos com notas/comprovantes.",
                "Solicitar por escrito a remoção de marcação de fraude caso comprovada boa-fé.",
            ]
        )
        ressalvas.append(
            "Nunca transfira ou 'devolva por fora' para outra chave Pix: utilize apenas a "
            "função oficial de devolução no extrato, ou conteste formalmente pelo banco."
        )
        resumo = (
            f"Contestação de MED/bloqueio pelo recebedor: prazo vigente de "
            f"{pm.prazo_contestacao_recebedor_dias} dias ({inp.dias_desde_evento}d decorridos) "
            f"e bloqueio cautelar limitado a {pm.bloqueio_cautelar_horas}h."
        )

    elif inp.tipo_ocorrencia == "fraude_conta_cartao":
        dentro_5_anos = inp.dias_desde_evento <= (pm.prazo_judicial_cdc_anos * 365)
        status = (
            FinanceiroStatus.DIREITO_CONFIGURADO
            if dentro_5_anos
            else FinanceiroStatus.FORA_DO_PRAZO_OU_LIMITE
        )
        valor_restituicao = valor if dentro_5_anos else Decimal("0.00")
        prazos.append(
            StatutoryDeadline(
                descricao="Prazo prescricional por falha na prestação de serviço bancário",
                prazo_quantidade=pm.prazo_judicial_cdc_anos,
                unidade="anos",
                base_legal="CDC art. 27",
            )
        )
        citacoes.extend(
            [
                LegalCitation(
                    norma="Súmula 479 do STJ",
                    dispositivo="Enunciado Súmula 479",
                    url_oficial=_URL_CDC,
                    resumo=(
                        "Bancos respondem objetivamente por fraudes e operações não reconhecidas "
                        "no ambiente bancário (fortuito interno)."
                    ),
                ),
                LegalCitation(
                    norma="Lei nº 8.078/1990 (CDC)",
                    dispositivo="Art. 14 e Art. 27",
                    url_oficial=_URL_CDC,
                    resumo="Responsabilidade objetiva do fornecedor e prazo de 5 anos.",
                ),
            ]
        )
        direitos.extend(
            [
                "Cancelamento imediato dos lançamentos/cartão clonado ou invasão de conta.",
                "Estorno integral dos valores desviados sem autorização (Súmula 479 STJ).",
                "Suspensão de cobranças e exclusão de eventual negativação decorrente da fraude.",
            ]
        )
        if not inp.registrou_bo:
            ressalvas.append(
                "Registre Boletim de Ocorrência para fortalecer a contestação administrativa."
            )
        resumo = (
            f"Fraude em conta ou cartão ({format_brl(valor)}): responsabilidade objetiva da "
            "instituição financeira por fortuito interno (Súmula 479 STJ / art. 14 CDC)."
        )

    else:  # tarifa_pacote_essencial
        dentro_5_anos = inp.dias_desde_evento <= (pm.prazo_judicial_cdc_anos * 365)
        if not dentro_5_anos:
            status = FinanceiroStatus.FORA_DO_PRAZO_OU_LIMITE
        elif inp.tarifa_cobrada_em_pacote_essencial:
            status = FinanceiroStatus.DIREITO_CONFIGURADO
            devolucao_dobro = valor > Decimal("0.00") and not inp.engano_justificavel
            valor_restituicao = quantize_brl(valor * Decimal("2")) if devolucao_dobro else valor
        else:
            status = FinanceiroStatus.ELEGIVEL_COM_RESSALVAS
            valor_restituicao = valor
        citacoes.extend(
            [
                LegalCitation(
                    norma="Resolução CMN nº 3.919/2010",
                    dispositivo="Art. 2º e Art. 3º",
                    url_oficial=_URL_RES_3919,
                    resumo=(
                        "Conta corrente pessoa física tem direito obrigatório a pacote de "
                        "Serviços Essenciais gratuitos sem cobrança de cesta de tarifas."
                    ),
                ),
                LegalCitation(
                    norma="Lei nº 8.078/1990 (CDC)",
                    dispositivo="Art. 39, III e Art. 42, parágrafo único",
                    url_oficial=_URL_CDC,
                    resumo=(
                        "Cobrança de cesta não contratada enseja devolução em dobro do pago "
                        "indevidamente."
                    ),
                ),
            ]
        )
        direitos.extend(
            [
                f"Direito obrigatório à conta gratuita com {pm.servicos_essenciais_saques_mes} "
                f"saques, {pm.servicos_essenciais_extratos_mes} extratos impressos e "
                f"{pm.servicos_essenciais_transferencias_mes} transferências entre contas da "
                "própria instituição por mês (mais Pix gratuitos ilimitados para PF).",
                "Conversão sem custo da conta tarifada para o Pacote Essencial a pedido do "
                "titular.",
            ]
        )
        if devolucao_dobro:
            direitos.append(
                f"Devolução em dobro de tarifa não contratada: {format_brl(valor_restituicao)} "
                "(art. 42, par. único do CDC)."
            )
        resumo = (
            f"Serviços Essenciais gratuitos (Res. CMN 3.919/2010): banco não pode recusar conta "
            f"sem tarifa; restituição estimada de {format_brl(valor_restituicao)}."
        )

    valor_jec = (
        valor_restituicao if valor_restituicao > Decimal("0.00") else (valor if valor > 0 else None)
    )
    jec = evaluate_jec_routing(valor_jec, salario_minimo=salario_minimo, jec_params=params.jec)

    return PixMedBancoResult(
        versao_parametros=params.meta.version,
        status=status,
        tipo_ocorrencia=inp.tipo_ocorrencia,
        med_elegivel=med_elegivel,
        rastreamento_multicamadas_ativo=pm.rastreamento_multicamadas_ativo,
        prazo_med_dias=prazo_med,
        devolucao_em_dobro=devolucao_dobro,
        valor_restituicao_estimado=valor_restituicao,
        direitos_aplicaveis=direitos,
        prazos=prazos,
        citacoes=citacoes,
        passos_acao=_pix_action_steps(inp.tipo_ocorrencia),
        juizado_especial=jec,
        ressalvas=ressalvas,
        resumo=resumo,
        aviso_legal=AVISO_LEGAL_FINANCEIRO,
    )


__all__ = ["evaluate_pix_med_banco"]
