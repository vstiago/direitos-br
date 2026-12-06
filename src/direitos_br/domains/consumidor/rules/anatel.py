"""Regras determinísticas de telecomunicações (Novo RGC Anatel Res. nº 765/2023)."""

from __future__ import annotations

from decimal import Decimal

from direitos_br.core.citations import (
    AVISO_LEGAL_CONSUMIDOR,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.core.money import format_brl, quantize_brl
from direitos_br.domains.consumidor.models import (
    AnatelTelecomInput,
    AnatelTelecomResult,
    ConsumidorStatus,
)
from direitos_br.domains.consumidor.params import ConsumidorParams
from direitos_br.domains.consumidor.rules.jec import evaluate_jec_routing

_URL_ANATEL_RES765 = (
    "https://informacoes.anatel.gov.br/legislacao/resolucoes/2023/1900-resolucao-765"
)
_URL_ANATEL_CONSUMIDOR = "https://www.gov.br/anatel/pt-br/consumidor"
_URL_CONSUMIDOR_GOV = "https://www.consumidor.gov.br/"


def _anatel_action_steps() -> list[ActionStep]:
    return [
        ActionStep(
            ordem=1,
            canal="Atendimento / App da Operadora",
            acao=(
                "Abrir contestação, cancelamento ou solicitação de reparo exigindo número de "
                "protocolo (envio obrigatório em até 1 dia; histórico guardado por 3 anos)."
            ),
            documentos_sugeridos=[
                "Número de protocolo",
                "Fatura detalhada ou comprovante do pedido de cancelamento",
            ],
        ),
        ActionStep(
            ordem=2,
            canal="Ouvidoria da Operadora & Portal Anatel Consumidor",
            acao=(
                "Caso não seja resolvido ou exceda 30 dias na contestação, registrar reclamação "
                "na Anatel (prazo de resposta da prestadora de 10 dias corridos)."
            ),
            documentos_sugeridos=["Protocolo original da operadora", "Prints/gravações"],
            url_oficial=_URL_ANATEL_CONSUMIDOR,
        ),
        ActionStep(
            ordem=3,
            canal="Consumidor.gov.br / Procon / Juizado Especial Cível",
            acao="Acionar órgãos de defesa ou JEC para restituição em dobro e reparação.",
            documentos_sugeridos=["Comprovantes de pagamento em excesso ou cobranças indevidas"],
            url_oficial=_URL_CONSUMIDOR_GOV,
        ),
    ]


def evaluate_anatel_telecom(
    inp: AnatelTelecomInput,
    params: ConsumidorParams,
    *,
    salario_minimo: Decimal,
) -> AnatelTelecomResult:
    """Avalia contestação de fatura, cancelamento, interrupção e suspensão no Novo RGC."""
    anatel = params.anatel
    susp_cobranca = False
    devolucao_dobro = False
    valor_rest = Decimal("0.00")
    multa_prop = Decimal("0.00")
    desc_interrupcao = Decimal("0.00")
    efeito_imediato = False
    prazo_canc_du = 0
    direitos: list[str] = []
    prazos: list[StatutoryDeadline] = []
    ressalvas: list[str] = []
    citacoes: list[LegalCitation] = [
        LegalCitation(
            norma="Resolução Anatel nº 765/2023 (Novo RGC, vigente desde 02/09/2025)",
            dispositivo="Arts. 9º, 12, 13, 58, 60 a 62, 67 a 72 e 82 a 85",
            url_oficial=_URL_ANATEL_RES765,
            resumo=(
                "Prazo de 3 anos para contestar cobrança, resposta em 30d com suspensão do valor "
                "contestado, cancelamento imediato/2d úteis e histórico por 3 anos."
            ),
        )
    ]
    status = ConsumidorStatus.PRAZO_EXPIRADO_OU_NAO_APLICAVEL

    if inp.tipo_ocorrencia == "contestacao_fatura":
        prazos.extend(
            [
                StatutoryDeadline(
                    descricao="Prazo máximo para contestar valores cobrados pela operadora",
                    prazo_quantidade=anatel.contestacao_prazo_anos,
                    unidade="anos",
                    base_legal="Novo RGC (Res. Anatel nº 765/2023), art. 60",
                ),
                StatutoryDeadline(
                    descricao="Prazo máximo de resposta da operadora após contestação",
                    prazo_quantidade=anatel.contestacao_resposta_dias_corridos,
                    unidade="dias_corridos",
                    base_legal="Novo RGC (Res. Anatel nº 765/2023), art. 61",
                ),
            ]
        )
        if inp.dias_desde_cobranca <= anatel.contestacao_prazo_dias:
            susp_cobranca = not inp.ja_pagou_valor_contestado
            if inp.ja_pagou_valor_contestado:
                if inp.engano_justificavel:
                    status = ConsumidorStatus.ELEGIVEL_COM_RESSALVAS
                    devolucao_dobro = False
                    valor_rest = quantize_brl(inp.valor_contestado)
                    direitos.append(
                        f"Restituição simples de {format_brl(valor_rest)} em até "
                        f"{anatel.devolucao_prazo_dias_corridos} dias (abatimento ou depósito)."
                    )
                else:
                    status = ConsumidorStatus.DIREITO_CONFIGURADO
                    devolucao_dobro = True
                    valor_rest = quantize_brl(inp.valor_contestado * Decimal("2"))
                    direitos.append(
                        f"Restituição em dobro do valor pago indevidamente: "
                        f"{format_brl(valor_rest)} (art. 42 CDC / STJ Tema 929)."
                    )
            else:
                status = ConsumidorStatus.DIREITO_CONFIGURADO
                direitos.extend(
                    [
                        "Cobrança do valor contestado não pago fica suspensa até resposta formal "
                        "(sem corte nem negativação por esse débito).",
                        "Operadora deve emitir gratuitamente nova fatura apenas com valores "
                        "incontroversos e prazo adicional para pagamento.",
                    ]
                )

            if inp.dias_sem_resposta_contestacao > anatel.contestacao_resposta_dias_corridos:
                direitos.append(
                    f"Prazo de {anatel.contestacao_resposta_dias_corridos} dias para resposta "
                    "excedido: cobrança não paga deve ser cancelada automaticamente ou valor pago "
                    "devolvido (art. 62 do RGC)."
                )
            resumo = f"Contestação tempestiva (<= {anatel.contestacao_prazo_anos} anos): " + (
                f"restituição estimada de {format_brl(valor_rest)}."
                if inp.ja_pagou_valor_contestado
                else "suspensão automática da cobrança contestada e nova fatura gratuita."
            )
        else:
            ressalvas.append(
                "Prazo administrativo de contestação no RGC (3 anos) ultrapassado; verifique "
                "prazo civil aplicável conforme a natureza do serviço (ex.: cobrança de serviço "
                "não contratado na telefonia - 10 anos no STJ)."
            )
            resumo = (
                f"Prazo de contestação de 3 anos no RGC expirado ({inp.dias_desde_cobranca} dias)."
            )

    elif inp.tipo_ocorrencia == "cancelamento":
        status = ConsumidorStatus.DIREITO_CONFIGURADO
        if inp.canal_cancelamento == "com_atendente":
            efeito_imediato = True
            prazo_canc_du = 0
            direitos.append(
                "Cancelamento com atendente produz efeitos IMEDIATOS (vedada cobrança "
                "posterior ao pedido, ainda que a baixa técnica leve prazo)."
            )
        else:
            efeito_imediato = False
            prazo_canc_du = anatel.cancelamento_sem_atendente_dias_uteis
            prazos.append(
                StatutoryDeadline(
                    descricao="Efeito do cancelamento digital sem intervenção de atendente",
                    prazo_quantidade=prazo_canc_du,
                    unidade="dias_uteis",
                    base_legal="Novo RGC (Res. Anatel nº 765/2023), art. 83",
                )
            )
            direitos.append(
                f"Cancelamento automático sem atendente produz efeitos em até {prazo_canc_du} "
                "dias úteis (permitida apenas cobrança proporcional até essa data)."
            )

        direitos.extend(
            [
                "Acesso aos canais digitais e comprovantes permanece disponível por 6 meses "
                "após a rescisão (art. 13 do RGC).",
                "Devolução de modem/decodificador não impede o cancelamento nem o término da "
                "cobrança mensal.",
            ]
        )

        if (
            inp.em_fidelidade
            and not inp.descumprimento_operadora_ou_aumento_indevido
            and inp.meses_restantes_fidelidade > 0
        ):
            capped_rem = min(inp.meses_restantes_fidelidade, inp.meses_fidelidade_total)
            multa_prop = quantize_brl(
                inp.valor_multa_fidelidade_integral
                * Decimal(capped_rem)
                / Decimal(inp.meses_fidelidade_total)
            )
            direitos.append(
                f"Multa de fidelidade limitada estritamente à proporção dos meses restantes "
                f"({capped_rem}/{inp.meses_fidelidade_total}): {format_brl(multa_prop)}."
            )
            if inp.meses_fidelidade_total > anatel.fidelidade_max_pf_meses:
                ressalvas.append(
                    f"Prazo de fidelidade para pessoa física não pode superar "
                    f"{anatel.fidelidade_max_pf_meses} meses (cláusula excedente é questionável)."
                )
        else:
            multa_prop = Decimal("0.00")
            if inp.descumprimento_operadora_ou_aumento_indevido:
                direitos.append(
                    "Isenção de multa de fidelidade por descumprimento contratual da prestadora "
                    "ou reajuste/alteração unilateral indevida."
                )

        resumo = (
            "Cancelamento "
            + (
                "com efeito imediato (atendente)"
                if efeito_imediato
                else f"em {prazo_canc_du} dias úteis (digital)"
            )
            + f"; multa proporcional estimada: {format_brl(multa_prop)}."
        )

    elif inp.tipo_ocorrencia == "interrupcao_servico":
        if inp.horas_sem_servico > Decimal("0.0"):
            status = (
                ConsumidorStatus.DIREITO_CONFIGURADO
                if inp.valor_mensal_plano > Decimal("0.00")
                else ConsumidorStatus.ELEGIVEL_COM_RESSALVAS
            )
            ratio = inp.horas_sem_servico / Decimal(anatel.horas_mes_referencia)
            desc_interrupcao = min(
                quantize_brl(inp.valor_mensal_plano),
                quantize_brl(inp.valor_mensal_plano * ratio),
            )
            direitos.append(
                f"Abatimento proporcional mínimo pelo tempo sem serviço "
                f"({inp.horas_sem_servico}h): "
                f"{format_brl(desc_interrupcao)} sobre mensalidade de "
                f"{format_brl(inp.valor_mensal_plano)}."
            )
            ressalvas.append(
                "Regulamentos de qualidade e CDC asseguram abatimento do período inativo e "
                "eventual indenização adicional por prejuízos comprovados no trabalho/estudo."
            )
            resumo = (
                f"Interrupção de {inp.horas_sem_servico}h: abatimento proporcional mínimo de "
                f"{format_brl(desc_interrupcao)}."
            )
        else:
            status = ConsumidorStatus.PENDENTE_PRAZO_FORNECEDOR
            resumo = "Informe `horas_sem_servico` maior que zero para apurar abatimento."

    else:
        prazos.append(
            StatutoryDeadline(
                descricao="Notificação prévia mínima antes de suspensão por inadimplência",
                prazo_quantidade=anatel.suspensao_aviso_previo_dias,
                unidade="dias_corridos",
                base_legal="Novo RGC (Res. Anatel nº 765/2023)",
            )
        )
        if not inp.recebeu_aviso_previo_15d or inp.havia_contestacao_aberta:
            status = ConsumidorStatus.DIREITO_CONFIGURADO
            direitos.extend(
                [
                    "Suspensão irregular (sem notificação prévia de 15 dias ou com contestação de "
                    "débito em aberto).",
                    "Direito ao restabelecimento imediato sem taxa de religação e abatimento "
                    "proporcional dos dias interrompidos.",
                ]
            )
            resumo = "Suspensão indevida configurada: direito a religação imediata sem ônus."
        else:
            ressalvas.append(
                "No Novo RGC (Res. 765/2023), após notificação regular de 15 dias sem contestação "
                "aberta, a prestadora pode realizar suspensão integral; após quitação ou acordo, o "
                "serviço deve ser restabelecido."
            )
            resumo = (
                "Notificação prévia de 15 dias cumprida e sem contestação aberta na data do corte."
            )

    jec_ref = max(valor_rest, desc_interrupcao, quantize_brl(inp.valor_contestado))
    return AnatelTelecomResult(
        versao_parametros=params.meta.version,
        status=status,
        tipo_ocorrencia=inp.tipo_ocorrencia,
        suspensao_cobranca_valor_contestado=susp_cobranca,
        devolucao_em_dobro=devolucao_dobro,
        valor_restituicao_estimado=valor_rest,
        multa_fidelidade_proporcional=multa_prop,
        desconto_interrupcao_estimado=desc_interrupcao,
        efeito_cancelamento_imediato=efeito_imediato,
        prazo_cancelamento_dias_uteis=prazo_canc_du,
        direitos_aplicaveis=direitos,
        prazos=prazos,
        citacoes=citacoes,
        passos_acao=_anatel_action_steps(),
        juizado_especial=evaluate_jec_routing(
            jec_ref if jec_ref > Decimal("0.00") else None,
            salario_minimo=salario_minimo,
            jec_params=params.jec,
        ),
        ressalvas=ressalvas,
        resumo=resumo,
        aviso_legal=AVISO_LEGAL_CONSUMIDOR,
    )


__all__ = ["evaluate_anatel_telecom"]
