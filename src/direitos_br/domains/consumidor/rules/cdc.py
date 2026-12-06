"""Regras determinísticas do Código de Defesa do Consumidor (Lei nº 8.078/1990)."""

from __future__ import annotations

from decimal import Decimal

from direitos_br.core.citations import (
    AVISO_LEGAL_CONSUMIDOR,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.core.money import format_brl, quantize_brl
from direitos_br.domains.consumidor.models import CdcInput, CdcResult, ConsumidorStatus
from direitos_br.domains.consumidor.params import ConsumidorParams
from direitos_br.domains.consumidor.rules.jec import evaluate_jec_routing

_URL_CDC = "https://www.planalto.gov.br/ccivil_03/leis/l8078compilado.htm"
_URL_CONSUMIDOR_GOV = "https://www.consumidor.gov.br/"
_URL_STJ_TEMA_929 = (
    "https://scon.stj.jus.br/repetitivos/temas_repetitivos/"
    "pesquisa.jsp?cod_tema_final=929&cod_tema_inicial=929"
)


def _cdc_action_steps() -> list[ActionStep]:
    return [
        ActionStep(
            ordem=1,
            canal="SAC do Fornecedor",
            acao=(
                "Formalizar reclamação ou pedido de estorno/troca por escrito e guardar o "
                "número de protocolo e comprovantes fiscais."
            ),
            documentos_sugeridos=[
                "Nota fiscal ou comprovante de pagamento",
                "Prints da oferta, pedido e comunicações",
            ],
        ),
        ActionStep(
            ordem=2,
            canal="Consumidor.gov.br",
            acao="Registrar reclamação pública caso o fornecedor não resolva no primeiro contato.",
            documentos_sugeridos=["Comprovante de compra", "Protocolo de atendimento prévio"],
            url_oficial=_URL_CONSUMIDOR_GOV,
        ),
        ActionStep(
            ordem=3,
            canal="Procon / Juizado Especial Cível / Defensoria Pública",
            acao=(
                "Persistindo a recusa, acionar o Procon estadual/municipal ou ingressar no "
                "Juizado Especial Cível (sem advogado até 20 SM; até 40 SM com advogado)."
            ),
            documentos_sugeridos=["Dossiê cronológico", "Laudo ou ordem de serviço (se vício)"],
        ),
    ]


def evaluate_cdc(
    inp: CdcInput,
    params: ConsumidorParams,
    *,
    salario_minimo: Decimal,
) -> CdcResult:
    """Avalia direitos determinísticos do CDC (arts. 18, 20, 26, 39, 42, 49 e 50)."""
    cdc = params.cdc
    garantia_legal = (
        cdc.garantia_legal_duravel_dias if inp.bem_duravel else cdc.garantia_legal_nao_duravel_dias
    )
    garantia_total = garantia_legal + inp.garantia_contratual_dias
    direitos: list[str] = []
    prazos: list[StatutoryDeadline] = []
    citacoes: list[LegalCitation] = []
    ressalvas: list[str] = []
    valor_restituicao = Decimal("0.00")
    devolucao_dobro = False
    status = ConsumidorStatus.PRAZO_EXPIRADO_OU_NAO_APLICAVEL

    if inp.tipo_caso == "arrependimento":
        prazos.append(
            StatutoryDeadline(
                descricao="Prazo de desistência em compra fora do estabelecimento",
                prazo_quantidade=cdc.arrependimento_dias,
                unidade="dias_corridos",
                base_legal="CDC art. 49, caput",
            )
        )
        citacoes.append(
            LegalCitation(
                norma="Lei nº 8.078/1990 (CDC)",
                dispositivo="Art. 49, caput e parágrafo único",
                url_oficial=_URL_CDC,
                resumo=(
                    "Desistência imotivada em até 7 dias fora do estabelecimento com "
                    "devolução imediata de todos os valores pagos, inclusive frete."
                ),
            )
        )
        if not inp.compra_fora_estabelecimento:
            resumo = (
                "Compra presencial em loja física não gera direito legal automático de "
                "arrependimento em 7 dias (art. 49 do CDC)."
            )
            ressalvas.append(
                "Em loja física, a troca sem defeito depende de política da loja; havendo "
                "defeito, aplicam-se as garantias dos arts. 18 e 26 do CDC."
            )
        elif inp.dias_desde_recebimento_ou_assinatura <= cdc.arrependimento_dias:
            status = ConsumidorStatus.DIREITO_CONFIGURADO
            valor_restituicao = quantize_brl(inp.valor_pago + inp.valor_frete)
            direitos.extend(
                [
                    "Cancelamento unilateral sem justificativa e sem multa ou retenção.",
                    "Restituição integral e imediata do valor pago mais frete de envio.",
                    "Custos de logística reversa (devolução do item) correm por conta do vendedor.",
                ]
            )
            resumo = (
                f"Direito de arrependimento configurado ({inp.dias_desde_recebimento_ou_assinatura}"
                f"/{cdc.arrependimento_dias} dias): restituição integral estimada de "
                f"{format_brl(valor_restituicao)}."
            )
        else:
            ressalvas.append(
                "Prazo legal de 7 dias corridos ultrapassado; caso haja defeito, verifique as "
                "regras de vício (art. 18 ou 20 do CDC)."
            )
            resumo = (
                f"Prazo de arrependimento de {cdc.arrependimento_dias} dias expirado "
                f"({inp.dias_desde_recebimento_ou_assinatura} dias decorridos)."
            )

    elif inp.tipo_caso == "vicio_produto":
        prazos.extend(
            [
                StatutoryDeadline(
                    descricao="Garantia legal + contratual complementar (art. 26 e art. 50 CDC)",
                    prazo_quantidade=garantia_total,
                    unidade="dias_corridos",
                    base_legal="CDC arts. 26 e 50",
                ),
                StatutoryDeadline(
                    descricao="Prazo máximo para o fornecedor sanar vício não essencial",
                    prazo_quantidade=cdc.prazo_sanar_vicio_produto_dias,
                    unidade="dias_corridos",
                    base_legal="CDC art. 18, § 1º",
                ),
            ]
        )
        citacoes.extend(
            [
                LegalCitation(
                    norma="Lei nº 8.078/1990 (CDC)",
                    dispositivo="Art. 18, caput, §§ 1º e 3º",
                    url_oficial=_URL_CDC,
                    resumo=(
                        "Responsabilidade solidária entre fabricante e loja; após 30 dias "
                        "sem solução (ou de imediato se produto essencial), cabe troca, "
                        "restituição corrigida ou abatimento."
                    ),
                ),
                LegalCitation(
                    norma="Lei nº 8.078/1990 (CDC)",
                    dispositivo="Art. 26, I, II e § 3º; art. 50",
                    url_oficial=_URL_CDC,
                    resumo=(
                        "Decadência de 30d (não duráveis) ou 90d (duráveis), contada da "
                        "evidenciação em vício oculto; garantia contratual soma-se à legal."
                    ),
                ),
            ]
        )
        dentro_prazo = (
            inp.dias_desde_constatacao_vicio <= garantia_legal
            if inp.vicio_oculto
            else inp.dias_desde_recebimento_ou_assinatura <= garantia_total
        )
        if not dentro_prazo:
            resumo = (
                "Prazo decadencial/garantia informado está ultrapassado "
                f"(garantia total considerada: {garantia_total} dias)."
            )
            ressalvas.append(
                "A reclamação comprovada perante o fornecedor obsta a decadência até "
                "resposta negativa inequívoca (art. 26, § 2º, I, CDC)."
            )
        elif inp.produto_essencial or inp.dias_em_reparo > cdc.prazo_sanar_vicio_produto_dias:
            status = ConsumidorStatus.DIREITO_CONFIGURADO
            valor_restituicao = quantize_brl(inp.valor_pago)
            motivo = (
                "produto essencial (art. 18, § 3º)"
                if inp.produto_essencial
                else f"reparo ultrapassou {cdc.prazo_sanar_vicio_produto_dias} dias (art. 18, § 1º)"
            )
            direitos.extend(
                [
                    "Substituição imediata do produto por outro da mesma espécie em perfeitas "
                    "condições;",
                    f"OU restituição imediata da quantia paga ({format_brl(valor_restituicao)}) "
                    "monetariamente atualizada;",
                    "OU abatimento proporcional do preço, à escolha exclusiva do consumidor.",
                ]
            )
            resumo = f"Direito imediato à escolha do consumidor ({motivo})."
        else:
            status = ConsumidorStatus.PENDENTE_PRAZO_FORNECEDOR
            direitos.append(
                "Garantia vigente: o fabricante/fornecedor tem até 30 dias corridos para "
                "sanar o vício gratuitamente (art. 18, § 1º, CDC)."
            )
            resumo = (
                f"Dentro da garantia ({garantia_total} dias); fornecedor no prazo de "
                f"{cdc.prazo_sanar_vicio_produto_dias} dias para reparo "
                f"({inp.dias_em_reparo}d decorridos)."
            )

    elif inp.tipo_caso == "vicio_servico":
        prazos.append(
            StatutoryDeadline(
                descricao="Prazo legal de reclamação por vício na prestação de serviço",
                prazo_quantidade=garantia_legal,
                unidade="dias_corridos",
                base_legal="CDC art. 26, I, II e § 3º",
            )
        )
        citacoes.append(
            LegalCitation(
                norma="Lei nº 8.078/1990 (CDC)",
                dispositivo="Art. 20, caput, I, II e III",
                url_oficial=_URL_CDC,
                resumo=(
                    "Vício de qualidade de serviço dá escolha imediata entre reexecução "
                    "sem custo, restituição corrigida ou abatimento proporcional."
                ),
            )
        )
        dias_ref = (
            inp.dias_desde_constatacao_vicio
            if inp.vicio_oculto
            else inp.dias_desde_recebimento_ou_assinatura
        )
        if dias_ref <= garantia_legal + inp.garantia_contratual_dias:
            status = ConsumidorStatus.DIREITO_CONFIGURADO
            valor_restituicao = quantize_brl(inp.valor_pago)
            direitos.extend(
                [
                    "Reexecução do serviço sem custo adicional;",
                    f"OU restituição imediata de {format_brl(valor_restituicao)} atualizada;",
                    "OU abatimento proporcional do preço (sem regra de espera de 30 dias).",
                ]
            )
            resumo = "Vício de serviço dentro do prazo legal: escolha imediata prevista no art. 20."
        else:
            resumo = (
                "Prazo decadencial para reclamação de vício aparente/constatado expirado "
                f"({dias_ref}/{garantia_legal + inp.garantia_contratual_dias} dias)."
            )
            ressalvas.append(
                "Danos materiais/acidentes de consumo têm prazo prescricional de 5 anos "
                "(art. 27 do CDC)."
            )

    else:
        citacoes.extend(
            [
                LegalCitation(
                    norma="Lei nº 8.078/1990 (CDC)",
                    dispositivo="Art. 42, parágrafo único",
                    url_oficial=_URL_CDC,
                    resumo=(
                        "Repetição em dobro do valor indevidamente cobrado e pago pelo "
                        "consumidor, acrescido de juros e correção, salvo engano justificável."
                    ),
                ),
                LegalCitation(
                    norma="STJ - Corte Especial",
                    dispositivo="EAREsp 676.608/RS (Tema Repetitivo 929)",
                    url_oficial=_URL_STJ_TEMA_929,
                    resumo=(
                        "Dispensa prova de má-fé para devolução em dobro quando a cobrança "
                        "indevida violar a boa-fé objetiva."
                    ),
                ),
            ]
        )
        if inp.servico_nao_solicitado:
            citacoes.append(
                LegalCitation(
                    norma="Lei nº 8.078/1990 (CDC)",
                    dispositivo="Art. 39, inciso III e parágrafo único",
                    url_oficial=_URL_CDC,
                    resumo=(
                        "Serviço ou produto sem solicitação prévia equipara-se a amostra grátis."
                    ),
                )
            )
            direitos.append(
                "Serviço/item não solicitado equipara-se a amostra grátis, sem obrigação de pagar."
            )

        if inp.ja_pagou_cobranca_indevida:
            if inp.engano_justificavel:
                status = ConsumidorStatus.ELEGIVEL_COM_RESSALVAS
                devolucao_dobro = False
                valor_restituicao = quantize_brl(inp.valor_cobrado_indevidamente)
                direitos.append(
                    f"Restituição simples estimada de {format_brl(valor_restituicao)} "
                    "(exceção do engano justificável)."
                )
                resumo = (
                    "Cobrança indevida paga com alegação de engano justificável: restituição "
                    f"simples de {format_brl(valor_restituicao)}."
                )
                ressalvas.append(
                    "Caso o fornecedor não comprove engano justificável, aplica-se a dobra "
                    "pelo EAREsp 676.608/RS."
                )
            else:
                status = ConsumidorStatus.DIREITO_CONFIGURADO
                devolucao_dobro = True
                mult = Decimal(cdc.multiplicador_cobranca_indevida)
                valor_restituicao = quantize_brl(inp.valor_cobrado_indevidamente * mult)
                direitos.append(
                    f"Devolução em dobro do valor pago em excesso: {format_brl(valor_restituicao)} "
                    "+ juros e correção monetária (não exige prova de má-fé)."
                )
                resumo = (
                    f"Devolução em dobro configurada (art. 42 CDC): estimativa de "
                    f"{format_brl(valor_restituicao)}."
                )
        else:
            status = ConsumidorStatus.DIREITO_CONFIGURADO
            direitos.append(
                "Cancelamento imediato da cobrança indevida e proibição de negativação."
            )
            ressalvas.append(
                "A devolução em dobro exige pagamento efetivo pelo consumidor; sem pagamento, "
                "cabe cancelamento da fatura e eventual reparação se houver negativação."
            )
            resumo = "Cobrança indevida ainda não paga: direito à anulação imediata sem dobra."

    jec_ref = (
        valor_restituicao if valor_restituicao > Decimal("0.00") else quantize_brl(inp.valor_pago)
    )
    if jec_ref == Decimal("0.00") and inp.valor_cobrado_indevidamente > Decimal("0.00"):
        jec_ref = quantize_brl(inp.valor_cobrado_indevidamente)

    return CdcResult(
        versao_parametros=params.meta.version,
        status=status,
        tipo_caso=inp.tipo_caso,
        valor_restituicao_estimado=valor_restituicao,
        devolucao_em_dobro=devolucao_dobro,
        prazo_garantia_total_dias=garantia_total,
        prazo_sanar_vicio_dias=cdc.prazo_sanar_vicio_produto_dias,
        direitos_aplicaveis=direitos,
        prazos=prazos,
        citacoes=citacoes,
        passos_acao=_cdc_action_steps(),
        juizado_especial=evaluate_jec_routing(
            jec_ref,
            salario_minimo=salario_minimo,
            jec_params=params.jec,
        ),
        ressalvas=ressalvas,
        resumo=resumo,
        aviso_legal=AVISO_LEGAL_CONSUMIDOR,
    )


__all__ = ["evaluate_cdc"]
