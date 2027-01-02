"""Fluxos conversacionais declarativos de ANTT, Consumidor, Saúde, Bancos, Tributário e Justiça."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Any

from direitos_br.bot.wizard import FlowSpec, QuestionSpec, fmt_brl_value, format_bot_result
from direitos_br.domains.consumidor.engine import (
    run_anac_voo,
    run_anatel_telecom,
    run_aneel_energia,
    run_ans_plano_saude,
    run_cdc,
)
from direitos_br.domains.consumidor.models import (
    AnacVooInput,
    AnatelTelecomInput,
    AneelEnergiaInput,
    AnsPlanoSaudeInput,
    CdcInput,
)
from direitos_br.domains.financeiro.engine import (
    run_consultar_instituicao_bcb_rdr,
    run_juros_bancarios,
    run_negativacao_spc_serasa,
    run_pix_med_banco,
    run_rotativo_consignado,
    run_superendividamento,
)
from direitos_br.domains.financeiro.models import (
    ConsultarInstituicaoBcbRdrInput,
    JurosBancariosInput,
    NegativacaoInput,
    PixMedBancoInput,
    RotativoConsignadoInput,
    SuperendividamentoInput,
)
from direitos_br.domains.justica.engine import run_gratuidade_acesso, run_pensao_alimenticia
from direitos_br.domains.justica.models import GratuidadeAcessoInput, PensaoAlimenticiaInput
from direitos_br.domains.saude.engine import (
    run_falta_sus,
    run_farmacia_popular,
    run_rename_componente,
)
from direitos_br.domains.saude.models import FaltaSusInput, FarmaciaPopularInput, RenameInput
from direitos_br.domains.tributario.engine import (
    run_cashback_reforma,
    run_ir_doenca_grave,
    run_irpf_anual,
)
from direitos_br.domains.tributario.models import (
    CashbackReformaInput,
    IrDoencaGraveInput,
    IrpfAnualInput,
)
from direitos_br.engine import run_onibus_antt
from direitos_br.models import OnibusAnttInput


def _eval_onibus_antt(answers: dict[str, Any], ref_date: date | None) -> str:
    cenario = str(answers["cenario"])
    res = run_onibus_antt(
        OnibusAnttInput(
            cenario=cenario,  # type: ignore[arg-type]
            valor_tarifa=answers["tarifa"],
            perfil_passageiro=answers.get("perfil", "idoso_60_mais"),
            vagas_gratuitas_esgotadas=bool(answers.get("vagas_esgotadas", False)),
            horas_antes_embarque=answers.get("horas_antes", Decimal("6.0")),
            compra_online_ate_7d=bool(answers.get("online_7d", False)),
            horas_atraso=answers.get("horas_atraso", Decimal("0.0")),
            pernoite_necessario=bool(answers.get("pernoite", False)),
            peso_bagageiro_kg=answers.get("peso_kg", Decimal("20.0")),
            ocorrencia_bagagem=answers.get("ocorrencia_bag", "nenhuma"),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Ônibus Interestadual (ANTT)",
        res.resumo,
        [
            f"Desconto: {res.percentual_desconto_aplicavel}% | Passagem est.: "
            f"{fmt_brl_value(res.valor_passagem_estimado)}",
            f"Reembolso est.: {fmt_brl_value(res.valor_reembolso_estimado)} | "
            f"Teto bagagem: {fmt_brl_value(res.teto_indenizacao_bagagem_antt)}",
            f"JEC sem advogado até {fmt_brl_value(res.teto_jec_sem_advogado)}",
        ],
        web_slug="onibus-antt",
        alert=res.alertas[0] if res.alertas else None,
        step=res.passos_acao[0].acao if res.passos_acao else None,
    )


def _eval_cdc(answers: dict[str, Any], ref_date: date | None) -> str:
    tipo_caso = str(answers["tipo_caso"])
    valor: Decimal = answers["valor"]
    dias = int(answers["dias"])
    flag = bool(answers["flag"])
    res = run_cdc(
        CdcInput(
            tipo_caso=tipo_caso,  # type: ignore[arg-type]
            compra_fora_estabelecimento=flag if tipo_caso == "arrependimento" else False,
            dias_desde_recebimento_ou_assinatura=dias if tipo_caso == "arrependimento" else 0,
            dias_em_reparo=dias if tipo_caso in {"vicio_produto", "vicio_servico"} else 0,
            valor_pago=valor if tipo_caso != "cobranca_indevida" else Decimal("0.00"),
            valor_cobrado_indevidamente=valor
            if tipo_caso == "cobranca_indevida"
            else Decimal("0.00"),
            ja_pagou_cobranca_indevida=flag if tipo_caso == "cobranca_indevida" else False,
            produto_essencial=flag if tipo_caso in {"vicio_produto", "vicio_servico"} else False,
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "CDC — Direitos do Consumidor",
        res.resumo,
        [
            f"Restituição estimada: {fmt_brl_value(res.valor_restituicao_estimado)} "
            f"(em dobro: {'Sim' if res.devolucao_em_dobro else 'Não'})",
            f"Garantia legal total: {res.prazo_garantia_total_dias}d | "
            f"Sanar vício: {res.prazo_sanar_vicio_dias}d",
        ],
        web_slug="cdc",
        step=res.passos_acao[0].acao if res.passos_acao else None,
    )


def _eval_anac(answers: dict[str, Any], ref_date: date | None) -> str:
    ocorrencia = str(answers["ocorrencia"])
    num_val = answers["tempo"]
    res = run_anac_voo(
        AnacVooInput(
            tipo_ocorrencia=ocorrencia,  # type: ignore[arg-type]
            tipo_voo=answers["tipo_voo"],
            horas_espera=num_val
            if ocorrencia in {"atraso", "cancelamento", "pretericao"}
            else Decimal("0.0"),
            dias_bagagem_extraviada=int(num_val) if ocorrencia == "bagagem_extraviada" else 0,
            dias_desde_recebimento_bagagem=int(num_val) if ocorrencia == "bagagem_avariada" else 0,
            horas_desde_compra=num_val if ocorrencia == "desistencia_24h" else Decimal("0.0"),
            valor_passagem=answers["passagem"],
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Passageiro Aéreo (ANAC)",
        res.resumo,
        [
            f"Assistência: "
            f"{', '.join(res.assistencia_material) if res.assistencia_material else 'Nenhuma'}",
            f"Indenização preterição: {fmt_brl_value(res.compensacao_pretericao_brl)} | "
            f"Limite bagagem: {fmt_brl_value(res.limite_bagagem_brl)}",
            f"Reembolso estimado: {fmt_brl_value(res.reembolso_estimado_brl)}",
        ],
        web_slug="anac",
        step=res.passos_acao[0].acao if res.passos_acao else None,
    )


def _eval_aneel(answers: dict[str, Any], ref_date: date | None) -> str:
    oc = str(answers["ocorrencia"])
    valor_dano = answers.get("valor_dano", Decimal("0.00"))
    med = answers["medida"]
    res = run_aneel_energia(
        AneelEnergiaInput(
            tipo_ocorrencia=oc,  # type: ignore[arg-type]
            zona=answers["zona"],
            dias_desde_dano=int(med) if oc == "dano_eletrico_pid" else 0,
            valor_estimado_dano=valor_dano,
            horas_sem_energia=med if oc == "interrupcao_continuidade" else Decimal("0.0"),
            horas_desde_pedido_religacao=med
            if oc in {"corte_indevido", "religacao_atrasada"}
            else Decimal("0.0"),
        ),
        reference_date=ref_date,
    )
    lines = [
        f"Vistoria: {res.prazo_vistoria_quantidade} {res.prazo_vistoria_unidade} | "
        f"Resposta PID: {res.prazo_resposta_dias}d | "
        f"Ressarcimento: {res.prazo_ressarcimento_dias}d",
        f"Compensação na fatura: {'Sim' if res.compensacao_fatura_cabivel else 'Não'} | "
        f"Religação gratuita: {'Sim' if res.religacao_gratuita else 'Não'}",
    ]
    if (
        res.calculo_compensacao is not None
        and res.calculo_compensacao.total_compensacao_estimada_brl > Decimal("0.00")
    ):
        lines.append(
            f"Crédito estimado PRODIST: R$ {res.calculo_compensacao.total_compensacao_estimada_brl}"
        )
    return format_bot_result(
        "Energia Elétrica (ANEEL Res. 1.000)",
        res.resumo,
        lines,
        web_slug="aneel",
        step=res.passos_acao[0].acao if res.passos_acao else None,
    )


def _eval_anatel(answers: dict[str, Any], ref_date: date | None) -> str:
    oc = str(answers["ocorrencia"])
    valor: Decimal = answers["valor"]
    res = run_anatel_telecom(
        AnatelTelecomInput(
            tipo_ocorrencia=oc,  # type: ignore[arg-type]
            servico=answers["servico"],
            valor_contestado=valor if oc == "contestacao_fatura" else Decimal("0.00"),
            ja_pagou_valor_contestado=bool(answers.get("ja_pagou", False)),
            em_fidelidade=(oc == "cancelamento" and int(answers.get("meses_restantes", 0)) > 0),
            meses_restantes_fidelidade=int(answers.get("meses_restantes", 0)),
            valor_multa_fidelidade_integral=valor if oc == "cancelamento" else Decimal("0.00"),
            valor_mensal_plano=valor if oc == "interrupcao_servico" else Decimal("0.00"),
            horas_sem_servico=answers.get("horas_sem", Decimal("0.0")),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Internet, Celular & TV (Anatel RGC)",
        res.resumo,
        [
            f"Restituição: {fmt_brl_value(res.valor_restituicao_estimado)} | "
            f"Desconto interrupção: {fmt_brl_value(res.desconto_interrupcao_estimado)}",
            f"Multa fidelidade prop.: {fmt_brl_value(res.multa_fidelidade_proporcional)} | "
            f"Cancelamento: {res.prazo_cancelamento_dias_uteis}d útil",
        ],
        web_slug="anatel",
        step=res.passos_acao[0].acao if res.passos_acao else None,
    )


def _eval_ans(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_ans_plano_saude(
        AnsPlanoSaudeInput(
            tipo_demanda=answers["demanda"],
            categoria_atendimento=answers["categoria"],
            dias_uteis_espera=int(answers["dias_uteis"]),
            valor_procedimento_ou_reembolso=answers["valor"],
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Plano de Saúde (ANS · RN 566 / RN 623)",
        res.resumo,
        [
            f"Prazo máx. ANS: {res.prazo_maximo_atendimento_dias_uteis}d úteis | "
            f"Excedido: {'Sim' if res.prazo_atendimento_excedido else 'Não'}",
            f"Resposta operadora: {res.prazo_resposta_rn623_dias_uteis}d úteis | "
            f"ADI 7.265: {res.criterios_adi7265_atendidos}/5 critérios",
        ],
        web_slug="ans",
        step=res.passos_acao[0].acao if res.passos_acao else None,
    )


def _eval_farmacia(answers: dict[str, Any], ref_date: date | None) -> str:
    sol = str(answers["solicitacao"])
    indic_default = {
        "medicamento_continuo": str(answers.get("indicacao", "hipertensao")),
        "anticoncepcional": "anticoncepcao",
        "fralda_geriatrica": "incontinencia_fraldas",
        "dignidade_menstrual": "dignidade_menstrual",
    }[sol]
    doc_ok = bool(answers["doc_ok"])
    res = run_farmacia_popular(
        FarmaciaPopularInput(
            tipo_solicitacao=sol,  # type: ignore[arg-type]
            indicacao_clinica=indic_default,  # type: ignore[arg-type]
            idade=int(answers["idade"]),
            possui_receita_valida=doc_ok,
            cadunico_ativo=doc_ok,
            pessoa_que_menstrua=(sol == "dignidade_menstrual"),
            possui_autorizacao_meu_sus=doc_ok,
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Farmácia Popular (41 itens gratuitos)",
        res.resumo,
        [
            (
                f"Elegível: {'Sim' if res.elegivel else 'Não'} | "
                f"Gratuidade: {res.gratuidade_percentual}%"
            ),
            f"Validade doc.: {res.validade_documento_dias} dias | {res.quantidade_orientativa}",
        ],
        web_slug="farmacia-popular",
        alert=res.pendencias[0] if res.pendencias else None,
        step=res.passos_praticos[0].acao if res.passos_praticos else None,
    )


def _eval_rename(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_rename_componente(
        RenameInput(
            perfil_doenca=answers["perfil"],
            consta_na_rename=bool(answers["consta_rename"]),
            possui_prescricao_dcb=bool(answers["prescricao"]),
            possui_lme_preenchido=bool(answers["prescricao"]),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        f"RENAME / SUS ({res.nome_componente})",
        res.resumo,
        [
            f"Local de retirada: {res.local_retirada}",
            f"Financiador / Dispensador: {res.ente_financiador} / {res.ente_dispensador}",
            f"Exige LME/PCDT: {'Sim' if res.exige_lme_pcdt else 'Não'} | "
            f"Vigência: {res.vigencia_autorizacao_meses} meses",
        ],
        web_slug="rename",
        alert=res.pendencias[0] if res.pendencias else None,
        step=res.passos_praticos[0].acao if res.passos_praticos else None,
    )


def _eval_falta_sus(answers: dict[str, Any], ref_date: date | None) -> str:
    proto = bool(answers["protocolo"])
    res = run_falta_sus(
        FaltaSusInput(
            situacao_medicamento=answers["situacao"],
            custo_anual_estimado_pmvg=answers["custo_anual"],
            urgencia_risco_vida_ou_agravamento=bool(answers["urgencia"]),
            possui_negativa_ou_protocolo_administrativo=proto,
            ja_registrou_ouvidoria_136=proto,
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Falta de Medicamento no SUS (STF Temas 6 e 1234)",
        res.resumo,
        [
            f"Competência judicial: {res.competencia_judicial}",
            f"Custo anual: {fmt_brl_value(res.custo_anual_estimado)} "
            f"({res.custo_anual_em_salarios_minimos} SM)",
            f"Requisitos STF Tema 6: {res.requisitos_tema6_cumpridos}/{res.requisitos_tema6_total}",
        ],
        web_slug="falta-sus",
        alert=res.pendencias[0] if res.pendencias else None,
        step=res.passos_praticos[0].acao if res.passos_praticos else None,
    )


def _eval_pix_med(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_pix_med_banco(
        PixMedBancoInput(
            tipo_ocorrencia=answers["ocorrencia"],
            valor_afetado=answers["valor"],
            dias_desde_evento=int(answers["dias"]),
            contestou_no_banco=bool(answers["contestou"]),
            registrou_bo=bool(answers["bo"]),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Pix MED 2.0, Fraudes e Pacote Essencial",
        res.resumo,
        [
            f"Elegível MED: {'Sim' if res.med_elegivel else 'Não'} | "
            f"Multicamadas MED 2.0: {'Sim' if res.rastreamento_multicamadas_ativo else 'Não'}",
            f"Restituição estimada: {fmt_brl_value(res.valor_restituicao_estimado)} | "
            f"Prazo MED: {res.prazo_med_dias}d",
        ],
        web_slug="pix-med",
        step=res.passos_acao[0].acao if res.passos_acao else None,
    )


def _eval_rotativo(answers: dict[str, Any], ref_date: date | None) -> str:
    mod = str(answers["modalidade"])
    res = run_rotativo_consignado(
        RotativoConsignadoInput(
            modalidade=mod,  # type: ignore[arg-type]
            valor_divida_original=answers.get("divida_orig", Decimal("0.00")),
            total_cobrado_com_juros=answers.get("total_cobrado", Decimal("0.00")),
            ja_pagou_excesso=bool(answers.get("ja_pagou", False)),
            perfil_consignado=answers.get("perfil_consig", "inss_aposentado_pensionista"),
            renda_liquida_base=answers.get("renda_liq", Decimal("0.00")),
            desconto_emprestimo_atual=answers.get("desc_atual", Decimal("0.00")),
        ),
        reference_date=ref_date,
    )
    if mod == "rotativo_cartao":
        lines = [
            f"Teto legal (100% dívida): {fmt_brl_value(res.teto_legal_total)} | "
            f"Excesso: {fmt_brl_value(res.excesso_acima_teto)}",
            f"Restituição est.: {fmt_brl_value(res.valor_restituicao_estimado)}",
        ]
    else:
        lines = [
            f"Limite mensal empréstimo / cartão / total: "
            f"{fmt_brl_value(res.limite_emprestimo_mensal)} / "
            f"{fmt_brl_value(res.limite_cartao_mensal)} / {fmt_brl_value(res.limite_total_mensal)}",
            f"Margem disponível total: {fmt_brl_value(res.margem_disponivel_total)} | "
            f"Excesso: {fmt_brl_value(res.excesso_mensal_desconto)}",
        ]
    return format_bot_result(
        "Rotativo do Cartão (100%) e Consignado",
        res.resumo,
        lines,
        web_slug="rotativo-consignado",
        step=res.passos_acao[0].acao if res.passos_acao else None,
    )


def _eval_superendividamento(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_superendividamento(
        SuperendividamentoInput(
            renda_mensal_liquida=answers["renda"],
            parcelas_dividas_consumo_mensais=answers["parcelas"],
            total_dividas_consumo_acumulado=answers["total_dividas"],
            inclui_emprestimo_consignado=bool(answers["consignado"]),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Superendividamento & Mínimo Existencial",
        res.resumo,
        [
            f"Mínimo existencial protegido: {fmt_brl_value(res.minimo_existencial_decreto)} | "
            f"Sobra após parcelas: {fmt_brl_value(res.sobra_apos_parcelas)}",
            f"Comprometimento: {res.comprometimento_dividas_pct}% | "
            f"Parcela máx. plano 5 anos: {fmt_brl_value(res.parcela_mensal_maxima_plano_5_anos)}",
        ],
        web_slug="superendividamento",
        step=res.passos_acao[0].acao if res.passos_acao else None,
    )


def _eval_negativacao(answers: dict[str, Any], ref_date: date | None) -> str:
    oc = str(answers["ocorrencia"])
    tempo = answers["tempo"]
    res = run_negativacao_spc_serasa(
        NegativacaoInput(
            tipo_ocorrencia=oc,  # type: ignore[arg-type]
            dias_uteis_apos_quitacao=int(tempo) if oc == "divida_paga_nao_baixada" else 0,
            anos_desde_vencimento_divida=tempo if oc == "divida_mais_5_anos" else Decimal("0.0"),
            outra_negativacao_legitima_preexistente=bool(answers["outra_neg"]),
            valor_cobrado_ou_pago_indevido=answers["valor"],
            ja_pagou_valor_indevido=(oc == "divida_paga_nao_baixada"),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Negativação Indevida & SPC/Serasa",
        res.resumo,
        [
            f"Exclusão imediata: {'Sim' if res.direito_exclusao_imediata else 'Não'} | "
            f"Dano moral provável: {res.cabimento_dano_moral}",
            f"Prazo baixa: {res.prazo_baixa_dias_uteis}d úteis | Prescrição cadastro: "
            f"{res.prazo_max_cadastro_anos} anos",
            f"Restituição est.: {fmt_brl_value(res.valor_restituicao_estimado)}",
        ],
        web_slug="negativacao",
        step=res.passos_acao[0].acao if res.passos_acao else None,
    )


_YM_BOT_RE = re.compile(r"^(199[0-9]|20[0-9]{2}|2100)-(0[1-9]|1[0-2])$")

_ENQUADRAMENTO_TEMA27_PT_LABELS: dict[str, str] = {
    "teto_regulatorio_excedido": "Acima do teto legal/regulatório",
    "dentro_ou_abaixo_media": "Dentro ou abaixo da média BCB",
    "acima_media_faixa_comum": "Acima da média (faixa usual)",
    "discrepancia_relevante": "Discrepância relevante (1,5× a 2,0×)",
    "discrepancia_substancial": "Discrepância substancial (≥ 2,0×)",
    "indeterminado_sem_referencia": "Sem referência BCB no período",
}


def _is_valid_mes_contrato(raw: str) -> bool:
    txt = raw.strip().lower()
    return txt == "padrao" or bool(_YM_BOT_RE.match(txt))


def _eval_juros_bancarios(answers: dict[str, Any], ref_date: date | None) -> str:
    raw_mes = str(answers.get("mes_contrato", "padrao")).strip()
    usou_padrao = raw_mes.lower() == "padrao"
    if usou_padrao:
        data_contr = date(2026, 6, 15)
    else:
        m = _YM_BOT_RE.match(raw_mes)
        if not m:
            return format_bot_result(
                "Auditoria de Juros (BCB SGS / Tema 27)",
                f"Competência inválida: '{raw_mes}'. Envie no formato AAAA-MM (ex.: 2024-06).",
                [
                    "Use o comando /juros novamente ou informe um mês válido "
                    "entre 1990-01 e 2100-12."
                ],
                web_slug="juros-bancarios",
            )
        data_contr = date(int(m.group(1)), int(m.group(2)), 15)
    tipo_raw = str(answers.get("tipo_taxa", "juros_puros"))
    tipo_taxa = "juros_remuneratorios" if tipo_raw == "juros_puros" else "cet"
    res = run_juros_bancarios(
        JurosBancariosInput(
            modalidade=str(answers["modalidade"]),  # type: ignore[arg-type]
            data_contratacao=data_contr,
            tipo_taxa_informada=tipo_taxa,  # type: ignore[arg-type]
            taxa_informada_pct=answers["taxa_mensal"],
        ),
        reference_date=ref_date,
    )
    if res.fonte_dados_bcb == "catalogo_nao_baixado":
        return format_bot_result(
            "Auditoria de Juros (BCB SGS / Tema 27)",
            "Catálogo offline do Banco Central indisponível no momento.",
            ["Execute `direitos-br data sync bcb` ou use a calculadora web offline."],
            web_slug="juros-bancarios",
        )
    if res.fonte_dados_bcb == "fora_da_janela_bcb" or res.taxa_media_bcb_am_pct is None:
        media_line = (
            f"Contrato: {res.taxa_contrato_am_pct}% a.m. | Média BCB: "
            "N/D (fora da janela BCB SGS, que inicia em 2011-03)"
        )
    else:
        mes_label = (
            f"{res.mes_referencia_bcb} (padrão)" if usou_padrao else f"{res.mes_referencia_bcb}"
        )
        media_line = (
            f"Contrato: {res.taxa_contrato_am_pct}% a.m. | Média BCB ({mes_label}): "
            f"{res.taxa_media_bcb_am_pct}% a.m."
        )
    enq_label = _ENQUADRAMENTO_TEMA27_PT_LABELS.get(
        res.enquadramento_tema_27, res.enquadramento_tema_27
    )
    lines = [
        media_line,
        f"Razão: {res.razao_sobre_media_bcb or 'N/D'}x | Faixa Tema 27: {enq_label}",
    ]
    alert = (
        "CET/estimativa inclui IOF, tarifas e seguros — confirme juros puros na CCB "
        "(guarda preliminar)."
        if tipo_taxa != "juros_remuneratorios"
        else "BCB SGS mede juros remuneratórios puros (sem IOF/tarifas/seguros)."
    )
    citation = "STJ Tema 27 (REsp 1.061.530/RS)"
    if str(answers["modalidade"]) == "cheque_especial":
        citation += "; Res. CMN nº 4.765/2019, art. 3º (vig. 06/01/2020, art. 7º)"
    return format_bot_result(
        "Auditoria de Juros (BCB SGS / Tema 27)",
        res.resumo,
        lines,
        web_slug="juros-bancarios",
        alert=alert,
        step=res.passos_acao[0].acao if res.passos_acao else None,
        citation=citation,
    )


def _eval_bcb_rdr(answers: dict[str, Any], _ref_date: date | None) -> str:
    consulta = str(answers["consulta"]).strip()
    res = run_consultar_instituicao_bcb_rdr(
        ConsultarInstituicaoBcbRdrInput(consulta=consulta, porte="todos", limite=3)
    )
    if res.fonte_dados == "catalogo_nao_baixado":
        return format_bot_result(
            "Ranking de Bancos (BCB RDR)",
            "Catálogo offline BCB RDR indisponível no momento.",
            ["Execute `direitos-br data sync bcb` ou consulte a página web offline."],
            web_slug="ranking-bancos-bcb",
        )
    lines: list[str] = []
    for item in res.resultados[:2]:
        idx_str = f"{item.indice_reclamacoes}" if item.indice_reclamacoes is not None else "N/D"
        lines.append(
            f"• {item.nome}: {idx_str}/1M clientes (proc.: {item.reg_procedentes}, "
            f"total: {item.total_reclamacoes})"
        )
    if res.consumidor_gov_disponivel and res.resultados_consumidor_gov:
        cg = res.resultados_consumidor_gov[0]
        sol = f"{cg.indice_solucao_pct}%" if cg.indice_solucao_pct is not None else "N/D"
        sat = f"{cg.indice_satisfacao}/5" if cg.indice_satisfacao is not None else "N/D"
        lines.append(f"• Consumidor.gov (365d): {cg.nome_fantasia} — solução {sol}, sat. {sat}")
    aviso = (
        "Aviso não comercial: NÃO faz recomendação comercial nem juízo difamatório. "
        "BCB RDR mede reclamações procedentes/1M clientes (NÃO taxa de solução)."
    )
    if res.consumidor_gov_disponivel:
        aviso += (
            " Consumidor.gov: adesão voluntária, sem denominador de clientes e regra de "
            "20 dias ('Resolvidas')."
        )
    return format_bot_result(
        "Ranking de Bancos (BCB RDR)",
        res.resumo,
        lines,
        web_slug="ranking-bancos-bcb",
        alert=aviso,
        step="Norma BCB -> Ouvidoria + BCB RDR; taxa livre -> Portabilidade + Consumidor.gov.br.",
    )


def _eval_ir_doenca_grave(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_ir_doenca_grave(
        IrDoencaGraveInput(
            condicao_medica=answers["condicao"],
            tipo_rendimento=answers["rendimento"],
            ir_retido_mensal_medio=answers["ir_mensal"],
            meses_desde_diagnostico_com_ir=int(answers["meses_ir"]),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Isenção IRPF por Doença Grave (Lei 7.713/88)",
        res.resumo,
        [
            f"No rol taxativo: {'Sim' if res.no_rol_taxativo else 'Não'} | "
            f"Isenção aplicável: {'Sim' if res.isencao_aplicavel else 'Não'}",
            f"Economia anual est.: {fmt_brl_value(res.economia_anual_estimada)} | "
            f"Retroativo ({res.meses_restituiveis}m): "
            f"{fmt_brl_value(res.restituicao_retroativa_estimada)}",
            f"Dispensa laudo oficial no JEF: "
            f"{'Sim (Súmula 598 STJ)' if res.via_judicial_dispensa_laudo_oficial else 'Não'}",
        ],
        web_slug="ir-doenca-grave",
        step=res.passos_acao[0].acao if res.passos_acao else None,
    )


def _eval_irpf_anual(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_irpf_anual(
        IrpfAnualInput(
            rendimentos_tributaveis_anuais=answers["rendimentos"],
            contribuicao_previdencia_oficial=answers["previdencia"],
            despesas_medicas_anuais=answers["medicas"],
            numero_dependentes=int(answers["dependentes"]),
            irrf_retido_ou_carne_leao_anual=answers["retido"],
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        f"Comparativo IRPF Anual ({res.modelo_mais_vantajoso})",
        res.resumo,
        [
            f"Simplificada -> devido {fmt_brl_value(res.imposto_devido_simplificado)} | "
            f"saldo {fmt_brl_value(res.saldo_simplificado)}",
            f"Completa -> devido {fmt_brl_value(res.imposto_devido_completa)} | "
            f"saldo {fmt_brl_value(res.saldo_completo)}",
            f"Economia na escolha: {fmt_brl_value(res.economia_escolha)} "
            f"(alíq. efetiva {res.aliquota_efetiva_melhor_pct}%)",
        ],
        web_slug="irpf-anual",
        step=res.passos_acao[0].acao if res.passos_acao else None,
    )


def _eval_cashback(answers: dict[str, Any], ref_date: date | None) -> str:
    essenciais: Decimal = answers["gastos_essenciais"]
    energia = (essenciais * Decimal("0.45")).quantize(Decimal("0.01"))
    agua = (essenciais * Decimal("0.25")).quantize(Decimal("0.01"))
    gas = essenciais - energia - agua
    res = run_cashback_reforma(
        CashbackReformaInput(
            renda_familiar_mensal=answers["renda"],
            membros_familia=int(answers["membros"]),
            inscrito_cadunico=bool(answers["cadunico"]),
            gasto_mensal_energia=energia,
            gasto_mensal_agua_esgoto=agua,
            gasto_mensal_gas_botijao_ou_canalizado=gas,
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Cashback Reforma Tributária (LC 214/2025)",
        res.resumo,
        [
            f"Critérios elegíveis: {'Sim' if res.criterios_elegiveis else 'Não'} "
            f"(renda per capita {fmt_brl_value(res.renda_per_capita)})",
            f"Fase 2027 (CBS): {fmt_brl_value(res.cashback_mensal_fase_2027_cbs)}/mês | "
            f"Anual: {fmt_brl_value(res.cashback_anual_fase_2027_cbs)}",
            f"Fase plena (CBS+IBS): {fmt_brl_value(res.cashback_mensal_fase_plena_cbs_ibs)}/mês "
            f"({fmt_brl_value(res.cashback_anual_fase_plena_cbs_ibs)}/ano)",
        ],
        web_slug="cashback-reforma",
        step=res.passos_acao[0].acao if res.passos_acao else None,
    )


def _eval_gratuidade(answers: dict[str, Any], ref_date: date | None) -> str:
    res = run_gratuidade_acesso(
        GratuidadeAcessoInput(
            tipo_causa=answers["tipo_causa"],
            valor_causa=answers["valor_causa"],
            renda_familiar_mensal=answers["renda"],
            membros_familia=int(answers["membros"]),
            recebe_bolsa_familia_ou_bpc=bool(answers["bf_bpc"]),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Gratuidade de Justiça, Defensoria & Juizados",
        res.resumo,
        [
            f"Defensoria: {res.defensoria_competente} "
            f"({'Atende presunção' if res.presuncao_defensoria_atendida else 'Avaliar gastos'})",
            f"Justiça Gratuita CPC: "
            f"{'Aplicável' if res.gratuidade_judicial_cpc_aplicavel else 'Analisar provas'} | "
            f"Órgão: {res.orgao_judicial_indicado}",
            f"Sem advogado 1ª inst.: {'Sim' if res.cabe_sem_advogado_1a_instancia else 'Não'} "
            f"(teto {fmt_brl_value(res.teto_juizado_aplicavel)})",
        ],
        web_slug="gratuidade-justica",
        step=res.passos_acao[0].acao if res.passos_acao else None,
    )


def _eval_pensao(answers: dict[str, Any], ref_date: date | None) -> str:
    cenario = str(answers["cenario"])
    base_reaj = str(answers.get("base_reaj", "salario_minimo"))
    res = run_pensao_alimenticia(
        PensaoAlimenticiaInput(
            cenario=cenario,  # type: ignore[arg-type]
            valor_parcela_mensal=answers["parcela"],
            parcelas_atrasadas_total=int(answers.get("atrasadas", 0)),
            base_reajuste=base_reaj,  # type: ignore[arg-type]
            percentual_salario_minimo=answers.get("pct_sm", Decimal("30.00")),
            indice_reajuste_pct=answers.get("indice_pct", Decimal("4.83")),
            idade_alimentando=int(answers.get("idade_alim", 10)),
            alimentando_estudante_tecnico_ou_superior=bool(answers.get("estudante", False)),
            ganhos_liquidos_alimentante=answers.get("ganhos_liq", Decimal("0.00")),
        ),
        reference_date=ref_date,
    )
    return format_bot_result(
        "Pensão Alimentícia (Execução & Reajuste)",
        res.resumo,
        [
            f"Prisão civil (3 últimas): {res.parcelas_rito_prisao} parc. "
            f"({fmt_brl_value(res.valor_principal_rito_prisao)}) | "
            f"Penhora: {res.parcelas_rito_penhora} parc.",
            f"Parcela reajustada: {fmt_brl_value(res.valor_parcela_reajustada)} | "
            f"Teto desconto folha (50%): {fmt_brl_value(res.teto_desconto_folha_mensal)}",
        ],
        web_slug="pensao-alimenticia",
        step=res.passos_acao[0].acao if res.passos_acao else None,
    )


DOMAIN_FLOWS: tuple[FlowSpec, ...] = (
    FlowSpec(
        flow_id="onibus_antt",
        category_id="consumidor",
        button_label="Ônibus (ANTT)",
        title="Ônibus Interestadual (ANTT)",
        web_slug="onibus-antt",
        commands=("/onibus", "/antt"),
        questions=(
            QuestionSpec(
                "cenario",
                "Qual situação rodoviária deseja verificar?",
                "choice",
                options=(
                    ("gratuidade_desconto", "Gratuidade / 50%"),
                    ("cancelamento_remarcacao", "Cancelar / Remarcar"),
                    ("atraso_interrupcao", "Atraso / Espera"),
                    ("bagagem", "Bagagem / Extravio"),
                ),
            ),
            QuestionSpec(
                "tarifa",
                "Qual o valor da passagem em R$?",
                "decimal",
                options=(("120", "R$ 120"), ("200", "R$ 200"), ("350", "R$ 350")),
            ),
            QuestionSpec(
                "perfil",
                "Qual é o perfil do passageiro?",
                "choice",
                options=(
                    ("idoso_60_mais", "Idoso 60+"),
                    ("id_jovem", "ID Jovem (15-29)"),
                    ("pcd_passe_livre", "PcD Passe Livre"),
                    ("crianca_ate_5", "Criança até 5a"),
                ),
                condition=lambda a: a.get("cenario") == "gratuidade_desconto",
            ),
            QuestionSpec(
                "vagas_esgotadas",
                "As 2 vagas gratuitas no ônibus já estão esgotadas?",
                "yes_no",
                condition=lambda a: a.get("cenario") == "gratuidade_desconto",
            ),
            QuestionSpec(
                "horas_antes",
                "Quantas horas faltam para o embarque?",
                "decimal",
                options=(("1", "1 hora (<3h)"), ("6", "6 horas (>=3h)"), ("24", "24 horas")),
                condition=lambda a: a.get("cenario") == "cancelamento_remarcacao",
            ),
            QuestionSpec(
                "online_7d",
                "Comprou pela internet/app há 7 dias ou menos (direito de arrependimento)?",
                "yes_no",
                condition=lambda a: a.get("cenario") == "cancelamento_remarcacao",
            ),
            QuestionSpec(
                "horas_atraso",
                "Quantas horas o ônibus atrasou na partida ou ficou parado?",
                "decimal",
                options=(("1.5", "1h30 (>1h)"), ("3.5", "3h30 (>3h)"), ("6", "6 horas")),
                condition=lambda a: a.get("cenario") == "atraso_interrupcao",
            ),
            QuestionSpec(
                "pernoite",
                "O atraso/interrupção exige pernoite fora do domicílio?",
                "yes_no",
                condition=lambda a: a.get("cenario") == "atraso_interrupcao",
            ),
            QuestionSpec(
                "peso_kg",
                "Quantos kg tem a mala no bagageiro (franquia padrão: 30 kg)?",
                "decimal",
                options=(("25", "25 kg"), ("35", "35 kg (+5 kg)")),
                condition=lambda a: a.get("cenario") == "bagagem",
            ),
            QuestionSpec(
                "ocorrencia_bag",
                "Houve dano ou extravio de bagagem?",
                "choice",
                options=(
                    ("nenhuma", "Só checar excesso"),
                    ("dano_parcial", "Avaria parcial"),
                    ("dano_integral_extravio", "Extravio total"),
                ),
                condition=lambda a: a.get("cenario") == "bagagem",
            ),
        ),
        evaluate=_eval_onibus_antt,
    ),
    FlowSpec(
        flow_id="cdc",
        category_id="consumidor",
        button_label="CDC (Compras)",
        title="CDC — Direitos do Consumidor",
        web_slug="cdc",
        commands=("/cdc", "/consumidor"),
        questions=(
            QuestionSpec(
                "tipo_caso",
                "Qual é o problema de consumo?",
                "choice",
                options=(
                    ("arrependimento", "Arrependimento 7d"),
                    ("vicio_produto", "Produto c/ defeito"),
                    ("vicio_servico", "Serviço defeituoso"),
                    ("cobranca_indevida", "Cobrança indevida"),
                ),
            ),
            QuestionSpec(
                "valor",
                "Qual o valor do produto, serviço ou cobrança indevida em R$?",
                "decimal",
                options=(("300", "R$ 300"), ("1200", "R$ 1.200"), ("3500", "R$ 3.500")),
            ),
            QuestionSpec(
                "dias",
                "Quantos dias desde recebimento/compra ou em reparo na assistência?",
                "int",
                options=(("5", "5 dias"), ("15", "15 dias"), ("32", "32 dias (>30d)")),
                min_int=0,
                max_int=3650,
            ),
            QuestionSpec(
                "flag",
                (
                    "A compra foi online/telefone, item essencial (ex: geladeira) "
                    "ou já pagou a cobrança?"
                ),
                "yes_no",
            ),
        ),
        evaluate=_eval_cdc,
    ),
    FlowSpec(
        flow_id="anac",
        category_id="consumidor",
        button_label="Voo / Bagagem ANAC",
        title="Passageiro Aéreo (ANAC)",
        web_slug="anac",
        commands=("/anac", "/voo"),
        questions=(
            QuestionSpec(
                "ocorrencia",
                "Qual foi o problema no voo?",
                "choice",
                options=(
                    ("atraso", "Atraso de voo"),
                    ("cancelamento", "Cancelamento voo"),
                    ("pretericao", "Overbooking"),
                    ("desistencia_24h", "Desistir em 24h"),
                    ("bagagem_extraviada", "Bagagem extraviada"),
                    ("bagagem_avariada", "Bagagem avariada"),
                ),
            ),
            QuestionSpec(
                "tipo_voo",
                "O voo é doméstico ou internacional?",
                "choice",
                options=(("domestico", "Doméstico"), ("internacional", "Internacional")),
            ),
            QuestionSpec(
                "tempo",
                "Informe horas de espera / desde compra ou dias com bagagem extraviada/recebida:",
                "decimal",
                options=(("2.5", "2,5 (h ou d)"), ("5", "5 (h ou d)"), ("10", "10 (h ou d)")),
            ),
            QuestionSpec(
                "passagem",
                "Qual o valor total pago na passagem aérea em R$?",
                "decimal",
                options=(("800", "R$ 800"), ("2500", "R$ 2.500")),
            ),
        ),
        evaluate=_eval_anac,
    ),
    FlowSpec(
        flow_id="aneel",
        category_id="consumidor",
        button_label="Energia (ANEEL)",
        title="Energia Elétrica (ANEEL Res. 1.000)",
        web_slug="aneel",
        commands=("/aneel", "/energia"),
        questions=(
            QuestionSpec(
                "ocorrencia",
                "Qual problema com a distribuidora de energia?",
                "choice",
                options=(
                    ("dano_eletrico_pid", "Aparelho queimado"),
                    ("interrupcao_continuidade", "Falta de luz"),
                    ("corte_indevido", "Corte indevido"),
                    ("religacao_atrasada", "Religação atrasada"),
                ),
            ),
            QuestionSpec(
                "zona",
                "O imóvel fica em área urbana ou rural?",
                "choice",
                options=(("urbana", "Urbana"), ("rural", "Rural")),
            ),
            QuestionSpec(
                "medida",
                "Informe dias desde o dano ou horas sem energia / aguardando religação:",
                "decimal",
                options=(("5", "5 (h ou d)"), ("26", "26 horas"), ("60", "60 (h ou d)")),
            ),
            QuestionSpec(
                "valor_dano",
                "Qual o valor estimado do aparelho danificado em R$?",
                "decimal",
                options=(("1500", "R$ 1.500"), ("3500", "R$ 3.500")),
                condition=lambda a: a.get("ocorrencia") == "dano_eletrico_pid",
            ),
        ),
        evaluate=_eval_aneel,
    ),
    FlowSpec(
        flow_id="anatel",
        category_id="consumidor",
        button_label="Internet (Anatel)",
        title="Internet, Celular & TV (Anatel RGC)",
        web_slug="anatel",
        commands=("/anatel", "/internet"),
        questions=(
            QuestionSpec(
                "ocorrencia",
                "Qual demanda junto à operadora?",
                "choice",
                options=(
                    ("contestacao_fatura", "Contestar fatura"),
                    ("cancelamento", "Cancelar / Fidelid."),
                    ("interrupcao_servico", "Sem internet/sinal"),
                    ("suspensao_indevida", "Corte indevido"),
                ),
            ),
            QuestionSpec(
                "servico",
                "Qual serviço contratado?",
                "choice",
                options=(
                    ("banda_larga", "Internet Fixa"),
                    ("telefonia_movel", "Celular"),
                    ("combo", "Combo"),
                ),
            ),
            QuestionSpec(
                "valor",
                "Qual o valor contestado, multa integral ou mensalidade do plano em R$?",
                "decimal",
                options=(("120", "R$ 120"), ("400", "R$ 400")),
            ),
            QuestionSpec(
                "ja_pagou",
                "Você já chegou a pagar a cobrança contestada?",
                "yes_no",
                condition=lambda a: a.get("ocorrencia") == "contestacao_fatura",
            ),
            QuestionSpec(
                "meses_restantes",
                "Quantos meses faltam para acabar a fidelidade (0 se não houver)?",
                "int",
                options=(("0", "Sem fidelidade"), ("6", "6 meses")),
                min_int=0,
                max_int=36,
                condition=lambda a: a.get("ocorrencia") == "cancelamento",
            ),
            QuestionSpec(
                "horas_sem",
                "Quantas horas o serviço ficou interrompido?",
                "decimal",
                options=(("12", "12 horas"), ("48", "48 horas")),
                condition=lambda a: a.get("ocorrencia") == "interrupcao_servico",
            ),
        ),
        evaluate=_eval_anatel,
    ),
    FlowSpec(
        flow_id="ans",
        category_id="consumidor",
        button_label="Plano Saúde (ANS)",
        title="Plano de Saúde (ANS · RN 566 / 623)",
        web_slug="ans",
        commands=("/ans", "/planosaude"),
        questions=(
            QuestionSpec(
                "demanda",
                "Qual é a situação com o plano de saúde?",
                "choice",
                options=(
                    ("prazo_atendimento", "Demora p/ marcar"),
                    ("negativa_cobertura_rol", "Negativa no Rol"),
                    ("negativa_fora_do_rol", "Negativa fora Rol"),
                    ("atraso_autorizacao_ou_reembolso", "Atraso reembolso"),
                ),
            ),
            QuestionSpec(
                "categoria",
                "Qual tipo de atendimento/procedimento?",
                "choice",
                options=(
                    ("urgencia_emergencia", "Urgência/Emerg. (0d)"),
                    ("consulta_especialidade", "Especialista (14d)"),
                    ("exames_diagnostico_terapia_ambulatorial", "Exames/Terapia (10d)"),
                    ("internacao_eletiva", "Internação (21d)"),
                ),
            ),
            QuestionSpec(
                "dias_uteis",
                "Quantos dias úteis está aguardando atendimento/resposta?",
                "int",
                options=(("5", "5d úteis"), ("15", "15d úteis"), ("25", "25d úteis")),
                min_int=0,
                max_int=365,
            ),
            QuestionSpec(
                "valor",
                "Qual o valor do procedimento ou reembolso (em R$)?",
                "decimal",
                options=(("500", "R$ 500"), ("5000", "R$ 5 mil")),
            ),
        ),
        evaluate=_eval_ans,
    ),
    FlowSpec(
        flow_id="farmacia",
        category_id="saude",
        button_label="Farmácia Popular",
        title="Farmácia Popular (41 Itens Gratuitos)",
        web_slug="farmacia-popular",
        commands=("/farmacia", "/farmaciapopular"),
        questions=(
            QuestionSpec(
                "solicitacao",
                "Qual item deseja retirar gratuitamente na Farmácia Popular?",
                "choice",
                options=(
                    ("medicamento_continuo", "Remédio contínuo"),
                    ("anticoncepcional", "Anticoncepcional"),
                    ("fralda_geriatrica", "Fralda geriátrica"),
                    ("dignidade_menstrual", "Absorventes (SUS)"),
                ),
            ),
            QuestionSpec(
                "indicacao",
                "Para qual condição de saúde?",
                "choice",
                options=(
                    ("hipertensao", "Hipertensão"),
                    ("diabetes", "Diabetes"),
                    ("asma", "Asma"),
                    ("osteoporose", "Osteoporose"),
                    ("dislipidemia", "Colesterol"),
                    ("glaucoma", "Glaucoma"),
                ),
                condition=lambda a: a.get("solicitacao") == "medicamento_continuo",
            ),
            QuestionSpec(
                "idade",
                "Qual a idade do paciente (0 a 130)?",
                "int",
                options=(("25", "25 anos"), ("45", "45 anos"), ("65", "65 anos")),
                min_int=0,
                max_int=130,
            ),
            QuestionSpec(
                "doc_ok",
                "Possui receita médica válida (ou CadÚnico + Meu SUS para absorventes)?",
                "yes_no",
            ),
        ),
        evaluate=_eval_farmacia,
    ),
    FlowSpec(
        flow_id="rename",
        category_id="saude",
        button_label="Remédios no SUS",
        title="RENAME — Onde Retirar Remédio no SUS",
        web_slug="rename",
        commands=("/rename", "/sus"),
        questions=(
            QuestionSpec(
                "perfil",
                "Qual o perfil clínico do medicamento solicitado?",
                "choice",
                options=(
                    ("atencao_primaria_comum", "UBS / Comum (CBAF)"),
                    ("doenca_endemica_programa", "Endêmica (CESAF)"),
                    ("doenca_rara_cronica_alto_custo", "Alto custo (CEAF)"),
                    ("cancer_oncologia", "Oncologia (CACON)"),
                    ("fora_pcdt_ou_sem_incorporacao", "Não incorporado"),
                ),
            ),
            QuestionSpec(
                "consta_rename", "O medicamento consta na lista oficial RENAME?", "yes_no"
            ),
            QuestionSpec(
                "prescricao",
                "Possui prescrição médica pela DCB (princípio ativo) / LME preenchido?",
                "yes_no",
            ),
        ),
        evaluate=_eval_rename,
    ),
    FlowSpec(
        flow_id="falta_sus",
        category_id="saude",
        button_label="Falta de Remédio SUS",
        title="Falta de Medicamento no SUS (STF Temas 6/1234)",
        web_slug="falta-sus",
        commands=("/faltasus",),
        questions=(
            QuestionSpec(
                "situacao",
                "Qual é a situação do medicamento no SUS?",
                "choice",
                options=(
                    ("incorporado_em_falta", "Em falta no SUS"),
                    ("incorporado_atraso_ceaf", "Atraso CEAF"),
                    ("nao_incorporado_com_anvisa", "Fora SUS (c/ ANVISA)"),
                    ("oncologico_incorporado_ou_fora", "Oncológico"),
                ),
            ),
            QuestionSpec(
                "custo_anual",
                "Qual o custo anual estimado do tratamento (referência 210 SM p/ Tema 1234) em R$?",
                "decimal",
                options=(("6000", "R$ 6 mil"), ("80000", "R$ 80 mil"), ("400000", "R$ 400 mil")),
            ),
            QuestionSpec("urgencia", "Há risco grave ou urgência clínica na falta?", "yes_no"),
            QuestionSpec(
                "protocolo",
                "Já possui negativa por escrito ou protocolo na Ouvidoria SUS 136?",
                "yes_no",
            ),
        ),
        evaluate=_eval_falta_sus,
    ),
    FlowSpec(
        flow_id="pix_med",
        category_id="financeiro",
        button_label="Pix MED & Fraudes",
        title="Pix MED 2.0, Fraudes & Conta Gratuita",
        web_slug="pix-med",
        commands=("/pix", "/med", "/golpe"),
        questions=(
            QuestionSpec(
                "ocorrencia",
                "Qual ocorrência bancária deseja avaliar?",
                "choice",
                options=(
                    ("golpe_pix_vitima", "Golpe do Pix (MED)"),
                    ("pix_bloqueado_recebedor", "Pix bloqueado"),
                    ("fraude_conta_cartao", "Fraude conta/cartão"),
                    ("tarifa_pacote_essencial", "Tarifa conta grátis"),
                ),
            ),
            QuestionSpec(
                "valor",
                "Qual o valor afetado ou tarifa cobrada em R$?",
                "decimal",
                options=(("500", "R$ 500"), ("2500", "R$ 2.500")),
            ),
            QuestionSpec(
                "dias",
                "Há quantos dias ocorreu (prazo padrão do MED: até 80 dias)?",
                "int",
                options=(("1", "Hoje / 1 dia"), ("15", "15 dias"), ("85", "85 dias")),
                min_int=0,
                max_int=3650,
            ),
            QuestionSpec("contestou", "Já contestou no canal oficial/SAC do banco?", "yes_no"),
            QuestionSpec("bo", "Já registrou Boletim de Ocorrência (BO)?", "yes_no"),
        ),
        evaluate=_eval_pix_med,
    ),
    FlowSpec(
        flow_id="rotativo",
        category_id="financeiro",
        button_label="Rotativo & Consig.",
        title="Rotativo do Cartão (100%) e Consignado",
        web_slug="rotativo-consignado",
        commands=("/rotativo", "/consignado"),
        questions=(
            QuestionSpec(
                "modalidade",
                "Deseja verificar teto do rotativo do cartão ou margem do consignado?",
                "choice",
                options=(
                    ("rotativo_cartao", "Rotativo Cartão 100%"),
                    ("margem_consignavel", "Margem Consignado"),
                ),
            ),
            QuestionSpec(
                "divida_orig",
                "Qual era a dívida original não paga da fatura (em R$)?",
                "decimal",
                options=(("1000", "R$ 1.000"), ("3000", "R$ 3.000")),
                condition=lambda a: a.get("modalidade") == "rotativo_cartao",
            ),
            QuestionSpec(
                "total_cobrado",
                "Quanto já está sendo cobrado com juros e encargos (em R$)?",
                "decimal",
                options=(("2200", "R$ 2.200"), ("7500", "R$ 7.500")),
                condition=lambda a: a.get("modalidade") == "rotativo_cartao",
            ),
            QuestionSpec(
                "ja_pagou",
                "Você já chegou a pagar o valor cobrado acima de 100%?",
                "yes_no",
                condition=lambda a: a.get("modalidade") == "rotativo_cartao",
            ),
            QuestionSpec(
                "perfil_consig",
                "Qual é o perfil do consignado?",
                "choice",
                options=(
                    ("inss_aposentado_pensionista", "INSS (45%)"),
                    ("bpc_loas", "BPC/LOAS (35%)"),
                    ("clt_privado", "CLT Privado (35%)"),
                ),
                condition=lambda a: a.get("modalidade") == "margem_consignavel",
            ),
            QuestionSpec(
                "renda_liq",
                "Qual a renda líquida mensal base (benefício ou salário) em R$?",
                "decimal",
                options=(("1621", "1 SM (R$ 1.621)"), ("3000", "R$ 3.000")),
                condition=lambda a: a.get("modalidade") == "margem_consignavel",
            ),
            QuestionSpec(
                "desc_atual",
                "Quanto já é descontado mensalmente em empréstimos consignados (em R$)?",
                "decimal",
                options=(("400", "R$ 400"), ("900", "R$ 900")),
                condition=lambda a: a.get("modalidade") == "margem_consignavel",
            ),
        ),
        evaluate=_eval_rotativo,
    ),
    FlowSpec(
        flow_id="superendiv",
        category_id="financeiro",
        button_label="Superendividamento",
        title="Superendividamento & Mínimo Existencial",
        web_slug="superendividamento",
        commands=("/dividas", "/superendividamento"),
        questions=(
            QuestionSpec(
                "renda",
                "Qual a renda mensal líquida da pessoa/família em R$?",
                "decimal",
                options=(("1621", "1 SM (R$ 1.621)"), ("3000", "R$ 3.000")),
            ),
            QuestionSpec(
                "parcelas",
                "Quanto somam hoje as parcelas mensais das dívidas de consumo em R$?",
                "decimal",
                options=(("1200", "R$ 1.200"), ("2400", "R$ 2.400")),
            ),
            QuestionSpec(
                "total_dividas",
                "Qual o saldo total acumulado dessas dívidas de consumo (em R$)?",
                "decimal",
                options=(("15000", "R$ 15 mil"), ("45000", "R$ 45 mil")),
            ),
            QuestionSpec(
                "consignado", "Inclui empréstimo consignado na folha/benefício?", "yes_no"
            ),
        ),
        evaluate=_eval_superendividamento,
    ),
    FlowSpec(
        flow_id="negativacao",
        category_id="financeiro",
        button_label="Negativação SPC",
        title="Negativação Indevida & SPC/Serasa",
        web_slug="negativacao",
        commands=("/negativacao", "/serasa", "/spc"),
        questions=(
            QuestionSpec(
                "ocorrencia",
                "Qual é o motivo da negativação?",
                "choice",
                options=(
                    ("divida_paga_nao_baixada", "Paga não baixada"),
                    ("sem_notificacao_previa", "Sem aviso prévio"),
                    ("divida_mais_5_anos", "Mais de 5 anos"),
                    ("divida_inexistente_fraude", "Dívida inexistente"),
                ),
            ),
            QuestionSpec(
                "tempo",
                "Quantos dias úteis após pagamento (ou anos desde vencimento, se >5 anos)?",
                "decimal",
                options=(("6", "6 (dias ou anos)"), ("10", "10 dias")),
            ),
            QuestionSpec(
                "outra_neg",
                "Existe outra negativação legítima prévia (Súmula 385 STJ)?",
                "yes_no",
            ),
            QuestionSpec(
                "valor",
                "Qual o valor cobrado ou pago indevidamente (em R$)?",
                "decimal",
                options=(("0", "R$ 0"), ("1200", "R$ 1.200")),
            ),
        ),
        evaluate=_eval_negativacao,
    ),
    FlowSpec(
        flow_id="juros_bancarios",
        category_id="financeiro",
        button_label="Juros BCB (Tema 27)",
        title="Auditoria de Juros PF (BCB SGS / Tema 27)",
        web_slug="juros-bancarios",
        commands=("/juros", "/juros_bancarios", "/juros-bancarios"),
        questions=(
            # Mantém 9 opções + Cancelar (limite rígido de 10 linhas do WhatsApp em whatsapp.py).
            QuestionSpec(
                "modalidade",
                "Qual modalidade de crédito PF? "
                "(Composição de dívidas: disponível na Web/CLI/MCP/API)",
                "choice",
                options=(
                    ("veiculos_pf", "Veículos PF"),
                    ("pessoal_nao_consignado", "Crédito pessoal"),
                    ("consignado_inss", "Consignado INSS"),
                    ("consignado_publico", "Consig. público"),
                    ("consignado_privado", "Consig. CLT"),
                    ("cheque_especial", "Cheque especial"),
                    ("cartao_rotativo", "Cartão rotativo"),
                    ("cartao_parcelado", "Cartão parcelado"),
                    ("outros_bens_pf", "Outros bens"),
                ),
            ),
            QuestionSpec(
                "mes_contrato",
                "Qual o mês/ano da contratação? (envie AAAA-MM ou escolha abaixo)",
                "text",
                options=(
                    ("2026-06", "Jun/2026"),
                    ("2025-06", "Jun/2025"),
                    ("2024-06", "Jun/2024"),
                    ("padrao", "Usar Jun/2026"),
                ),
                text_validator=_is_valid_mes_contrato,
                validation_hint=(
                    "Envie o mês/ano no formato `AAAA-MM` (ex.: `2024-06`) ou toque em um botão."
                ),
            ),
            QuestionSpec(
                "taxa_mensal",
                "Qual a taxa mensal cobrada (% a.m.)? Ex.: 2,5 ou 9,5",
                "decimal",
                options=(("1.90", "1,9% a.m."), ("3.50", "3,5% a.m."), ("9.50", "9,5% a.m.")),
                min_decimal=Decimal("0.00"),
                max_decimal=Decimal("100.00"),
            ),
            QuestionSpec(
                "tipo_taxa",
                "Essa taxa é de juros puros da CCB ou CET/estimativa (inclui IOF/tarifas)?",
                "choice",
                options=(
                    ("juros_puros", "Juros puros (CCB)"),
                    ("cet_ou_estimada", "CET ou estimativa"),
                ),
            ),
        ),
        evaluate=_eval_juros_bancarios,
    ),
    FlowSpec(
        flow_id="bcb_rdr",
        category_id="financeiro",
        button_label="Ranking Bancos BCB",
        title="Ranking de Bancos (BCB RDR)",
        web_slug="ranking-bancos-bcb",
        commands=("/bancos", "/bcb", "/rdr"),
        questions=(
            QuestionSpec(
                "consulta",
                "Qual banco/financeira quer consultar? (Zero-PII: NÃO envie CPF, agência ou conta)",
                "text",
                options=(
                    ("itau", "Itaú"),
                    ("nubank", "Nubank"),
                    ("caixa", "Caixa"),
                    ("bb", "Banco do Brasil"),
                    ("bradesco", "Bradesco"),
                    ("santander", "Santander"),
                ),
            ),
        ),
        evaluate=_eval_bcb_rdr,
    ),
    FlowSpec(
        flow_id="ir_doenca",
        category_id="trib_just",
        button_label="IR Doença Grave",
        title="Isenção IRPF por Doença Grave (Lei 7.713/88)",
        web_slug="ir-doenca-grave",
        commands=("/doencagrave", "/irdoenca"),
        questions=(
            QuestionSpec(
                "condicao",
                "Qual condição médica consta em laudo (rol do art. 6º XIV)?",
                "choice",
                options=(
                    ("neoplasia_maligna", "Câncer (Neoplasia)"),
                    ("cardiopatia_grave", "Cardiopatia grave"),
                    ("cegueira", "Cegueira"),
                    ("doenca_de_parkinson", "Parkinson"),
                    ("nefropatia_grave", "Nefropatia grave"),
                    ("outra_nao_listada", "Outra condição"),
                ),
            ),
            QuestionSpec(
                "rendimento",
                "Qual a natureza do rendimento que sofre retenção de IR?",
                "choice",
                options=(
                    ("aposentadoria_inss_rpps", "Aposentadoria"),
                    ("pensao_por_morte", "Pensão por morte"),
                    ("salario_ativa", "Salário na ativa"),
                ),
            ),
            QuestionSpec(
                "ir_mensal",
                "Quanto costuma ser retido de IRPF por mês em R$?",
                "decimal",
                options=(("500", "R$ 500"), ("1200", "R$ 1.200")),
            ),
            QuestionSpec(
                "meses_ir",
                "Há quantos meses sofre retenção desde o diagnóstico (até 60m retroativos)?",
                "int",
                options=(("12", "12 meses"), ("36", "36 meses"), ("60", "60+ meses")),
                min_int=0,
                max_int=600,
            ),
        ),
        evaluate=_eval_ir_doenca_grave,
    ),
    FlowSpec(
        flow_id="irpf_anual",
        category_id="trib_just",
        button_label="IRPF Anual",
        title="Comparativo IRPF Anual (Simplificado x Completo)",
        web_slug="irpf-anual",
        commands=("/irpfanual", "/declaracao"),
        questions=(
            QuestionSpec(
                "rendimentos",
                "Qual o total anual de rendimentos tributáveis em R$?",
                "decimal",
                options=(("60000", "R$ 60 mil"), ("84000", "R$ 84 mil"), ("150000", "R$ 150 mil")),
            ),
            QuestionSpec(
                "previdencia",
                "Quanto pagou de previdência oficial (INSS/RPPS) no ano (R$)?",
                "decimal",
                options=(("6000", "R$ 6 mil"), ("10000", "R$ 10 mil")),
            ),
            QuestionSpec(
                "medicas",
                "Quanto somam as despesas médicas dedutíveis no ano (R$)?",
                "decimal",
                options=(("0", "R$ 0"), ("8000", "R$ 8 mil"), ("20000", "R$ 20 mil")),
            ),
            QuestionSpec(
                "dependentes",
                "Quantos dependentes declara no IRPF (0 a 20)?",
                "int",
                options=(("0", "0 dep."), ("1", "1 dep."), ("2", "2 dep.")),
                min_int=0,
                max_int=20,
            ),
            QuestionSpec(
                "retido",
                "Quanto já teve de IRRF retido na fonte / Carnê-Leão no ano (R$)?",
                "decimal",
                options=(("0", "R$ 0"), ("4500", "R$ 4.500"), ("12000", "R$ 12 mil")),
            ),
        ),
        evaluate=_eval_irpf_anual,
    ),
    FlowSpec(
        flow_id="cashback",
        category_id="trib_just",
        button_label="Cashback Reforma",
        title="Cashback Reforma Tributária (LC 214/2025)",
        web_slug="cashback-reforma",
        commands=("/cashback",),
        questions=(
            QuestionSpec(
                "renda",
                "Qual a renda familiar mensal total em R$?",
                "decimal",
                options=(("1621", "1 SM (R$ 1.621)"), ("3242", "2 SM")),
            ),
            QuestionSpec(
                "membros",
                "Quantas pessoas moram na família (1 a 30)?",
                "int",
                options=(("2", "2 pessoas"), ("3", "3 pessoas"), ("4", "4 pessoas")),
                min_int=1,
                max_int=30,
            ),
            QuestionSpec("cadunico", "Possui CadÚnico ativo e CPF regular?", "yes_no"),
            QuestionSpec(
                "gastos_essenciais",
                "Quanto gasta por mês somando luz + água + gás (em R$)?",
                "decimal",
                options=(("250", "R$ 250"), ("350", "R$ 350"), ("500", "R$ 500")),
            ),
        ),
        evaluate=_eval_cashback,
    ),
    FlowSpec(
        flow_id="gratuidade",
        category_id="trib_just",
        button_label="Gratuidade / DPU",
        title="Gratuidade de Justiça, Defensoria & Juizados",
        web_slug="gratuidade-justica",
        commands=("/justica", "/gratuidade", "/dpu"),
        questions=(
            QuestionSpec(
                "tipo_causa",
                "Qual a área da demanda judicial?",
                "choice",
                options=(
                    ("civel_consumidor_particular", "Consumidor / Cível"),
                    ("federal_inss_caixa_rfb", "INSS / Caixa (JEF)"),
                    ("saude_sus_federal", "Saúde / SUS"),
                    ("familia_pensao_guarda", "Família / Pensão"),
                    ("trabalhista_clt", "Trabalhista (CLT)"),
                ),
            ),
            QuestionSpec(
                "valor_causa",
                "Qual o valor aproximado da causa em R$?",
                "decimal",
                options=(("10000", "R$ 10 mil"), ("40000", "R$ 40 mil"), ("90000", "R$ 90 mil")),
            ),
            QuestionSpec(
                "renda",
                "Qual a renda familiar bruta mensal em R$?",
                "decimal",
                options=(("1621", "1 SM (R$ 1.621)"), ("3242", "2 SM"), ("6000", "R$ 6 mil")),
            ),
            QuestionSpec(
                "membros",
                "Quantas pessoas compõem a família (1 a 30)?",
                "int",
                options=(("1", "1 pessoa"), ("3", "3 pessoas")),
                min_int=1,
                max_int=30,
            ),
            QuestionSpec("bf_bpc", "A família recebe Bolsa Família ou BPC/LOAS?", "yes_no"),
        ),
        evaluate=_eval_gratuidade,
    ),
    FlowSpec(
        flow_id="pensao",
        category_id="trib_just",
        button_label="Pensão Alimentícia",
        title="Pensão Alimentícia (Execução & Reajuste)",
        web_slug="pensao-alimenticia",
        commands=("/pensao",),
        questions=(
            QuestionSpec(
                "cenario",
                "Qual situação da pensão alimentícia deseja calcular?",
                "choice",
                options=(
                    ("execucao_atraso", "Execução / Atraso"),
                    ("reajuste_anual", "Reajuste anual"),
                    ("maioridade_exoneracao", "18 Anos / Faculdade"),
                    ("revisao_valor", "Teto 50% folha"),
                ),
            ),
            QuestionSpec(
                "parcela",
                "Qual o valor atual da parcela mensal da pensão em R$?",
                "decimal",
                options=(("500", "R$ 500"), ("1000", "R$ 1.000")),
            ),
            QuestionSpec(
                "atrasadas",
                "Quantas parcelas estão atrasadas (até 3 últimas cabem prisão)?",
                "int",
                options=(("3", "3 parcelas"), ("6", "6 parcelas")),
                min_int=0,
                max_int=120,
                condition=lambda a: a.get("cenario") == "execucao_atraso",
            ),
            QuestionSpec(
                "base_reaj",
                "O título judicial indexou a pensão no Salário Mínimo ou índice (INPC/IPCA)?",
                "choice",
                options=(
                    ("salario_minimo", "% Salário Mínimo"),
                    ("percentual_indice", "Índice % (INPC)"),
                ),
                condition=lambda a: a.get("cenario") == "reajuste_anual",
            ),
            QuestionSpec(
                "pct_sm",
                "Qual percentual sobre o salário mínimo (ex.: 30)?",
                "decimal",
                max_decimal=Decimal("500.00"),
                options=(("20", "20% SM"), ("30", "30% SM")),
                condition=lambda a: (
                    a.get("cenario") == "reajuste_anual" and a.get("base_reaj") == "salario_minimo"
                ),
            ),
            QuestionSpec(
                "indice_pct",
                "Qual o percentual do índice anual de reajuste (ex.: 4,83)?",
                "decimal",
                max_decimal=Decimal("100.00"),
                options=(("4.83", "4,83%"), ("5.5", "5,50%")),
                condition=lambda a: (
                    a.get("cenario") == "reajuste_anual"
                    and a.get("base_reaj") == "percentual_indice"
                ),
            ),
            QuestionSpec(
                "idade_alim",
                "Qual a idade do alimentando (0 a 100)?",
                "int",
                options=(("18", "18 anos"), ("22", "22 anos")),
                min_int=0,
                max_int=100,
                condition=lambda a: a.get("cenario") == "maioridade_exoneracao",
            ),
            QuestionSpec(
                "estudante",
                "O jovem cursa ensino superior ou técnico?",
                "yes_no",
                condition=lambda a: a.get("cenario") == "maioridade_exoneracao",
            ),
            QuestionSpec(
                "ganhos_liq",
                "Quais são os ganhos líquidos mensais do alimentante em R$?",
                "decimal",
                options=(("3000", "R$ 3.000"), ("5000", "R$ 5.000")),
                condition=lambda a: a.get("cenario") == "revisao_valor",
            ),
        ),
        evaluate=_eval_pensao,
    ),
)
