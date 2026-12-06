"""Regras determinísticas de transporte aéreo (Resolução ANAC nº 400/2016 e alterações 2026)."""

from __future__ import annotations

from decimal import Decimal

from direitos_br.core.citations import (
    AVISO_LEGAL_CONSUMIDOR,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.core.money import format_brl, quantize_brl
from direitos_br.domains.consumidor.models import AnacVooInput, AnacVooResult, ConsumidorStatus
from direitos_br.domains.consumidor.params import AnacParams, ConsumidorParams
from direitos_br.domains.consumidor.rules.jec import evaluate_jec_routing

_URL_ANAC_RES400 = "https://www.anac.gov.br/assuntos/legislacao/legislacao-1/resolucoes/2016/resolucao-no-400-13-12-2016"
_URL_CONSUMIDOR_GOV = "https://www.consumidor.gov.br/"


def _material_assistance_list(
    inp: AnacVooInput,
    anac: AnacParams,
) -> tuple[list[str], list[str]]:
    itens: list[str] = []
    notas: list[str] = []
    if inp.fechamento_fronteira_aeroporto:
        notas.append(
            "A assistência material pode ser suspensa em fechamento de fronteiras/aeroportos "
            "por determinação de autoridade (Res. ANAC nº 400/2016, art. 26, parágrafo único)."
        )
        return itens, notas

    if anac.assistencia_comunicacao_ativa:
        if inp.horas_espera >= Decimal(anac.assistencia_comunicacao_horas):
            itens.append("A partir de 1h: facilidades de comunicação (internet e ligações).")
    else:
        notas.append(
            "A Resolução ANAC nº 813/2026 (vigente desde 26/10/2026) revogou a faixa "
            "específica de comunicação após 1h, mantendo dever de aviso atualizado por canal "
            "digital (art. 20)."
        )

    if inp.horas_espera >= Decimal(anac.assistencia_alimentacao_horas):
        itens.append(
            "A partir de 2h: alimentação adequada (refeição, lanche ou crédito equivalente)."
        )

    if inp.horas_espera >= Decimal(anac.assistencia_hospedagem_horas):
        if inp.necessita_pernoite and not inp.no_domicilio:
            itens.append("A partir de 4h (com pernoite): hospedagem e traslado de ida e volta.")
        elif inp.necessita_pernoite and inp.no_domicilio:
            itens.append(
                "A partir de 4h no domicílio: transporte ida e volta entre aeroporto e residência."
            )

    if anac.reembolso_despesas_excepcional and itens:
        notas.append(
            "Caso a companhia comprove impossibilidade excepcional de fornecer assistência direta "
            "(art. 25-A/Res. 813), deve reembolsar os gastos comprovados do passageiro."
        )

    return itens, notas


def _anac_action_steps() -> list[ActionStep]:
    return [
        ActionStep(
            ordem=1,
            canal="Balcão / App da Companhia Aérea",
            acao=(
                "Exigir declaração por escrito da ocorrência, solicitar a assistência material "
                "e registrar protocolo ou comprovantes de gastos."
            ),
            documentos_sugeridos=[
                "Cartão de embarque ou bilhete",
                "Fotos do painel do voo e prints de avisos",
                "RIB/RIR para bagagem",
            ],
        ),
        ActionStep(
            ordem=2,
            canal="Consumidor.gov.br (canal monitorado pela ANAC)",
            acao="Protocolar reclamação formal caso assistência, reembolso ou compensação falhem.",
            documentos_sugeridos=["Comprovante da passagem", "Notas fiscais de despesas"],
            url_oficial=_URL_CONSUMIDOR_GOV,
        ),
        ActionStep(
            ordem=3,
            canal="Procon / Juizado Especial Cível / Defensoria Pública",
            acao="Ingressar com pedido de reembolso, indenização material ou reparação civil.",
            documentos_sugeridos=["Comprovantes de compromissos perdidos e recibos"],
        ),
    ]


def evaluate_anac_voo(
    inp: AnacVooInput,
    params: ConsumidorParams,
    *,
    salario_minimo: Decimal,
) -> AnacVooResult:
    """Avalia direitos do passageiro aéreo segundo a Resolução ANAC nº 400/2016."""
    anac = params.anac
    bag_limit_des = (
        anac.bagagem_limite_domestico_des
        if inp.tipo_voo == "domestico"
        else anac.bagagem_limite_internacional_des
    )
    bag_limit_brl = (
        quantize_brl(Decimal(bag_limit_des) * inp.cotacao_des_brl)
        if inp.cotacao_des_brl is not None
        else None
    )
    comp_des = 0
    comp_brl: Decimal | None = None
    reembolso_est = Decimal("0.00")
    assistencia: list[str] = []
    alternativas: list[str] = []
    direitos: list[str] = []
    prazos: list[StatutoryDeadline] = []
    ressalvas: list[str] = []
    citacoes: list[LegalCitation] = [
        LegalCitation(
            norma="Resolução ANAC nº 400/2016"
            + (
                " (redação Res. 813/2026 e 819/2026)"
                if anac.versao_regras != "res_400_2016_pre_813"
                else ""
            ),
            dispositivo="Arts. 11, 12, 17, 20 a 33",
            url_oficial=_URL_ANAC_RES400,
            resumo="Condições gerais de transporte aéreo, assistência, reembolso e bagagem.",
        )
    ]
    status = ConsumidorStatus.PRAZO_EXPIRADO_OU_NAO_APLICAVEL

    std_alternatives = [
        "Reacomodação gratuita em voo próprio ou de outra companhia no primeiro horário;",
        f"Reembolso integral da passagem em até {anac.reembolso_prazo_dias} dias;",
        "Execução do transporte por outra modalidade (quando aplicável).",
    ]

    if inp.tipo_ocorrencia == "atraso":
        assistencia, assist_notes = _material_assistance_list(inp, anac)
        ressalvas.extend(assist_notes)
        prazos.append(
            StatutoryDeadline(
                descricao="Prazo máximo para reembolso após solicitação do passageiro",
                prazo_quantidade=anac.reembolso_prazo_dias,
                unidade="dias_corridos",
                base_legal="Res. ANAC nº 400/2016, art. 29",
            )
        )
        if inp.horas_espera >= Decimal(anac.atraso_alternativas_horas):
            alternativas.extend(std_alternatives)
            reembolso_est = quantize_brl(inp.valor_passagem)
            status = (
                ConsumidorStatus.ELEGIVEL_COM_RESSALVAS
                if (inp.forca_maior_ou_clima or inp.fechamento_fronteira_aeroporto)
                else ConsumidorStatus.DIREITO_CONFIGURADO
            )
            direitos.extend(
                [
                    (
                        "Escolha entre reacomodação prioritária, reembolso integral ou "
                        "outro transporte."
                    ),
                    "Informação imediata e atualizada sobre o motivo e previsão de embarque.",
                ]
            )
            resumo = (
                f"Atraso de {inp.horas_espera}h (>= 4h): direito pleno às opções do art. 21 "
                "e assistência material aplicável."
            )
        elif assistencia:
            status = (
                ConsumidorStatus.ELEGIVEL_COM_RESSALVAS
                if inp.forca_maior_ou_clima
                else ConsumidorStatus.DIREITO_CONFIGURADO
            )
            direitos.append("Assistência material obrigatória conforme tempo de espera.")
            resumo = (
                f"Atraso de {inp.horas_espera}h: devida assistência material "
                "enquanto aguarda embarque."
            )
        else:
            status = ConsumidorStatus.PENDENTE_PRAZO_FORNECEDOR
            direitos.append(
                "Dever de informação clara e atualizada pela companhia aérea (art. 20)."
            )
            resumo = (
                f"Atraso de {inp.horas_espera}h: assistência material inicia nas faixas "
                "regulamentares (2h alimentação / 4h hospedagem); dever de informação já exigível."
            )
        if inp.forca_maior_ou_clima:
            ressalvas.append(
                "Em força maior/clima, a assistência material e o art. 21 continuam devidos "
                "(CBA art. 256 § 4º), mas eventual indenização extra depende de prova/análise "
                "judicial (arts. 25-A/25-B)."
            )

    elif inp.tipo_ocorrencia == "cancelamento":
        assistencia, assist_notes = _material_assistance_list(inp, anac)
        ressalvas.extend(assist_notes)
        alternativas.extend(std_alternatives)
        reembolso_est = quantize_brl(inp.valor_passagem)
        status = (
            ConsumidorStatus.ELEGIVEL_COM_RESSALVAS
            if (inp.forca_maior_ou_clima or inp.fechamento_fronteira_aeroporto)
            else ConsumidorStatus.DIREITO_CONFIGURADO
        )
        prazos.append(
            StatutoryDeadline(
                descricao="Prazo máximo para reembolso após solicitação do passageiro",
                prazo_quantidade=anac.reembolso_prazo_dias,
                unidade="dias_corridos",
                base_legal="Res. ANAC nº 400/2016, art. 29",
            )
        )
        direitos.append(
            "Cancelamento ativa imediatamente a escolha entre reacomodação, reembolso "
            "integral ou outro meio (art. 21), além da assistência material."
        )
        resumo = (
            "Voo cancelado: direito imediato às alternativas do art. 21 "
            f"(reembolso integral de {format_brl(reembolso_est)} em até "
            f"{anac.reembolso_prazo_dias} dias ou reacomodação)."
        )

    elif inp.tipo_ocorrencia == "pretericao":
        comp_des = (
            anac.pretericao_domestico_des
            if inp.tipo_voo == "domestico"
            else anac.pretericao_internacional_des
        )
        if inp.cotacao_des_brl is not None:
            comp_brl = quantize_brl(Decimal(comp_des) * inp.cotacao_des_brl)
        assistencia, assist_notes = _material_assistance_list(inp, anac)
        ressalvas.extend(assist_notes)
        alternativas.extend(std_alternatives)
        reembolso_est = quantize_brl(inp.valor_passagem)
        status = ConsumidorStatus.DIREITO_CONFIGURADO
        direitos.append(
            f"Compensação financeira imediata por preterição involuntária de {comp_des} DES "
            "(art. 24), sem prejuízo de reacomodação/reembolso e assistência material."
        )
        if comp_brl is not None:
            direitos.append(
                f"Equivalente informado pela cotação fornecida: {format_brl(comp_brl)}."
            )
        else:
            ressalvas.append(
                "Informe `cotacao_des_brl` (cotação BCB/FMI do DES no dia) para converter "
                f"{comp_des} DES em R$."
            )
        resumo = (
            f"Preterição de embarque ({inp.tipo_voo}): devida compensação imediata de "
            f"{comp_des} DES mais escolha do art. 21."
        )

    elif inp.tipo_ocorrencia == "alteracao_programada":
        tol = (
            anac.alteracao_tolerancia_domestico_min
            if inp.tipo_voo == "domestico"
            else anac.alteracao_tolerancia_internacional_min
        )
        aviso_tardio = inp.horas_aviso_previo_alteracao < Decimal(anac.alteracao_aviso_previo_horas)
        acima_tol = inp.minutos_alteracao_horario > tol
        if aviso_tardio or acima_tol:
            status = ConsumidorStatus.DIREITO_CONFIGURADO
            alternativas.extend(std_alternatives[:2])
            reembolso_est = quantize_brl(inp.valor_passagem)
            direitos.append(
                "Alteração superior à tolerância "
                f"({tol} min {inp.tipo_voo}) ou avisada com menos de "
                f"{anac.alteracao_aviso_previo_horas}h garante reacomodação ou reembolso integral."
            )
            resumo = (
                "Alteração programada dá direito a reacomodação sem custo ou reembolso "
                f"integral de {format_brl(reembolso_est)} (art. 12)."
            )
        else:
            direitos.append(
                f"Alteração avisada >= {anac.alteracao_aviso_previo_horas}h e dentro da "
                f"tolerância regulamentar de {tol} min."
            )
            resumo = "Alteração programada dentro dos limites de tolerância do art. 12."

    elif inp.tipo_ocorrencia == "desistencia_24h":
        prazos.append(
            StatutoryDeadline(
                descricao="Prazo para desistência sem ônus após recebimento do comprovante",
                prazo_quantidade=anac.desistencia_sem_onus_horas,
                unidade="horas",
                base_legal="Res. ANAC nº 400/2016, art. 11",
            )
        )
        if (
            inp.horas_desde_compra <= Decimal(anac.desistencia_sem_onus_horas)
            and inp.dias_antecedencia_compra >= anac.desistencia_antecedencia_minima_dias
        ):
            status = ConsumidorStatus.DIREITO_CONFIGURADO
            reembolso_est = quantize_brl(inp.valor_passagem)
            direitos.append(
                "Desistência sem qualquer multa (art. 11): reembolso integral em até 7 dias."
            )
            resumo = (
                f"Desistência em até 24h com compra >= 7d antes do voo: reembolso integral "
                f"de {format_brl(reembolso_est)} sem multa."
            )
        else:
            ressalvas.append(
                "Fora dos dois requisitos cumulativos do art. 11 (<= 24h da compra e voo "
                ">= 7 dias após a compra), aplicam-se regras tarifárias com devolução de taxas."
            )
            resumo = "Não preenche os requisitos cumulativos da regra gratuita de 24h/7d."

    elif inp.tipo_ocorrencia == "bagagem_extraviada":
        busca_dias = (
            anac.bagagem_busca_domestico_dias
            if inp.tipo_voo == "domestico"
            else anac.bagagem_busca_internacional_dias
        )
        prazos.extend(
            [
                StatutoryDeadline(
                    descricao=f"Prazo máximo de localização/restituição ({inp.tipo_voo})",
                    prazo_quantidade=busca_dias,
                    unidade="dias_corridos",
                    base_legal="Res. ANAC nº 400/2016, art. 32, § 2º",
                ),
                StatutoryDeadline(
                    descricao="Prazo de ressarcimento de despesas emergenciais / indenização",
                    prazo_quantidade=anac.bagagem_indenizacao_dias,
                    unidade="dias_corridos",
                    base_legal="Res. ANAC nº 400/2016, art. 33",
                ),
            ]
        )
        status = ConsumidorStatus.DIREITO_CONFIGURADO
        reembolso_est = quantize_brl(inp.despesas_emergenciais_bagagem)
        direitos.append(
            f"Ressarcimento de gastos emergenciais fora do domicílio em até "
            f"{anac.bagagem_ressarcimento_emergencial_dias} dias."
        )
        if inp.dias_bagagem_extraviada > busca_dias:
            direitos.append(
                f"Extravio superou {busca_dias} dias: caracterizado extravio definitivo, "
                f"cabendo indenização em até {anac.bagagem_indenizacao_dias} dias "
                f"(teto regulatório de {bag_limit_des} DES)."
            )
            if bag_limit_brl is not None:
                reembolso_est = max(reembolso_est, bag_limit_brl)
        else:
            direitos.append(
                f"Companhia tem até {busca_dias} dias para devolver a bagagem no endereço "
                "indicado (art. 32)."
            )
        if inp.fez_declaracao_especial_valor:
            ressalvas.append(
                "Declaração especial de valor eleva o teto indenizatório ao montante declarado."
            )
        resumo = (
            f"Bagagem extraviada ({inp.tipo_voo}): busca em até {busca_dias}d, despesas "
            f"emergenciais em {anac.bagagem_ressarcimento_emergencial_dias}d e teto de "
            f"{bag_limit_des} DES."
        )

    else:
        prazos.append(
            StatutoryDeadline(
                descricao="Prazo para protesto escrito por avaria ou violação de bagagem",
                prazo_quantidade=anac.bagagem_protesto_avaria_dias,
                unidade="dias_corridos",
                base_legal="Res. ANAC nº 400/2016, art. 33, § 4º",
            )
        )
        if inp.dias_desde_recebimento_bagagem <= anac.bagagem_protesto_avaria_dias:
            status = ConsumidorStatus.DIREITO_CONFIGURADO
            direitos.extend(
                [
                    "Protesto escrito tempestivo (<= 7 dias do recebimento).",
                    "Direito a reparo da avaria ou substituição equivalente ou indenização em 7d.",
                ]
            )
            resumo = (
                "Avaria/violação de bagagem dentro do prazo de protesto de "
                f"{anac.bagagem_protesto_avaria_dias} dias (teto {bag_limit_des} DES)."
            )
        else:
            ressalvas.append(
                "Prazo administrativo de protesto (7 dias) ultrapassado na Res. 400, sem "
                "prejuízo de eventual análise judicial com base no CDC caso haja prova do nexo."
            )
            resumo = (
                "Prazo regulatório de protesto de bagagem avariada (7 dias) ultrapassado "
                f"({inp.dias_desde_recebimento_bagagem}d)."
            )

    jec_ref = max(
        reembolso_est,
        comp_brl if comp_brl is not None else Decimal("0.00"),
        bag_limit_brl if bag_limit_brl is not None else Decimal("0.00"),
        quantize_brl(inp.valor_passagem),
    )

    return AnacVooResult(
        versao_parametros=params.meta.version,
        versao_regras_anac=anac.versao_regras,
        status=status,
        tipo_ocorrencia=inp.tipo_ocorrencia,
        assistencia_material=assistencia,
        alternativas_disponiveis=alternativas,
        compensacao_pretericao_des=comp_des,
        compensacao_pretericao_brl=comp_brl,
        limite_bagagem_des=bag_limit_des,
        limite_bagagem_brl=bag_limit_brl,
        reembolso_estimado_brl=reembolso_est,
        direitos_aplicaveis=direitos,
        prazos=prazos,
        citacoes=citacoes,
        passos_acao=_anac_action_steps(),
        juizado_especial=evaluate_jec_routing(
            jec_ref,
            salario_minimo=salario_minimo,
            jec_params=params.jec,
        ),
        ressalvas=ressalvas,
        resumo=resumo,
        aviso_legal=AVISO_LEGAL_CONSUMIDOR,
    )


__all__ = ["evaluate_anac_voo"]
