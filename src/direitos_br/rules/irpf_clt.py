"""Regras determinísticas de Salário Líquido CLT, INSS progressivo e IRRF (Lei 15.270/2025)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from direitos_br.models import InssFaixaDetalhe, SalarioLiquidoInput, SalarioLiquidoResult
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl, quantize_brl

ZERO = Decimal("0.00")
CEM = Decimal("100")


def _percent(part: Decimal, total: Decimal) -> Decimal:
    if total <= ZERO:
        return ZERO
    return quantize_brl((part * CEM) / total)


def evaluate_salario_liquido(
    inp: SalarioLiquidoInput,
    params: StatutoryParams,
    reference_date: date | None = None,
) -> SalarioLiquidoResult:
    """Calcula INSS progressivo, IRRF com redução da Lei nº 15.270/2025, FGTS e salário líquido."""
    ref_date = reference_date if reference_date is not None else date.today()
    inss_cfg = params.inss_contribuicao
    irrf_cfg = params.irrf

    bruto = quantize_brl(inp.salario_bruto)
    pensao = quantize_brl(inp.pensao_alimenticia)
    outras_legais = quantize_brl(inp.outras_deducoes_legais)
    outros_folha = quantize_brl(inp.outros_descontos_folha)

    # 1) INSS progressivo (EC 103/2019 + Portaria Interministerial MPS/MF 13/2026) ou manual
    inss_faixas: list[InssFaixaDetalhe] = []
    if inp.inss_manual is not None:
        inss_descontado = quantize_brl(inp.inss_manual)
        inss_no_teto = False
    else:
        limites = [
            (1, ZERO, inss_cfg.faixa_1_limite, inss_cfg.faixa_1_aliquota),
            (2, inss_cfg.faixa_1_limite, inss_cfg.faixa_2_limite, inss_cfg.faixa_2_aliquota),
            (3, inss_cfg.faixa_2_limite, inss_cfg.faixa_3_limite, inss_cfg.faixa_3_aliquota),
            (4, inss_cfg.faixa_3_limite, inss_cfg.faixa_4_limite, inss_cfg.faixa_4_aliquota),
        ]
        inss_no_teto = bruto > inss_cfg.faixa_4_limite
        base_inss = min(bruto, inss_cfg.faixa_4_limite)
        raw_total = Decimal("0")
        for faixa_num, piso_ant, teto_faixa, aliq in limites:
            if base_inss <= piso_ant:
                break
            base_faixa = min(base_inss, teto_faixa) - piso_ant
            raw_faixa = base_faixa * aliq
            raw_total += raw_faixa
            inss_faixas.append(
                InssFaixaDetalhe(
                    faixa=faixa_num,
                    aliquota_percentual=quantize_brl(aliq * CEM),
                    base_na_faixa=quantize_brl(base_faixa),
                    contribuicao=quantize_brl(raw_faixa),
                )
            )
        inss_descontado = quantize_brl(raw_total)

    inss_aliq_efetiva = _percent(inss_descontado, bruto)

    # 2) Deduções legais vs desconto simplificado mensal (mais benéfico)
    deducao_deps = quantize_brl(Decimal(inp.numero_dependentes) * irrf_cfg.deducao_por_dependente)
    deducoes_legais_total = quantize_brl(inss_descontado + deducao_deps + pensao + outras_legais)
    desconto_simplificado = irrf_cfg.desconto_simplificado_mensal

    if desconto_simplificado > deducoes_legais_total:
        metodo_deducao: Literal["simplificado", "legal"] = "simplificado"
        deducao_aplicada = desconto_simplificado
    else:
        metodo_deducao = "legal"
        deducao_aplicada = deducoes_legais_total

    base_calculo = max(ZERO, quantize_brl(bruto - deducao_aplicada))

    # 3) Tabela progressiva mensal do IRRF (Lei 15.191/2025)
    if base_calculo <= irrf_cfg.faixa_1_limite:
        irrf_aliq = irrf_cfg.faixa_1_aliquota
        irrf_ded = irrf_cfg.faixa_1_deducao
    elif base_calculo <= irrf_cfg.faixa_2_limite:
        irrf_aliq = irrf_cfg.faixa_2_aliquota
        irrf_ded = irrf_cfg.faixa_2_deducao
    elif base_calculo <= irrf_cfg.faixa_3_limite:
        irrf_aliq = irrf_cfg.faixa_3_aliquota
        irrf_ded = irrf_cfg.faixa_3_deducao
    elif base_calculo <= irrf_cfg.faixa_4_limite:
        irrf_aliq = irrf_cfg.faixa_4_aliquota
        irrf_ded = irrf_cfg.faixa_4_deducao
    else:
        irrf_aliq = irrf_cfg.faixa_5_aliquota
        irrf_ded = irrf_cfg.faixa_5_deducao

    irrf_aliq_marginal_pct = quantize_brl(irrf_aliq * CEM)
    irrf_tabela_progressiva = max(ZERO, quantize_brl(base_calculo * irrf_aliq - irrf_ded))

    # 4) Redução da Lei nº 15.270/2025 (calculada sobre rendimento bruto mensal)
    if bruto <= irrf_cfg.reducao_isencao_limite_rendimento:
        reducao_faixa: Literal["isencao_total", "reducao_gradual", "sem_reducao"] = "isencao_total"
        reducao_potencial = irrf_cfg.reducao_isencao_teto
    elif bruto <= irrf_cfg.reducao_gradual_limite_rendimento:
        reducao_faixa = "reducao_gradual"
        reducao_potencial = max(
            ZERO,
            quantize_brl(
                irrf_cfg.reducao_gradual_constante - irrf_cfg.reducao_gradual_fator * bruto
            ),
        )
    else:
        reducao_faixa = "sem_reducao"
        reducao_potencial = ZERO

    reducao_aplicada = min(irrf_tabela_progressiva, reducao_potencial)
    irrf_devido = quantize_brl(irrf_tabela_progressiva - reducao_aplicada)
    irrf_aliq_efetiva = _percent(irrf_devido, bruto)
    economia_anual = quantize_brl(reducao_aplicada * Decimal("13"))

    # 5) FGTS patronal (informativo) e salário líquido final
    fgts_deposito = quantize_brl(bruto * inss_cfg.fgts_aliquota)
    outros_descontos = quantize_brl(pensao + outros_folha)
    total_descontos = quantize_brl(inss_descontado + irrf_devido + outros_descontos)
    salario_liquido = max(ZERO, quantize_brl(bruto - total_descontos))

    alerts: list[str] = []
    if params.meta.provisional:
        alerts.append(
            "Tabela normativa provisória para o exercício: faixas de INSS e IRRF aguardam "
            "atualização oficial de janeiro."
        )
    if inp.inss_manual is not None:
        alerts.append(
            f"INSS informado manualmente ({format_brl(inss_descontado)}) em vez do cálculo "
            "progressivo automático."
        )
    elif inss_no_teto:
        alerts.append(
            f"Salário bruto acima do teto do RGPS ({format_brl(inss_cfg.faixa_4_limite)}): "
            f"desconto do INSS limitado a {format_brl(inss_descontado)}."
        )
    if reducao_faixa == "isencao_total" and reducao_aplicada > ZERO:
        alerts.append(
            "Isenção total de IRRF pela Lei nº 15.270/2025 (rendimento bruto até "
            f"{format_brl(irrf_cfg.reducao_isencao_limite_rendimento)}): redução de "
            f"{format_brl(reducao_aplicada)} zera o imposto."
        )
    elif reducao_faixa == "reducao_gradual" and reducao_aplicada > ZERO:
        alerts.append(
            "Redução gradual da Lei nº 15.270/2025 aplicada sobre rendimentos de "
            f"{format_brl(irrf_cfg.reducao_isencao_limite_rendimento)} a "
            f"{format_brl(irrf_cfg.reducao_gradual_limite_rendimento)}: desconto de "
            f"{format_brl(reducao_aplicada)} no IRRF."
        )
    if metodo_deducao == "simplificado":
        alerts.append(
            f"Desconto simplificado mensal ({format_brl(desconto_simplificado)}) superou as "
            f"deduções legais ({format_brl(deducoes_legais_total)}) e foi aplicado automaticamente."
        )
    else:
        alerts.append(
            f"Deduções legais ({format_brl(deducoes_legais_total)}) superaram o desconto "
            f"simplificado ({format_brl(desconto_simplificado)}) e foram aplicadas na base do IRRF."
        )

    inss_audit = (
        f"INSS manual considerado na folha: {format_brl(inss_descontado)} "
        f"({inss_aliq_efetiva}% efetiva)."
        if inp.inss_manual is not None
        else f"INSS progressivo (teto {format_brl(inss_cfg.faixa_4_limite)}): "
        f"{format_brl(inss_descontado)} ({inss_aliq_efetiva}% efetiva)."
    )

    audit_trail = [
        f"Salário bruto informado: {format_brl(bruto)}.",
        inss_audit,
        f"Deduções legais ({format_brl(deducoes_legais_total)}) vs. desconto simplificado "
        f"({format_brl(desconto_simplificado)}) -> aplicado método {metodo_deducao}: "
        f"{format_brl(deducao_aplicada)}.",
        f"Base de cálculo IRRF: {format_brl(base_calculo)} -> tabela progressiva "
        f"({irrf_aliq_marginal_pct}%): {format_brl(irrf_tabela_progressiva)}.",
        f"Redução Lei nº 15.270/2025 ({reducao_faixa}) sobre bruto {format_brl(bruto)}: "
        f"-{format_brl(reducao_aplicada)} -> IRRF devido: {format_brl(irrf_devido)} "
        f"({irrf_aliq_efetiva}% efetiva).",
        f"Total descontos: {format_brl(total_descontos)} -> Salário líquido: "
        f"{format_brl(salario_liquido)} "
        f"(FGTS patronal 8% informativo: {format_brl(fgts_deposito)}).",
    ]

    return SalarioLiquidoResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=ref_date,
        salario_bruto=bruto,
        inss_descontado=inss_descontado,
        inss_aliquota_efetiva_percentual=inss_aliq_efetiva,
        inss_no_teto=inss_no_teto,
        inss_faixas=inss_faixas,
        deducoes_legais_total=deducoes_legais_total,
        desconto_simplificado=desconto_simplificado,
        metodo_deducao=metodo_deducao,
        deducao_aplicada=deducao_aplicada,
        base_calculo_irrf=base_calculo,
        irrf_aliquota_marginal_percentual=irrf_aliq_marginal_pct,
        irrf_parcela_deduzir=irrf_ded,
        irrf_tabela_progressiva=irrf_tabela_progressiva,
        reducao_lei_15270_faixa=reducao_faixa,
        reducao_lei_15270_aplicada=reducao_aplicada,
        irrf_devido=irrf_devido,
        irrf_aliquota_efetiva_percentual=irrf_aliq_efetiva,
        economia_anual_lei_15270=economia_anual,
        fgts_deposito_empregador=fgts_deposito,
        outros_descontos=outros_descontos,
        total_descontos=total_descontos,
        salario_liquido=salario_liquido,
        alerts=alerts,
        legal_basis=[inss_cfg.legal_basis, irrf_cfg.legal_basis],
        audit_trail=audit_trail,
    )
