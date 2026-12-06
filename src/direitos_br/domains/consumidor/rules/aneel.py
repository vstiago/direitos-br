"""Regras determinísticas de energia elétrica (Resolução Normativa ANEEL nº 1.000/2021)."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from direitos_br.core.citations import (
    AVISO_LEGAL_CONSUMIDOR,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.core.money import quantize_brl
from direitos_br.domains.consumidor.models import (
    AneelEnergiaInput,
    AneelEnergiaResult,
    ConsumidorStatus,
)
from direitos_br.domains.consumidor.params import ConsumidorParams
from direitos_br.domains.consumidor.rules.jec import evaluate_jec_routing

_URL_ANEEL_REN1000 = "https://www2.aneel.gov.br/cedoc/ren20211000.html"
_URL_ANEEL_OUVIDORIA = "https://www.gov.br/aneel/pt-br/canais_atendimento/ouvidoria"
_URL_CONSUMIDOR_GOV = "https://www.consumidor.gov.br/"


def _aneel_action_steps() -> list[ActionStep]:
    return [
        ActionStep(
            ordem=1,
            canal="Atendimento da Distribuidora (SAC / Portal / PID)",
            acao=(
                "Protocolar a ocorrência na distribuidora informando data/hora aproximada do "
                "evento e os equipamentos ou períodos afetados (sem enviar dados sensíveis)."
            ),
            documentos_sugeridos=[
                "Número de protocolo",
                "Fotos, laudos e até 2 orçamentos (se PID em oficina não credenciada)",
            ],
        ),
        ActionStep(
            ordem=2,
            canal="Ouvidoria da Distribuidora e Ouvidoria ANEEL (167)",
            acao=(
                "Recorrer à Ouvidoria da distribuidora e registrar demanda na ANEEL (167) caso "
                "haja negativa imotivada ou estouro de prazo."
            ),
            documentos_sugeridos=[
                "Protocolo do pedido inicial",
                "Resposta formal da distribuidora",
            ],
            url_oficial=_URL_ANEEL_OUVIDORIA,
        ),
        ActionStep(
            ordem=3,
            canal="Consumidor.gov.br / Procon / Juizado Especial Cível",
            acao="Acionar vias de defesa do consumidor ou JEC para ressarcimento ou danos extras.",
            documentos_sugeridos=["Faturas, notas fiscais e comprovantes de reparo"],
            url_oficial=_URL_CONSUMIDOR_GOV,
        ),
    ]


def evaluate_aneel_energia(
    inp: AneelEnergiaInput,
    params: ConsumidorParams,
    *,
    salario_minimo: Decimal,
) -> AneelEnergiaResult:
    """Avalia PID, compensação por falta de energia e corte/religação na ANEEL REN 1.000/2021."""
    aneel = params.aneel
    prazo_vistoria_qtd = 0
    prazo_vistoria_unid: Literal["horas", "dias_corridos", "dias_uteis"] = "dias_corridos"
    prazo_resp = 0
    prazo_pag = aneel.pid_pagamento_apos_deferimento_dias_corridos
    comp_fatura = False
    prazo_relig = (
        aneel.religacao_normal_urbana_horas
        if inp.zona == "urbana"
        else aneel.religacao_normal_rural_horas
    )
    relig_gratuita = False
    direitos: list[str] = []
    prazos: list[StatutoryDeadline] = []
    ressalvas: list[str] = []
    citacoes: list[LegalCitation] = [
        LegalCitation(
            norma="Resolução Normativa ANEEL nº 1.000/2021",
            dispositivo="Arts. 362 e 599 a 622 (esp. art. 620)",
            url_oficial=_URL_ANEEL_REN1000,
            resumo=(
                "Responsabilidade objetiva da distribuidora por danos elétricos (PID), "
                "prazos de vistoria/resposta/pagamento, compensação DIC/FIC/DMIC e religação."
            ),
        )
    ]
    status = ConsumidorStatus.PRAZO_EXPIRADO_OU_NAO_APLICAVEL

    if inp.tipo_ocorrencia == "dano_eletrico_pid":
        if inp.equipamento_refrigeracao_ou_medicamento:
            prazo_vistoria_qtd = aneel.pid_vistoria_refrigeracao_dias_uteis
            prazo_vistoria_unid = "dias_uteis"
        else:
            prazo_vistoria_qtd = aneel.pid_vistoria_geral_dias_corridos
            prazo_vistoria_unid = "dias_corridos"

        prazo_resp = (
            aneel.pid_resposta_ate_90d_dias_corridos
            if inp.dias_desde_dano <= aneel.pid_trilha_rapida_dias
            else aneel.pid_resposta_apos_90d_dias_corridos
        )
        prazos.extend(
            [
                StatutoryDeadline(
                    descricao="Prazo máximo para protocolar pedido de ressarcimento (PID)",
                    prazo_quantidade=aneel.pid_prazo_solicitacao_anos,
                    unidade="anos",
                    base_legal="REN ANEEL nº 1.000/2021, art. 600",
                ),
                StatutoryDeadline(
                    descricao="Prazo de vistoria ou retirada do equipamento pela distribuidora",
                    prazo_quantidade=prazo_vistoria_qtd,
                    unidade=prazo_vistoria_unid,
                    base_legal="REN ANEEL nº 1.000/2021, art. 613",
                ),
                StatutoryDeadline(
                    descricao="Prazo para resultado da análise após vistoria ou pedido",
                    prazo_quantidade=prazo_resp,
                    unidade="dias_corridos",
                    base_legal="REN ANEEL nº 1.000/2021, art. 616",
                ),
                StatutoryDeadline(
                    descricao="Prazo de pagamento, conserto ou substituição após deferimento",
                    prazo_quantidade=prazo_pag,
                    unidade="dias_corridos",
                    base_legal="REN ANEEL nº 1.000/2021, art. 618",
                ),
            ]
        )

        if inp.dias_desde_dano <= aneel.pid_prazo_solicitacao_dias:
            status = ConsumidorStatus.DIREITO_CONFIGURADO
            trilha = (
                "trilha rápida <= 90d"
                if inp.dias_desde_dano <= aneel.pid_trilha_rapida_dias
                else "trilha > 90d até 5 anos"
            )
            direitos.extend(
                [
                    f"Pedido administrativo (PID) tempestivo ({trilha}): resposta em até "
                    f"{prazo_resp} dias corridos.",
                    f"Vistoria gratuita em até {prazo_vistoria_qtd} "
                    f"{'dia útil' if prazo_vistoria_unid == 'dias_uteis' else 'dias corridos'} "
                    "(não pode cobrar nem reagendar unilateralmente se faltar).",
                    (
                        "A distribuidora pode exigir no máximo "
                        f"{aneel.pid_max_orcamentos_nao_credenciada} laudos/orçamentos de "
                        "oficina não credenciada (ou 1 de credenciada)."
                    ),
                    f"Deferido o pedido, ressarcimento por conserto, troca ou depósito em até "
                    f"{prazo_pag} dias.",
                ]
            )
            ressalvas.append(
                "O PID administrativo cobre o aparelho elétrico; prejuízos extras (alimentos "
                "estragados, medicamentos ou danos morais) exigem prova e via CDC/JEC."
            )
            resumo = (
                f"PID elegível ({trilha}): vistoria em {prazo_vistoria_qtd} "
                f"{'dia útil' if prazo_vistoria_unid == 'dias_uteis' else 'dias'}, resposta em "
                f"{prazo_resp}d e pagamento em {prazo_pag}d."
            )
        else:
            ressalvas.append(
                "Ultrapassado o prazo de 5 anos (1.825 dias) para pedido administrativo PID."
            )
            resumo = f"Prazo de 5 anos para PID expirado ({inp.dias_desde_dano} dias)."

    elif inp.tipo_ocorrencia == "interrupcao_continuidade":
        gatilho_emerg = (
            aneel.emergencia_compensacao_urbana_horas
            if inp.zona == "urbana"
            else aneel.emergencia_compensacao_rural_horas
        )
        prazos.append(
            StatutoryDeadline(
                descricao="Prazo para crédito automático na fatura após apuração mensal",
                prazo_quantidade=aneel.compensacao_fatura_meses,
                unidade="meses",
                base_legal="REN ANEEL nº 1.000/2021 e PRODIST Módulo 8",
            )
        )
        superou_emergencia = inp.horas_sem_energia > Decimal(gatilho_emerg)
        if inp.origem_externa_distribuicao:
            comp_fatura = False
            status = ConsumidorStatus.PRAZO_EXPIRADO_OU_NAO_APLICAVEL
            ressalvas.append(
                "Interrupções com origem externa comprovada ao sistema de distribuição são "
                "expurgadas do cálculo automático de compensação DIC/FIC/DMIC."
            )
            resumo = (
                "Interrupção de origem externa ao sistema de distribuição não gera compensação "
                "automática regulatória na fatura."
            )
        elif inp.violou_limite_dic_fic_dmic or superou_emergencia:
            comp_fatura = True
            status = ConsumidorStatus.DIREITO_CONFIGURADO
            direitos.extend(
                [
                    "Compensação financeira automática em crédito na fatura de energia em até "
                    f"{aneel.compensacao_fatura_meses} meses após o período de apuração.",
                    f"Gatilho emergencial vigente desde 01/01/2026: interrupção acima de "
                    f"{gatilho_emerg}h na área {inp.zona}.",
                ]
            )
            ressalvas.append(
                "O valor exato do crédito depende da EUSD (encargo de uso) individual da unidade "
                "e da apuração de indicadores DIC/FIC/DMIC/DICRI pela distribuidora."
            )
            resumo = (
                "Compensação automática em fatura cabível (crédito em até "
                f"{aneel.compensacao_fatura_meses} meses)."
            )
        else:
            status = ConsumidorStatus.PENDENTE_PRAZO_FORNECEDOR
            direitos.append(
                f"Compensação automática por emergência aplica-se acima de {gatilho_emerg}h "
                f"em área {inp.zona}, ou quando violados os limites mensais de DIC/FIC/DMIC."
            )
            resumo = (
                f"Interrupção de {inp.horas_sem_energia}h abaixo do gatilho emergencial "
                f"({gatilho_emerg}h {inp.zona}) sem violação informada de DIC/FIC/DMIC."
            )

    elif inp.tipo_ocorrencia == "corte_indevido":
        prazo_relig = aneel.religacao_corte_indevido_horas
        relig_gratuita = True
        comp_fatura = True
        status = ConsumidorStatus.DIREITO_CONFIGURADO
        prazos.append(
            StatutoryDeadline(
                descricao="Prazo máximo para religação em suspensão indevida do fornecimento",
                prazo_quantidade=prazo_relig,
                unidade="horas",
                base_legal="REN ANEEL nº 1.000/2021, art. 362, I",
            )
        )
        direitos.extend(
            [
                f"Religação obrigatória em até {prazo_relig} horas a partir da constatação.",
                "Proibição absoluta de cobrar taxa de religação (religação gratuita).",
                "Compensação financeira automática na fatura pela suspensão indevida.",
            ]
        )
        resumo = (
            f"Corte indevido: religação gratuita em até {prazo_relig} horas e crédito de "
            "compensação na fatura (art. 362 REN 1.000)."
        )

    else:
        prazo_relig = (
            aneel.religacao_normal_urbana_horas
            if inp.zona == "urbana"
            else aneel.religacao_normal_rural_horas
        )
        prazos.append(
            StatutoryDeadline(
                descricao=f"Prazo máximo para religação normal ({inp.zona})",
                prazo_quantidade=prazo_relig,
                unidade="horas",
                base_legal="REN ANEEL nº 1.000/2021, art. 362, IV e V",
            )
        )
        if inp.horas_desde_pedido_religacao > Decimal(prazo_relig):
            comp_fatura = True
            status = ConsumidorStatus.DIREITO_CONFIGURADO
            direitos.extend(
                [
                    f"Prazo regulamentar de religação ({prazo_relig}h em área {inp.zona}) "
                    "ultrapassado.",
                    "Direito à religação imediata e compensação automática em fatura pelo atraso.",
                ]
            )
            resumo = (
                f"Religação atrasada ({inp.horas_desde_pedido_religacao}h > {prazo_relig}h "
                f"{inp.zona}): cabe compensação automática na fatura."
            )
        else:
            status = ConsumidorStatus.PENDENTE_PRAZO_FORNECEDOR
            direitos.append(
                f"Distribuidora ainda dentro do prazo regulamentar de {prazo_relig}h "
                f"para religação em área {inp.zona}."
            )
            resumo = (
                f"Pedido de religação dentro do prazo de {prazo_relig}h "
                f"({inp.horas_desde_pedido_religacao}h decorridas)."
            )

    jec_ref = (
        quantize_brl(inp.valor_estimado_dano) if inp.valor_estimado_dano > Decimal("0.00") else None
    )

    return AneelEnergiaResult(
        versao_parametros=params.meta.version,
        status=status,
        tipo_ocorrencia=inp.tipo_ocorrencia,
        prazo_vistoria_quantidade=prazo_vistoria_qtd,
        prazo_vistoria_unidade=prazo_vistoria_unid,
        prazo_resposta_dias=prazo_resp,
        prazo_ressarcimento_dias=prazo_pag,
        compensacao_fatura_cabivel=comp_fatura,
        prazo_religacao_horas=prazo_relig,
        religacao_gratuita=relig_gratuita,
        direitos_aplicaveis=direitos,
        prazos=prazos,
        citacoes=citacoes,
        passos_acao=_aneel_action_steps(),
        juizado_especial=evaluate_jec_routing(
            jec_ref,
            salario_minimo=salario_minimo,
            jec_params=params.jec,
        ),
        ressalvas=ressalvas,
        resumo=resumo,
        aviso_legal=AVISO_LEGAL_CONSUMIDOR,
    )


__all__ = ["evaluate_aneel_energia"]
