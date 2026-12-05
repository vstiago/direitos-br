"""Regras determinísticas de Rescisão Trabalhista CLT, encargos separados e FGTS."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from direitos_br.models import RescisaoCltInput, RescisaoCltResult
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl, quantize_brl
from direitos_br.rules.irpf_clt import compute_inss_progressivo, compute_irrf_2026

ZERO = Decimal("0.00")
CEM = Decimal("100")


def evaluate_rescisao_clt(
    inp: RescisaoCltInput,
    params: StatutoryParams,
    reference_date: date | None = None,
) -> RescisaoCltResult:
    """Calcula verbas rescisórias TRCT, INSS/IRRF separados, multa FGTS e elegibilidade."""
    ref_date = reference_date if reference_date is not None else date.today()
    bruto = quantize_brl(inp.salario_bruto)
    alerts: list[str] = []

    if params.meta.provisional:
        alerts.append(
            "Tabela normativa provisória para o exercício: faixas de INSS e IRRF aguardam "
            "atualização oficial de janeiro."
        )

    # 1) Saldo de salário (dias trabalhados no mês / 30)
    saldo_salario = quantize_brl((bruto * Decimal(inp.dias_trabalhados_no_mes)) / Decimal("30"))

    # 2) Aviso prévio (Lei nº 12.506/2011; CLT art. 484-A e art. 487)
    if inp.tipo_rescisao in {"sem_justa_causa", "acordo_mutuo"}:
        dias_aviso_lei = min(90, 30 + 3 * inp.anos_completos_empresa)
    elif inp.tipo_rescisao == "pedido_demissao":
        dias_aviso_lei = 30
    else:
        dias_aviso_lei = 0

    aviso_indenizado = ZERO
    desconto_aviso = ZERO
    avos_projecao = 0

    if inp.tipo_rescisao == "sem_justa_causa" and inp.aviso_previo == "indenizado":
        aviso_indenizado = quantize_brl((bruto * Decimal(dias_aviso_lei)) / Decimal("30"))
        if inp.incluir_projecao_aviso_previo:
            avos_projecao = dias_aviso_lei // 30
    elif inp.tipo_rescisao == "acordo_mutuo" and inp.aviso_previo == "indenizado":
        aviso_integral = quantize_brl((bruto * Decimal(dias_aviso_lei)) / Decimal("30"))
        aviso_indenizado = quantize_brl(aviso_integral / Decimal("2"))
        if inp.incluir_projecao_aviso_previo:
            avos_projecao = dias_aviso_lei // 30
        alerts.append(
            "Acordo mútuo (CLT art. 484-A): aviso prévio indenizado pago pela metade (50%), "
            "multa FGTS de 20% e saque limitado a 80% da conta vinculada."
        )
    elif inp.tipo_rescisao == "pedido_demissao" and inp.aviso_previo == "nao_cumprido":
        desconto_aviso = bruto
        alerts.append(
            "Pedido de demissão sem cumprimento de aviso prévio: aplicado desconto legal de "
            f"1 salário ({format_brl(desconto_aviso)}, CLT art. 487, par. 2º)."
        )
    elif inp.tipo_rescisao == "acordo_mutuo":
        alerts.append(
            "Acordo mútuo (CLT art. 484-A): multa FGTS de 20% e saque de até 80% do FGTS, "
            "sem direito ao Seguro-Desemprego."
        )

    # 3) 13º salário proporcional (tributação exclusiva)
    if inp.tipo_rescisao == "justa_causa":
        decimo_avos = 0
        decimo_prop = ZERO
    else:
        raw_decimo_avos = inp.meses_trabalhados_no_ano + avos_projecao
        if raw_decimo_avos > 12:
            alerts.append(
                f"Soma de 13º ({inp.meses_trabalhados_no_ano}) + projeção do aviso "
                f"({avos_projecao}) excede 12 avos e foi limitada a 12/12 no ano-calendário."
            )
        decimo_avos = min(12, raw_decimo_avos)
        decimo_prop = quantize_brl((bruto * Decimal(decimo_avos)) / Decimal("12"))

    # 4) Férias vencidas e proporcionais + 1/3 constitucional (isentas de INSS/IRRF na rescisão)
    ferias_vencidas = quantize_brl(bruto * Decimal(inp.ferias_vencidas_periodos))
    terco_ferias_vencidas = quantize_brl(ferias_vencidas / Decimal("3"))

    if inp.tipo_rescisao == "justa_causa":
        ferias_prop_avos = 0
        ferias_prop = ZERO
        terco_ferias_prop = ZERO
        alerts.append(
            "Dispensa por justa causa (CLT art. 482): assegura apenas saldo de salário e "
            "eventuais férias vencidas + 1/3 (sem 13º proporcional, férias proporcionais, "
            "multa FGTS ou Seguro-Desemprego)."
        )
    else:
        raw_ferias_avos = inp.meses_ferias_proporcionais + avos_projecao
        if raw_ferias_avos > 12:
            alerts.append(
                f"Férias proporcionais ({inp.meses_ferias_proporcionais}) + projeção do aviso "
                f"({avos_projecao}) ultrapassa 12/12 avos: considere registrar 1 período "
                "adicional em férias vencidas se completar novo período aquisitivo."
            )
        ferias_prop_avos = min(12, raw_ferias_avos)
        ferias_prop = quantize_brl((bruto * Decimal(ferias_prop_avos)) / Decimal("12"))
        terco_ferias_prop = quantize_brl(ferias_prop / Decimal("3"))

    # 5) Tributação separada: Saldo vs. 13º proporcional (férias e aviso indenizados isentos)
    inss_saldo, _, _ = compute_inss_progressivo(saldo_salario, params)
    irrf_saldo = compute_irrf_2026(
        rendimento_tributavel=saldo_salario,
        inss_dedutivel=inss_saldo,
        numero_dependentes=inp.numero_dependentes,
        pensao_alimenticia=inp.pensao_alimenticia,
        outras_deducoes_legais=ZERO,
        params=params,
    ).irrf_devido

    inss_13, _, _ = compute_inss_progressivo(decimo_prop, params)
    irrf_13 = compute_irrf_2026(
        rendimento_tributavel=decimo_prop,
        inss_dedutivel=inss_13,
        numero_dependentes=inp.numero_dependentes,
        pensao_alimenticia=ZERO,
        outras_deducoes_legais=ZERO,
        params=params,
    ).irrf_devido

    adiant_solicitado = quantize_brl(inp.adiantamento_13_recebido)
    if adiant_solicitado > decimo_prop:
        alerts.append(
            f"Adiantamento de 13º informado ({format_brl(adiant_solicitado)}) supera o 13º "
            f"proporcional devido ({format_brl(decimo_prop)}); desconto limitado ao bruto do 13º."
        )
    desconto_adiantamento_13 = min(decimo_prop, adiant_solicitado)

    total_proventos = quantize_brl(
        saldo_salario
        + aviso_indenizado
        + decimo_prop
        + ferias_vencidas
        + terco_ferias_vencidas
        + ferias_prop
        + terco_ferias_prop
    )
    total_descontos = quantize_brl(
        inss_saldo + irrf_saldo + inss_13 + irrf_13 + desconto_aviso + desconto_adiantamento_13
    )
    liquido_trct = max(ZERO, quantize_brl(total_proventos - total_descontos))

    # 6) FGTS rescisório (Súmula 305 TST) + Multa + Seguro-Desemprego
    fgts_base = quantize_brl(saldo_salario + decimo_prop + aviso_indenizado)
    fgts_deposito_rescisao = quantize_brl(fgts_base * params.inss_contribuicao.fgts_aliquota)
    base_multa_fgts = quantize_brl(quantize_brl(inp.saldo_fgts) + fgts_deposito_rescisao)

    if inp.tipo_rescisao == "sem_justa_causa":
        multa_ratio = Decimal("0.40")
        fgts_saque_permitido = True
        fgts_saque_pct = 100
        direito_sd = True
    elif inp.tipo_rescisao == "acordo_mutuo":
        multa_ratio = Decimal("0.20")
        fgts_saque_permitido = True
        fgts_saque_pct = 80
        direito_sd = False
    elif inp.tipo_rescisao == "termino_contrato_prazo":
        multa_ratio = Decimal("0.00")
        fgts_saque_permitido = True
        fgts_saque_pct = 100
        direito_sd = False
    else:
        multa_ratio = Decimal("0.00")
        fgts_saque_permitido = False
        fgts_saque_pct = 0
        direito_sd = False

    fgts_multa_aliquota_pct = quantize_brl(multa_ratio * CEM)
    fgts_multa_rescisoria = quantize_brl(base_multa_fgts * multa_ratio)
    fgts_conta_total = quantize_brl(base_multa_fgts + fgts_multa_rescisoria)
    fgts_total_saque = (
        quantize_brl((fgts_conta_total * Decimal(fgts_saque_pct)) / CEM)
        if fgts_saque_permitido
        else ZERO
    )
    total_geral = quantize_brl(liquido_trct + fgts_total_saque)

    ferias_total_trct = ferias_vencidas + terco_ferias_vencidas + ferias_prop + terco_ferias_prop
    audit_trail = [
        (
            f"Modalidade: {inp.tipo_rescisao} | Aviso: {inp.aviso_previo} "
            f"({dias_aviso_lei}d Lei 12.506, +{avos_projecao} avo(s))."
        ),
        (
            f"Proventos TRCT: Saldo {format_brl(saldo_salario)} + Aviso ind. "
            f"{format_brl(aviso_indenizado)} + 13º ({decimo_avos}/12) {format_brl(decimo_prop)} + "
            f"Férias c/ 1/3 {format_brl(ferias_total_trct)} = {format_brl(total_proventos)}."
        ),
        (
            f"Descontos TRCT separados: Saldo ({format_brl(inss_saldo)} / "
            f"{format_brl(irrf_saldo)}) + 13º ({format_brl(inss_13)} / {format_brl(irrf_13)}) + "
            f"Aviso/Adiant. {format_brl(desconto_aviso + desconto_adiantamento_13)} "
            f"= {format_brl(total_descontos)}."
        ),
        (
            f"Líquido TRCT: {format_brl(liquido_trct)} | FGTS mês "
            f"{format_brl(fgts_deposito_rescisao)} + Multa ({fgts_multa_aliquota_pct}%): "
            f"{format_brl(fgts_multa_rescisoria)} | Saque FGTS: "
            f"{format_brl(fgts_total_saque)} -> Total geral: {format_brl(total_geral)}."
        ),
    ]

    legal_basis = [
        (
            "CLT (arts. 477, 482, 484-A e 487) e Lei nº 12.506/2011 "
            "(aviso prévio proporcional até 90 dias)"
        ),
        "Lei nº 8.036/1990 (FGTS 8% e multa de 40%/20%) e Súmula 305 TST",
        params.inss_contribuicao.legal_basis,
        params.irrf.legal_basis,
    ]

    return RescisaoCltResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=ref_date,
        tipo_rescisao=inp.tipo_rescisao,
        aviso_previo_dias_lei_12506=dias_aviso_lei,
        avos_projecao_aviso=avos_projecao,
        saldo_salario=saldo_salario,
        aviso_previo_indenizado=aviso_indenizado,
        desconto_aviso_previo=desconto_aviso,
        decimo_terceiro_avos=decimo_avos,
        decimo_terceiro_proporcional=decimo_prop,
        ferias_vencidas=ferias_vencidas,
        terco_ferias_vencidas=terco_ferias_vencidas,
        ferias_proporcionais_avos=ferias_prop_avos,
        ferias_proporcionais=ferias_prop,
        terco_ferias_proporcionais=terco_ferias_prop,
        total_proventos_trct=total_proventos,
        inss_sobre_saldo_salario=inss_saldo,
        irrf_sobre_saldo_salario=irrf_saldo,
        inss_sobre_decimo_terceiro=inss_13,
        irrf_sobre_decimo_terceiro=irrf_13,
        desconto_adiantamento_13=desconto_adiantamento_13,
        total_descontos_trct=total_descontos,
        liquido_rescisao_trct=liquido_trct,
        fgts_deposito_rescisao=fgts_deposito_rescisao,
        fgts_multa_aliquota_percentual=fgts_multa_aliquota_pct,
        fgts_multa_rescisoria=fgts_multa_rescisoria,
        fgts_saque_permitido=fgts_saque_permitido,
        fgts_saque_percentual=fgts_saque_pct,
        fgts_total_estimado_saque=fgts_total_saque,
        total_geral_com_fgts=total_geral,
        direito_seguro_desemprego=direito_sd,
        alerts=alerts,
        legal_basis=legal_basis,
        audit_trail=audit_trail,
    )
