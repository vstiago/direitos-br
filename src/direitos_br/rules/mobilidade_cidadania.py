"""Regras deterministicas de Mobilidade (ANTT), Transito (CTB) e Prioridades/Meia-Entrada."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from direitos_br.core.citations import (
    AVISO_LEGAL_MOBILIDADE_CIDADANIA,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.models import (
    OnibusAnttInput,
    OnibusAnttResult,
    PrioridadesMeiaEntradaInput,
    PrioridadesMeiaEntradaResult,
    TransitoCtbInput,
    TransitoCtbResult,
)
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl, quantize_brl

ZERO = Decimal("0.00")
CEM = Decimal("100")

URL_ANTT_RES_6033 = (
    "https://www.gov.br/antt/pt-br/assuntos/passageiros/novo-marco-regulatorio-do-trip"
)
URL_ANTT_OUVIDORIA = "https://www.gov.br/antt/pt-br/canais_atendimento/ouvidoria"
URL_LEI_11975 = "https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2009/lei/l11975.htm"
URL_LEI_8899 = "https://www.planalto.gov.br/ccivil_03/leis/l8899.htm"
URL_CTB = "https://www.planalto.gov.br/ccivil_03/leis/l9503compilado.htm"
URL_SNE = "https://www.gov.br/transportes/pt-br/assuntos/transito/conteudo-senatran/sne"
URL_LEI_10048 = "https://www.planalto.gov.br/ccivil_03/leis/l10048.htm"
URL_LEI_14626 = "https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2023/lei/l14626.htm"
URL_LEI_10741 = "https://www.planalto.gov.br/ccivil_03/leis/2003/l10.741.htm"
URL_LEI_12933 = "https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2013/lei/l12933.htm"
URL_LEI_13146 = "https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2015/lei/l13146.htm"
URL_CPC = "https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2015/lei/l13105.htm"
URL_LEI_9784 = "https://www.planalto.gov.br/ccivil_03/leis/l9784.htm"
URL_CONSUMIDOR_GOV = "https://www.consumidor.gov.br/"
URL_JEC_CNJ = "https://www.cnj.jus.br/programas-e-acoes/juizados-especiais/"


def evaluate_onibus_antt(
    data: OnibusAnttInput,
    params: StatutoryParams,
    reference_date: date,
) -> OnibusAnttResult:
    """Avalia gratuidade/meia, cancelamento, atraso e bagagem interestadual (ANTT)."""
    cfg = params.onibus_antt
    sm = params.salario_minimo.valor
    tarifa = quantize_brl(data.valor_tarifa)

    teto_jec_sem = quantize_brl(sm * Decimal(params.inquilinato.jec_sem_advogado_sm))
    teto_jec_com = quantize_brl(sm * Decimal(params.inquilinato.jec_com_advogado_sm))

    alertas: list[str] = []
    direito_gratuidade = False
    direito_meia = False

    if data.perfil_passageiro == "crianca_ate_5":
        if data.idade_anos <= cfg.crianca_colo_idade_max_anos:
            direito_gratuidade = True
            alertas.append(
                "Crianca ate 5 anos (6 anos incompletos) viaja gratuitamente no colo, sem ocupar "
                "poltrona propria (Res. ANTT no 6.033/2023)."
            )
        else:
            alertas.append(
                "A partir dos 6 anos completos, e obrigatoria a aquisicao de passagem em poltrona."
            )
    elif data.perfil_passageiro == "idoso_60_mais":
        teto_renda_idoso = quantize_brl(sm * cfg.idoso_renda_max_sm)
        if data.idade_anos < cfg.idoso_idade_min_anos:
            alertas.append("Gratuidade de idoso exige idade igual ou superior a 60 anos.")
        elif data.renda_referencia_mensal > teto_renda_idoso:
            alertas.append(
                f"Renda individual ({format_brl(data.renda_referencia_mensal)}) supera o teto "
                f"legal de 2 SM ({format_brl(teto_renda_idoso)}) para gratuidade interestadual."
            )
        elif not data.servico_convencional:
            alertas.append(
                "Gratuidade (2 vagas) e desconto minimo de 50% do Estatuto da Pessoa Idosa "
                "aplicam-se ao servico convencional interestadual aprovado pela ANTT."
            )
        elif not data.vagas_gratuitas_esgotadas:
            direito_gratuidade = True
        else:
            direito_meia = True
            alertas.append(
                "Com as 2 vagas gratuitas esgotadas no servico convencional, o Estatuto da Pessoa "
                "Idosa garante desconto minimo de 50% na passagem (art. 40, II, Lei 10.741/2003)."
            )
    elif data.perfil_passageiro == "id_jovem":
        teto_renda_jovem = quantize_brl(sm * cfg.id_jovem_renda_familiar_max_sm)
        idade_ok = cfg.id_jovem_idade_min_anos <= data.idade_anos <= cfg.id_jovem_idade_max_anos
        if not idade_ok:
            alertas.append("ID Jovem atende jovens de 15 a 29 anos completos.")
        elif not data.cadunico_ativo:
            alertas.append("ID Jovem exige inscricao ativa e atualizada no CadUnico.")
        elif data.renda_referencia_mensal > teto_renda_jovem:
            alertas.append(
                f"Renda familiar ({format_brl(data.renda_referencia_mensal)}) supera o limite de "
                f"2 SM ({format_brl(teto_renda_jovem)}) do Decreto no 8.537/2015."
            )
        elif not data.servico_convencional:
            alertas.append(
                "Vagas do ID Jovem (2 gratuitas + 2 com 50%) aplicam-se somente ao servico "
                "convencional interestadual (Res. ANTT no 5.063/2016)."
            )
        elif not data.vagas_gratuitas_esgotadas:
            direito_gratuidade = True
        else:
            direito_meia = True
            alertas.append(
                "Apos preenchidas as 2 vagas gratuitas, o Decreto no 8.537/2015 assegura 2 vagas "
                "com 50% de desconto na tarifa no servico convencional."
            )
    elif data.perfil_passageiro == "pcd_passe_livre":
        teto_pcd = quantize_brl(sm)
        if not data.cadunico_ativo:
            alertas.append(
                "Passe Livre PcD exige comprovacao de carência (ate 1 SM per capita via CadUnico "
                "ou API de renda do INSS)."
            )
        elif data.renda_referencia_mensal > teto_pcd:
            alertas.append(
                f"Renda per capita ({format_brl(data.renda_referencia_mensal)}) acima do teto "
                f"legal de 1 SM ({format_brl(teto_pcd)}) para o Passe Livre Federal."
            )
        elif not data.servico_convencional:
            alertas.append(
                "Passe Livre Federal (Lei no 8.899/1994) aplica-se ao servico convencional."
            )
        elif not data.vagas_gratuitas_esgotadas:
            direito_gratuidade = True
        else:
            alertas.append(
                "No Passe Livre PcD nao ha cota fixa de 50%: se as vagas reservadas estiverem "
                "ocupadas, a empresa deve emitir em outro horario/viagem convencional."
            )

    if direito_gratuidade:
        percentual_desc = Decimal("100.00")
        valor_passagem_estimado = ZERO
    elif direito_meia:
        percentual_desc = cfg.idoso_desconto_excedente_pct
        valor_passagem_estimado = quantize_brl(tarifa * (CEM - percentual_desc) / CEM)
    else:
        percentual_desc = ZERO
        valor_passagem_estimado = tarifa

    if (
        data.perfil_passageiro in ("idoso_60_mais", "id_jovem", "pcd_passe_livre")
        and data.horas_antes_embarque < Decimal(cfg.antecedencia_reserva_gratuidade_horas)
        and data.cenario == "gratuidade_desconto"
    ):
        alertas.append(
            f"O pedido de gratuidade deve ser feito com pelo menos "
            f"{cfg.antecedencia_reserva_gratuidade_horas}h de antecedencia da partida inicial; "
            f"no embarque, compareca ate {cfg.antecedencia_embarque_gratuidade_min} minutos antes."
        )

    pode_cancelar_com_reembolso = data.horas_antes_embarque >= Decimal(
        cfg.antecedencia_cancelamento_horas
    )
    if pode_cancelar_com_reembolso:
        multa_max_pct = ZERO if data.compra_online_ate_7d else cfg.multa_cancelamento_max_pct
        valor_multa_maxima = quantize_brl(tarifa * multa_max_pct / CEM)
        valor_reembolso_estimado = quantize_brl(tarifa - valor_multa_maxima)
    else:
        multa_max_pct = cfg.multa_remarcacao_pos_prazo_max_pct
        valor_multa_maxima = quantize_brl(tarifa * multa_max_pct / CEM)
        valor_reembolso_estimado = ZERO
        if data.cenario == "cancelamento_remarcacao":
            alertas.append(
                f"Com menos de {cfg.antecedencia_cancelamento_horas}h antes do embarque nao ha "
                f"reembolso automatico pela regra ANTT, mas o bilhete segue valido por "
                f"{cfg.validade_bilhete_meses} meses para remarcacao no mesmo itinerario (multa "
                f"maxima de {cfg.multa_remarcacao_pos_prazo_max_pct}%)."
            )

    if data.compra_online_ate_7d and not pode_cancelar_com_reembolso:
        alertas.append(
            "Para compra fora da agencia ha ate 7 dias, invoque o direito de arrependimento "
            "(CDC art. 49) antes da partida; apos perder o embarque, viações aplicam a regra ANTT."
        )

    direito_reacomodacao = data.horas_atraso > Decimal(cfg.atraso_reacomodacao_horas)
    direito_alimentacao = data.horas_atraso > Decimal(cfg.atraso_assistencia_alimentacao_horas)
    direito_hospedagem = direito_alimentacao and data.pernoite_necessario

    excesso_kg = (
        int(data.peso_bagageiro_kg - Decimal(cfg.bagagem_bagageiro_max_kg))
        if data.peso_bagageiro_kg > Decimal(cfg.bagagem_bagageiro_max_kg)
        else 0
    )
    valor_excesso_bagagem = quantize_brl(
        (tarifa * Decimal(excesso_kg) * cfg.bagagem_excesso_pct_tarifa_por_kg) / CEM
    )

    if data.peso_porta_embrulhos_kg > Decimal(cfg.bagagem_porta_embrulhos_max_kg):
        alertas.append(
            f"Bagagem de mao ({data.peso_porta_embrulhos_kg} kg) acima do limite padrao de "
            f"{cfg.bagagem_porta_embrulhos_max_kg} kg no porta-embrulhos."
        )
    if data.equipamento_locomocao_pcd:
        alertas.append(
            "Cadeira de rodas e equipamentos indispensaveis a locomocao PcD devem ser "
            "transportados gratuitamente pela empresa, sem descontar da franquia de 30 kg."
        )

    if data.ocorrencia_bagagem == "dano_parcial":
        teto_indenizacao = quantize_brl(
            cfg.umrp_valor_brl * Decimal(cfg.indenizacao_dano_parcial_umrp)
        )
    elif data.ocorrencia_bagagem == "dano_integral_extravio":
        teto_indenizacao = quantize_brl(cfg.umrp_valor_brl * Decimal(cfg.indenizacao_extravio_umrp))
    else:
        teto_indenizacao = ZERO

    val_declarado = quantize_brl(data.valor_bagagem_declarado)
    if data.ocorrencia_bagagem == "nenhuma":
        valor_indenizacao_ref = ZERO
    elif val_declarado > ZERO:
        valor_indenizacao_ref = val_declarado
    else:
        valor_indenizacao_ref = teto_indenizacao

    status_enq: Literal["direito_configurado", "alerta_cobranca_ou_prazo", "informativo"]
    if data.cenario == "gratuidade_desconto":
        if direito_gratuidade or direito_meia:
            status_enq = "direito_configurado"
        elif data.vagas_gratuitas_esgotadas:
            status_enq = "alerta_cobranca_ou_prazo"
        else:
            status_enq = "informativo"
    elif data.cenario == "cancelamento_remarcacao":
        status_enq = (
            "direito_configurado" if pode_cancelar_com_reembolso else "alerta_cobranca_ou_prazo"
        )
    elif data.cenario == "atraso_interrupcao":
        status_enq = (
            "direito_configurado"
            if (direito_reacomodacao or direito_alimentacao)
            else "informativo"
        )
    else:
        if data.ocorrencia_bagagem != "nenhuma":
            status_enq = "direito_configurado"
        elif excesso_kg > 0 or data.peso_porta_embrulhos_kg > Decimal(
            cfg.bagagem_porta_embrulhos_max_kg
        ):
            status_enq = "alerta_cobranca_ou_prazo"
        else:
            status_enq = "informativo"

    if data.cenario == "gratuidade_desconto":
        resumo = (
            f"Tarifa base {format_brl(tarifa)}: desconto aplicavel {percentual_desc}% -> "
            f"passagem estimada em {format_brl(valor_passagem_estimado)}."
        )
    elif data.cenario == "cancelamento_remarcacao":
        if pode_cancelar_com_reembolso:
            resumo = (
                f"Cancelamento/reembolso assegurado ate {cfg.antecedencia_cancelamento_horas}h "
                f"antes: retencao maxima de {multa_max_pct}% ({format_brl(valor_multa_maxima)}) "
                f"e reembolso de {format_brl(valor_reembolso_estimado)} em ate "
                f"{cfg.prazo_reembolso_dias} dias."
            )
        else:
            resumo = (
                f"Prazo de reembolso (< {cfg.antecedencia_cancelamento_horas}h) expirado; bilhete "
                f"mantem validade de {cfg.validade_bilhete_meses} meses para remarcacao com multa "
                f"maxima de {multa_max_pct}% ({format_brl(valor_multa_maxima)})."
            )
    elif data.cenario == "atraso_interrupcao":
        reac_msg = (
            "direito a reacomodacao ou reembolso integral (>1h)"
            if direito_reacomodacao
            else "abaixo do gatilho de 1h"
        )
        alim_msg = (
            "alimentacao devida (>3h)"
            if direito_alimentacao
            else "sem gatilho de alimentacao (>3h)"
        )
        hosp_msg = " e hospedagem pelo pernoite" if direito_hospedagem else ""
        resumo = f"Atraso de {data.horas_atraso}h: {reac_msg}; {alim_msg}{hosp_msg}."
    else:
        resumo = (
            f"Bagagem: excesso {excesso_kg} kg ({format_brl(valor_excesso_bagagem)}); "
            f"indenizacao de referencia {format_brl(valor_indenizacao_ref)} "
            f"(teto ANTT {format_brl(teto_indenizacao)})."
        )

    citacoes = [
        LegalCitation(
            norma="Resolucao ANTT no 6.033/2023 (Marco Regulatorio TRIP)",
            dispositivo="Embarque, assistencia (>1h / >3h) e bagagem (3.000/10.000 UMRP)",
            url_oficial=URL_ANTT_RES_6033,
            resumo=(
                "Franquia de 30 kg no bagageiro + 5 kg no porta-embrulhos; atraso >1h da direito a "
                "reacomodacao/devolucao e >3h exige alimentacao (e hospedagem se pernoite)."
            ),
        ),
        LegalCitation(
            norma="Lei no 11.975/2009",
            dispositivo="Arts. 1o e 2o",
            url_oficial=URL_LEI_11975,
            resumo=(
                "Bilhete rodoviario vale por 1 ano da emissao; reembolso ate 3h antes admite "
                "retencao de ate 5% (remarcacao apos embarque ate 20%)."
            ),
        ),
        LegalCitation(
            norma="Lei no 10.741/2003, Decreto no 8.537/2015 e Lei no 8.899/1994",
            dispositivo="Idoso 60+ (art. 40), ID Jovem (Dec. 8.537) e Passe Livre PcD",
            url_oficial=URL_LEI_8899,
            resumo=(
                "Reserva obrigatoria de 2 vagas gratuitas + desconto 50% (Idoso / ID Jovem) no "
                "servico convencional interestadual ate 3h antes."
            ),
        ),
    ]

    prazos = [
        StatutoryDeadline(
            descricao="Antecedencia minima para cancelar com reembolso ou reservar gratuidade",
            prazo_quantidade=cfg.antecedencia_cancelamento_horas,
            unidade="horas",
            base_legal="Lei no 11.975/2009 art. 2o e Res. ANTT no 6.033/2023",
        ),
        StatutoryDeadline(
            descricao="Validade do bilhete para remarcacao no mesmo itinerario",
            prazo_quantidade=cfg.validade_bilhete_meses,
            unidade="meses",
            base_legal="Lei no 11.975/2009 art. 1o",
        ),
        StatutoryDeadline(
            descricao="Prazo maximo de reembolso da passagem ou indenizacao de bagagem",
            prazo_quantidade=cfg.prazo_reembolso_dias,
            unidade="dias_corridos",
            base_legal="Res. ANTT no 6.033/2023",
        ),
    ]

    passos_acao = [
        ActionStep(
            ordem=1,
            canal="Guiche / SAC da Viacao ou Ouvidoria ANTT (166)",
            acao=(
                "Protocole solicitacao no guiche antes do embarque (3h) ou registre dano/extravio "
                "de bagagem imediatamente no desembarque com o motorista ou agencia."
            ),
            documentos_sugeridos=[
                "Bilhete de passagem (sem expor localizador/numero em simulacoes)",
                "Etiqueta/tiquete de despacho de bagagem",
                "Documento oficial com foto e comprovante de renda/Passe Livre/ID Jovem",
            ],
            url_oficial=URL_ANTT_OUVIDORIA,
        ),
        ActionStep(
            ordem=2,
            canal="Consumidor.gov.br / Procon / JEC (Lei no 9.099/1995)",
            acao=(
                f"Se houver recusa injustificada de reembolso, gratuidade ou reparacao de bagagem "
                f"acima do teto regulamentar, registre reclamacao ou acione o JEC (ate "
                f"{format_brl(teto_jec_sem)} sem advogado; ate {format_brl(teto_jec_com)} com "
                "advogado)."
            ),
            documentos_sugeridos=[
                "Protocolo da empresa e da Ouvidoria ANTT (166)",
                "Notas fiscais de alimentacao/hospedagem ou bens extraviados",
            ],
            url_oficial=URL_CONSUMIDOR_GOV,
        ),
    ]

    return OnibusAnttResult(
        versao_parametros=params.meta.version,
        data_referencia=reference_date,
        cenario=data.cenario,
        status_enquadramento=status_enq,
        resumo=resumo,
        direito_gratuidade_integral=direito_gratuidade,
        direito_desconto_50_pct=direito_meia,
        percentual_desconto_aplicavel=percentual_desc,
        valor_passagem_estimado=valor_passagem_estimado,
        pode_cancelar_com_reembolso=pode_cancelar_com_reembolso,
        multa_maxima_pct=multa_max_pct,
        valor_multa_maxima=valor_multa_maxima,
        valor_reembolso_estimado=valor_reembolso_estimado,
        validade_bilhete_meses=cfg.validade_bilhete_meses,
        direito_reacomodacao_ou_reembolso=direito_reacomodacao,
        direito_alimentacao=direito_alimentacao,
        direito_hospedagem=direito_hospedagem,
        excesso_bagagem_kg=excesso_kg,
        valor_excesso_bagagem=valor_excesso_bagagem,
        teto_indenizacao_bagagem_antt=teto_indenizacao,
        valor_indenizacao_referencia=valor_indenizacao_ref,
        teto_jec_sem_advogado=teto_jec_sem,
        teto_jec_com_advogado=teto_jec_com,
        alertas=alertas,
        citacoes=citacoes,
        prazos=prazos,
        passos_acao=passos_acao,
        aviso_legal=AVISO_LEGAL_MOBILIDADE_CIDADANIA,
    )


def evaluate_transito_ctb(
    data: TransitoCtbInput,
    params: StatutoryParams,
    reference_date: date,
) -> TransitoCtbResult:
    """Avalia multa, descontos 20%/40% SNE, teto CNH 20/30/40, art. 267 e decadencia CTB."""
    cfg = params.transito_ctb
    alertas: list[str] = []

    if data.gravidade_infracao == "leve":
        valor_base = cfg.multa_leve
        pontos_atual = cfg.pontos_leve
    elif data.gravidade_infracao == "media":
        valor_base = cfg.multa_media
        pontos_atual = cfg.pontos_media
    elif data.gravidade_infracao == "grave":
        valor_base = cfg.multa_grave
        pontos_atual = cfg.pontos_grave
    else:
        valor_base = cfg.multa_gravissima
        pontos_atual = cfg.pontos_gravissima

    if data.gravidade_infracao == "gravissima":
        fator_aplicado = data.fator_multiplicador
    else:
        fator_aplicado = 1
        if data.fator_multiplicador > 1:
            alertas.append(
                "Fatores multiplicadores (2x a 60x) aplicam-se apenas a infracoes gravissimas "
                "previstas no CTB; considerado fator 1x."
            )

    valor_cheio = quantize_brl(valor_base * Decimal(fator_aplicado))
    fator_20 = (CEM - cfg.desconto_pagamento_vencimento_pct) / CEM
    fator_40 = (CEM - cfg.desconto_sne_pct) / CEM
    valor_desc_20 = quantize_brl(valor_cheio * fator_20)
    valor_desc_40 = quantize_brl(valor_cheio * fator_40)
    economia_sne = quantize_brl(valor_cheio - valor_desc_40)

    elegivel_art267 = (
        data.gravidade_infracao in ("leve", "media")
        and data.sem_outras_infracoes_12m
        and not data.infracao_autossuspensiva
    )

    total_gravissimas = data.qtd_gravissimas_12m + (
        1 if data.gravidade_infracao == "gravissima" else 0
    )
    if data.exerce_atividade_remunerada_ear:
        teto_cnh = cfg.teto_pontos_ear
    elif total_gravissimas == 0:
        teto_cnh = cfg.teto_pontos_zero_gravissima
    elif total_gravissimas == 1:
        teto_cnh = cfg.teto_pontos_uma_gravissima
    else:
        teto_cnh = cfg.teto_pontos_duas_ou_mais_gravissimas

    pontos_apos = data.pontos_acumulados_12m + pontos_atual
    margem_restante = max(0, teto_cnh - pontos_apos)
    risco_suspensao = data.infracao_autossuspensiva or (pontos_apos >= teto_cnh)

    risco_perda_ppd = data.cnh_provisoria_ppd and (
        data.gravidade_infracao in ("grave", "gravissima")
        or (data.gravidade_infracao == "media" and data.qtd_medias_12m >= 1)
    )

    elegivel_reciclagem = (
        data.exerce_atividade_remunerada_ear
        and (
            cfg.reciclagem_preventiva_ear_min_pontos
            <= pontos_apos
            <= cfg.reciclagem_preventiva_ear_max_pontos
        )
        and not data.infracao_autossuspensiva
    )

    decadencia_na = data.dias_expedicao_na > cfg.prazo_expedicao_na_dias
    prazo_limite_np = (
        cfg.prazo_expedicao_np_com_defesa_dias
        if data.apresentou_defesa_previa
        else cfg.prazo_expedicao_np_sem_defesa_dias
    )
    decadencia_np = data.dias_expedicao_np is not None and data.dias_expedicao_np > prazo_limite_np

    estrategia: Literal[
        "arquivamento_decadencia",
        "conversao_advertencia_art267",
        "defesa_ou_recurso_preservar_cnh",
        "reciclagem_preventiva_ear",
        "avaliar_sne_40_sem_recurso",
        "pagamento_20_ou_defesa",
    ]
    if decadencia_na or decadencia_np:
        estrategia = "arquivamento_decadencia"
    elif elegivel_art267:
        estrategia = "conversao_advertencia_art267"
    elif risco_suspensao or risco_perda_ppd:
        estrategia = "defesa_ou_recurso_preservar_cnh"
    elif elegivel_reciclagem:
        estrategia = "reciclagem_preventiva_ear"
    elif data.adesao_sne_cdt and data.orgao_autuador_aderente_sne:
        estrategia = "avaliar_sne_40_sem_recurso"
    else:
        estrategia = "pagamento_20_ou_defesa"

    if decadencia_na:
        alertas.append(
            f"Notificacao de Autuacao (NA) expedida apos {cfg.prazo_expedicao_na_dias} dias "
            f"({data.dias_expedicao_na}d): arquivamento por decadencia (CTB art. 281 II)."
        )
    if decadencia_np:
        alertas.append(
            f"Notificacao de Penalidade (NP) expedida apos {prazo_limite_np} dias "
            f"({data.dias_expedicao_np}d): cabe cancelamento por decadencia (CTB art. 282 par. 6o)."
        )
    if elegivel_art267:
        alertas.append(
            "Art. 267 CTB (Lei 14.071/2020): imposicao OBRIGATORIA de advertencia por escrito "
            "(zera multa e pontos) se nao houver outra infracao nos ultimos 12 meses. Evite "
            "pagar com 40% SNE antes da conversao, pois implica renuncia a recurso."
        )
    if (
        data.adesao_sne_cdt
        and data.orgao_autuador_aderente_sne
        and (risco_suspensao or risco_perda_ppd)
    ):
        alertas.append(
            "ATENCAO SNE 40%: optar pelo desconto de 40% exige renuncia irrevogavel a defesa e "
            "recurso (CTB art. 284 par. 1o), consolidando pontos e risco de suspensao/perda de PPD."
        )
    if risco_perda_ppd:
        alertas.append(
            "CNH Provisoria (PPD): infracao grave, gravissima ou reincidencia em media impede a "
            "obtencao da CNH definitiva (CTB art. 148 par. 3o)."
        )
    if elegivel_reciclagem:
        alertas.append(
            f"Condutor EAR atingiu {pontos_apos} pontos (faixa 30-39): pode realizar curso "
            "preventivo de reciclagem para zerar pontuacao a cada 12 meses (CTB art. 261 par. 5o)."
        )

    resumo = (
        f"Multa {data.gravidade_infracao} ({fator_aplicado}x): {format_brl(valor_cheio)} "
        f"(20%={format_brl(valor_desc_20)}; 40% SNE={format_brl(valor_desc_40)}). "
        f"Pontuacao: {pontos_apos}/{teto_cnh} pts (estrategia: {estrategia})."
    )

    citacoes = [
        LegalCitation(
            norma="Codigo de Transito Brasileiro (Lei no 9.503/1997)",
            dispositivo="Arts. 258, 259, 261, 267, 281 II, 282 par. 6o e 284",
            url_oficial=URL_CTB,
            resumo=(
                "Define valores/pontos por gravidade, teto escalonado 20/30/40 (e 40 EAR com "
                "reciclagem aos 30 pts), advertencia obrigatoria art. 267 e prazos 30d/180d/360d."
            ),
        ),
        LegalCitation(
            norma="Sistema de Notificacao Eletronica (SNE / CDT)",
            dispositivo="CTB arts. 282-A e 284 par. 1o",
            url_oficial=URL_SNE,
            resumo=(
                "Permite desconto de 40% ate o vencimento mediante notificacao eletronica e "
                "reconhecimento sem apresentacao de defesa previa ou recurso."
            ),
        ),
    ]

    prazos = [
        StatutoryDeadline(
            descricao="Prazo maximo para expedicao da Notificacao de Autuacao (NA)",
            prazo_quantidade=cfg.prazo_expedicao_na_dias,
            unidade="dias_corridos",
            base_legal="CTB art. 281, paragrafo unico, inciso II",
        ),
        StatutoryDeadline(
            descricao="Prazo minimo para indicar real condutor e apresentar defesa previa",
            prazo_quantidade=cfg.prazo_minimo_defesa_e_condutor_dias,
            unidade="dias_corridos",
            base_legal="CTB art. 257 par. 7o e art. 281-A",
        ),
        StatutoryDeadline(
            descricao="Prazo maximo para expedicao da Notificacao de Penalidade (NP)",
            prazo_quantidade=prazo_limite_np,
            unidade="dias_corridos",
            base_legal="CTB art. 282 par. 6o (Lei no 14.229/2021)",
        ),
    ]

    passos_acao = [
        ActionStep(
            ordem=1,
            canal="Carteira Digital de Transito (CDT) / Portal Detran ou Orgao Autuador",
            acao=(
                "Conferir datas exatas da infracao, expedicao da NA e historico de pontos em 12 "
                "meses antes de escolher entre SNE 40%, indicacao de condutor ou defesa previa."
            ),
            documentos_sugeridos=[
                "Notificacao de Autuacao (NA) e Notificacao de Penalidade (NP)",
                "Extrato de pontuacao dos ultimos 12 meses na CNH",
            ],
            url_oficial=URL_SNE,
        ),
        ActionStep(
            ordem=2,
            canal="Defesa Previa / JARI / CETRAN (ou Reciclagem Preventiva EAR)",
            acao=(
                "Protocolar defesa por decadencia/art. 267 ou recurso a JARI no prazo minimo de "
                "30 dias; se EAR entre 30 e 39 pontos, solicitar curso preventivo no Detran."
            ),
            documentos_sugeridos=[
                "Comprovante de postagem/expedicao fora de 30d/180d/360d",
                "Certidao de prontuario sem infracoes nos 12 meses anteriores (art. 267)",
            ],
            url_oficial=URL_CTB,
        ),
    ]

    return TransitoCtbResult(
        versao_parametros=params.meta.version,
        data_referencia=reference_date,
        gravidade_infracao=data.gravidade_infracao,
        fator_multiplicador_aplicado=fator_aplicado,
        valor_multa_cheio=valor_cheio,
        valor_com_desconto_20=valor_desc_20,
        valor_com_desconto_40_sne=valor_desc_40,
        economia_sne_40=economia_sne,
        pontos_infracao_atual=pontos_atual,
        pontos_apos_infracao=pontos_apos,
        teto_pontos_cnh=teto_cnh,
        margem_pontos_restante=margem_restante,
        risco_suspensao_cnh=risco_suspensao,
        risco_perda_ppd=risco_perda_ppd,
        elegivel_reciclagem_preventiva_ear=elegivel_reciclagem,
        elegivel_advertencia_obrigatoria_art267=elegivel_art267,
        decadencia_notificacao_autuacao=decadencia_na,
        decadencia_notificacao_penalidade=decadencia_np,
        prazo_limite_np_dias=prazo_limite_np,
        estrategia_recomendada=estrategia,
        resumo=resumo,
        alertas=alertas,
        citacoes=citacoes,
        prazos=prazos,
        passos_acao=passos_acao,
        aviso_legal=AVISO_LEGAL_MOBILIDADE_CIDADANIA,
    )


def evaluate_prioridades_meia_entrada(
    data: PrioridadesMeiaEntradaInput,
    params: StatutoryParams,
    reference_date: date,
) -> PrioridadesMeiaEntradaResult:
    """Avalia prioridade presencial, superprioridade 80+, meia-entrada e tramitacao (PAPI)."""
    cfg = params.prioridades_meia_entrada
    sm = params.salario_minimo.valor
    alertas: list[str] = []

    tem_super_80 = data.idade_anos >= cfg.superprioridade_idade_min_anos
    doador_valido = (
        data.doador_sangue
        and data.dias_desde_doacao_sangue <= cfg.doador_sangue_validade_comprovante_dias
    )
    if data.doador_sangue and not doador_valido:
        alertas.append(
            f"Comprovante de doacao de sangue tem validade federal de "
            f"{cfg.doador_sangue_validade_comprovante_dias} dias para prioridade presencial "
            f"(Lei no 14.626/2023); informado {data.dias_desde_doacao_sangue} dias."
        )

    grupos_presencial: list[str] = []
    if tem_super_80:
        grupos_presencial.append(
            "Pessoa idosa com 80 anos ou mais (superprioridade — Lei no 13.466/2017)"
        )
    elif data.idade_anos >= cfg.idoso_idade_min_anos:
        grupos_presencial.append(
            "Pessoa idosa (60 anos ou mais — Lei no 10.741/2003 / Lei no 10.048/2000)"
        )
    if data.pcd:
        grupos_presencial.append("Pessoa com deficiencia (Lei no 10.048/2000 e LBI)")
    if data.tea_autismo:
        grupos_presencial.append(
            "Pessoa com Transtorno do Espectro Autista — TEA (Lei no 14.626/2023)"
        )
    if data.gestante:
        grupos_presencial.append("Gestante (Lei no 10.048/2000)")
    if data.lactante:
        grupos_presencial.append("Lactante (Lei no 10.048/2000)")
    if data.crianca_de_colo:
        grupos_presencial.append("Pessoa com crianca de colo (Lei no 10.048/2000)")
    if data.obesidade:
        grupos_presencial.append("Pessoa obesa (Lei no 10.048/2000)")
    if data.mobilidade_reduzida:
        grupos_presencial.append("Pessoa com mobilidade reduzida (Lei no 14.626/2023)")
    if doador_valido:
        grupos_presencial.append(
            "Doador de sangue com comprovante ate 120 dias (apos prioridades do caput — "
            "Lei no 14.626/2023)"
        )

    tem_caput = (
        data.idade_anos >= cfg.idoso_idade_min_anos
        or data.pcd
        or data.tea_autismo
        or data.gestante
        or data.lactante
        or data.crianca_de_colo
        or data.obesidade
        or data.mobilidade_reduzida
    )
    nivel_presencial: Literal[
        "superprioridade_80_mais",
        "prioridade_legal_caput",
        "prioridade_doador_sangue",
        "fila_comum",
    ]
    if tem_super_80:
        nivel_presencial = "superprioridade_80_mais"
    elif tem_caput:
        nivel_presencial = "prioridade_legal_caput"
    elif doador_valido:
        nivel_presencial = "prioridade_doador_sangue"
    else:
        nivel_presencial = "fila_comum"

    fundamentos_tramitacao: list[str] = []
    if tem_super_80:
        fundamentos_tramitacao.append(
            "Superprioridade especial sobre demais idosos (80+ anos — art. 71 par. 5o Estatuto)"
        )
    elif data.idade_anos >= cfg.idoso_idade_min_anos:
        fundamentos_tramitacao.append(
            "Pessoa idosa (60+ anos — CPC art. 1.048 I, Estatuto art. 71 e Lei 9.784 art. 69-A)"
        )
    if data.pcd or data.tea_autismo:
        fundamentos_tramitacao.append(
            "Pessoa com deficiencia / TEA (LBI art. 9o VII e Lei no 9.784/1999 art. 69-A)"
        )
    if data.doenca_grave_lei_7713:
        fundamentos_tramitacao.append(
            "Portador de doenca grave (CPC art. 1.048 I e Lei no 9.784/1999 art. 69-A)"
        )
    if data.vitima_violencia_domestica:
        fundamentos_tramitacao.append(
            "Vitima de violencia domestica e familiar (CPC art. 1.048 III)"
        )

    tem_prio_judicial = (
        data.idade_anos >= cfg.idoso_idade_min_anos
        or data.pcd
        or data.tea_autismo
        or data.doenca_grave_lei_7713
        or data.vitima_violencia_domestica
    )
    tem_prio_admin = (
        data.idade_anos >= cfg.idoso_idade_min_anos
        or data.pcd
        or data.tea_autismo
        or data.doenca_grave_lei_7713
    )

    teto_id_jovem = quantize_brl(sm * cfg.id_jovem_renda_familiar_max_sm)
    elegivel_id_jovem = (
        cfg.id_jovem_idade_min_anos <= data.idade_anos <= cfg.id_jovem_idade_max_anos
        and data.cadunico_ativo
        and data.renda_familiar_mensal <= teto_id_jovem
    )

    modalidades_meia: list[str] = []
    if data.idade_anos >= cfg.idoso_idade_min_anos:
        modalidades_meia.append(
            "Pessoa idosa (60+ anos · art. 23 Lei no 10.741/2003 — sem cota de 40%)"
        )
    if data.estudante_com_cie:
        modalidades_meia.append("Estudante com CIE (Lei no 12.933/2013 — sujeita a cota de 40%)")
    if data.pcd or data.tea_autismo:
        modalidades_meia.append(
            "Pessoa com deficiencia / TEA (Lei no 12.933/2013 — sujeita a cota de 40%)"
        )
    if elegivel_id_jovem:
        modalidades_meia.append(
            "Jovem baixa renda / ID Jovem (15-29 anos, CadUnico <= 2 SM — sujeito a cota de 40%)"
        )

    elegivel_meia = len(modalidades_meia) > 0
    meia_acompanhante = (data.pcd or data.tea_autismo) and data.precisa_acompanhante
    sujeito_cota_40 = elegivel_meia and data.idade_anos < cfg.idoso_idade_min_anos

    valor_inteira = quantize_brl(data.valor_ingresso_inteira)
    if elegivel_meia:
        valor_meia = quantize_brl(valor_inteira * (CEM - cfg.meia_entrada_desconto_pct) / CEM)
    else:
        valor_meia = valor_inteira
    economia_ingresso = quantize_brl(valor_inteira - valor_meia)
    valor_total_acomp = quantize_brl(valor_meia * Decimal("2")) if meia_acompanhante else valor_meia

    is_idoso = data.idade_anos >= cfg.idoso_idade_min_anos
    is_pcd_tea = data.pcd or data.tea_autismo
    direito_estac = is_idoso or is_pcd_tea
    if is_idoso and is_pcd_tea:
        tipo_cred = "Idoso (5%) e PcD/TEA (2%) · app CDT"
    elif is_idoso:
        tipo_cred = "Idoso (5% vagas · app CDT)"
    elif is_pcd_tea:
        tipo_cred = "PcD / TEA (2% vagas · app CDT)"
    else:
        tipo_cred = "Nao aplicavel"

    transporte_urbano_65 = data.idade_anos >= cfg.transporte_urbano_gratuito_federal_idade_anos

    if not elegivel_meia and (doador_valido or data.doador_sangue):
        alertas.append(
            "Nao ha lei federal de meia-entrada para doadores de sangue, mas varios estados e "
            "municipios garantem o desconto por legislacao local."
        )
    if is_idoso and not transporte_urbano_65:
        alertas.append(
            "Gratuidade urbana obrigatoria na legislacao federal inicia aos 65 anos (Estatuto "
            "art. 39); entre 60 e 64 anos depende de lei do municipio ou estado."
        )
    if tem_caput or doador_valido:
        alertas.append(
            "Na ausencia de guiche exclusivo, a Lei no 14.626/2023 garante atendimento imediato "
            "logo apos o atendimento em curso; acompanhantes de PcD/TEA compartilham a prioridade."
        )

    meia_msg = (
        f"meia-entrada federal aplicavel ({format_brl(valor_meia)})"
        if elegivel_meia
        else "sem meia-entrada federal"
    )
    tram_msg = "tramitacao prioritaria garantida" if tem_prio_judicial else "tramitacao ordinaria"
    resumo = f"Atendimento: {nivel_presencial}; {meia_msg}; {tram_msg}."

    citacoes = [
        LegalCitation(
            norma="Lei no 10.048/2000 (redacao Lei no 14.626/2023)",
            dispositivo="Arts. 1o e 2o",
            url_oficial=URL_LEI_14626,
            resumo=(
                "Atendimento prioritario para PcD, TEA, idosos 60+, gestantes, lactantes, crianca "
                "de colo, obesos, mobilidade reduzida e doadores de sangue (120 dias apos caput)."
            ),
        ),
        LegalCitation(
            norma="Estatuto da Pessoa Idosa (Lei no 10.741/2003 + Lei no 13.466/2017)",
            dispositivo="Arts. 3o par. 2o, 15 par. 7o, 23, 39 e 71 par. 5o",
            url_oficial=URL_LEI_10741,
            resumo=(
                "Superprioridade para maiores de 80 anos, meia-entrada sem cota (60+), transporte "
                "urbano gratuito (65+) e prioridade judicial/administrativa."
            ),
        ),
        LegalCitation(
            norma="Lei da Meia-Entrada (Lei no 12.933/2013)",
            dispositivo="Art. 1o",
            url_oficial=URL_LEI_12933,
            resumo=(
                "Garante 50% de desconto a estudantes (CIE), PcD (+1 acompanhante quando "
                "necessario) e jovens baixa renda (15-29 anos), com cota de 40% por evento."
            ),
        ),
        LegalCitation(
            norma="CPC (Lei no 13.105/2015) e Processo Administrativo Federal (Lei no 9.784/1999)",
            dispositivo="CPC art. 1.048 e Lei no 9.784/1999 art. 69-A",
            url_oficial=URL_CPC,
            resumo="Assegura prioridade na tramitacao de processos judiciais e administrativos.",
        ),
    ]

    prazos = [
        StatutoryDeadline(
            descricao="Validade do comprovante de doacao de sangue para prioridade presencial",
            prazo_quantidade=cfg.doador_sangue_validade_comprovante_dias,
            unidade="dias_corridos",
            base_legal="Lei no 10.048/2000 art. 1o par. 2o (redacao Lei no 14.626/2023)",
        ),
    ]

    passos_acao = [
        ActionStep(
            ordem=1,
            canal="Atendimento Presencial / Bilheteria / Aplicativo CDT",
            acao=(
                "Apresente documento com foto, CIPTEA/laudo ou CIE digital/ID Jovem; solicite "
                "credencial digital de vaga especial (5% idoso / 2% PcD) diretamente pelo app CDT."
            ),
            documentos_sugeridos=[
                "Documento oficial com foto (comprova idade 60+/65+/80+)",
                "CIPTEA, laudo PcD, CIE estudantil, ID Jovem ou comprovante de doacao (120d)",
            ],
            url_oficial=URL_LEI_10048,
        ),
        ActionStep(
            ordem=2,
            canal="Secretaria da Vara / Orgao Administrativo / Procon",
            acao=(
                "Requeira anotacao de tramitacao prioritaria (CPC art. 1.048 / art. 69-A Lei "
                "9.784/99) nos autos ou denuncie recusa de atendimento/meia-entrada ao Procon."
            ),
            documentos_sugeridos=[
                "Peticao simples ou requerimento administrativo de prioridade (60+/80+/doenca)",
                "Print ou recibo de negativa de meia-entrada ou prioridade",
            ],
            url_oficial=URL_CONSUMIDOR_GOV,
        ),
    ]

    return PrioridadesMeiaEntradaResult(
        versao_parametros=params.meta.version,
        data_referencia=reference_date,
        nivel_prioridade_presencial=nivel_presencial,
        tem_superprioridade_80_mais=tem_super_80,
        grupos_prioridade_presencial=grupos_presencial,
        doador_sangue_comprovante_valido=doador_valido,
        tem_prioridade_processual_judicial=tem_prio_judicial,
        tem_prioridade_administrativa_federal=tem_prio_admin,
        fundamentos_tramitacao_prioritaria=fundamentos_tramitacao,
        elegivel_meia_entrada_federal=elegivel_meia,
        modalidades_meia_entrada=modalidades_meia,
        meia_entrada_acompanhante=meia_acompanhante,
        sujeito_cota_40_pct=sujeito_cota_40,
        valor_meia_entrada=valor_meia,
        economia_por_ingresso=economia_ingresso,
        valor_total_com_acompanhante=valor_total_acomp,
        direito_vaga_estacionamento_especial=direito_estac,
        tipo_credencial_estacionamento=tipo_cred,
        transporte_urbano_gratuito_federal=transporte_urbano_65,
        resumo=resumo,
        alertas=alertas,
        citacoes=citacoes,
        prazos=prazos,
        passos_acao=passos_acao,
        aviso_legal=AVISO_LEGAL_MOBILIDADE_CIDADANIA,
    )


__all__ = [
    "evaluate_onibus_antt",
    "evaluate_prioridades_meia_entrada",
    "evaluate_transito_ctb",
]
