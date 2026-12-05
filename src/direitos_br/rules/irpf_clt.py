"""Regras determinísticas de Salário Líquido CLT, INSS progressivo e IRRF (Lei 15.270/2025)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

from direitos_br.models import InssFaixaDetalhe, SalarioLiquidoInput, SalarioLiquidoResult
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl, quantize_brl

ZERO = Decimal("0.00")
CEM = Decimal("100")


@dataclass(frozen=True)
class IrrfBreakdown:
    """Detalhamento completo da apuração mensal/exclusiva de IRRF (Lei nº 15.270/2025)."""

    deducoes_legais_total: Decimal
    desconto_simplificado: Decimal
    metodo_deducao: Literal["simplificado", "legal"]
    deducao_aplicada: Decimal
    base_calculo_irrf: Decimal
    aliquota_marginal_percentual: Decimal
    parcela_deduzir: Decimal
    irrf_tabela_progressiva: Decimal
    reducao_lei_15270_faixa: Literal["isencao_total", "reducao_gradual", "sem_reducao"]
    reducao_lei_15270_aplicada: Decimal
    irrf_devido: Decimal


def _percent(part: Decimal, total: Decimal) -> Decimal:
    if total <= ZERO:
        return ZERO
    return quantize_brl((part * CEM) / total)


def compute_inss_progressivo(
    base_bruta: Decimal,
    params: StatutoryParams,
) -> tuple[Decimal, bool, list[InssFaixaDetalhe]]:
    """Calcula contribuição previdenciária progressiva por faixa salarial (EC 103/2019)."""
    bruto = quantize_brl(base_bruta)
    if bruto <= ZERO:
        return ZERO, False, []

    inss_cfg = params.inss_contribuicao
    limites = [
        (1, ZERO, inss_cfg.faixa_1_limite, inss_cfg.faixa_1_aliquota),
        (2, inss_cfg.faixa_1_limite, inss_cfg.faixa_2_limite, inss_cfg.faixa_2_aliquota),
        (3, inss_cfg.faixa_2_limite, inss_cfg.faixa_3_limite, inss_cfg.faixa_3_aliquota),
        (4, inss_cfg.faixa_3_limite, inss_cfg.faixa_4_limite, inss_cfg.faixa_4_aliquota),
    ]
    inss_no_teto = bruto > inss_cfg.faixa_4_limite
    base_inss = min(bruto, inss_cfg.faixa_4_limite)
    raw_total = Decimal("0")
    inss_faixas: list[InssFaixaDetalhe] = []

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

    return quantize_brl(raw_total), inss_no_teto, inss_faixas


def compute_irrf_2026(
    *,
    rendimento_tributavel: Decimal,
    inss_dedutivel: Decimal,
    numero_dependentes: int,
    pensao_alimenticia: Decimal,
    outras_deducoes_legais: Decimal,
    params: StatutoryParams,
) -> IrrfBreakdown:
    """Apura IRRF comparando desconto simplificado vs. deduções legais + redução Lei 15.270."""
    bruto = quantize_brl(rendimento_tributavel)
    inss_val = quantize_brl(inss_dedutivel)
    pensao = quantize_brl(pensao_alimenticia)
    outras_legais = quantize_brl(outras_deducoes_legais)
    irrf_cfg = params.irrf

    if bruto <= ZERO:
        return IrrfBreakdown(
            deducoes_legais_total=ZERO,
            desconto_simplificado=irrf_cfg.desconto_simplificado_mensal,
            metodo_deducao="simplificado",
            deducao_aplicada=irrf_cfg.desconto_simplificado_mensal,
            base_calculo_irrf=ZERO,
            aliquota_marginal_percentual=ZERO,
            parcela_deduzir=ZERO,
            irrf_tabela_progressiva=ZERO,
            reducao_lei_15270_faixa="isencao_total",
            reducao_lei_15270_aplicada=ZERO,
            irrf_devido=ZERO,
        )

    deducao_deps = quantize_brl(Decimal(numero_dependentes) * irrf_cfg.deducao_por_dependente)
    deducoes_legais_total = quantize_brl(inss_val + deducao_deps + pensao + outras_legais)
    desconto_simplificado = irrf_cfg.desconto_simplificado_mensal

    if desconto_simplificado > deducoes_legais_total:
        metodo_deducao: Literal["simplificado", "legal"] = "simplificado"
        deducao_aplicada = desconto_simplificado
    else:
        metodo_deducao = "legal"
        deducao_aplicada = deducoes_legais_total

    base_calculo = max(ZERO, quantize_brl(bruto - deducao_aplicada))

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

    return IrrfBreakdown(
        deducoes_legais_total=deducoes_legais_total,
        desconto_simplificado=desconto_simplificado,
        metodo_deducao=metodo_deducao,
        deducao_aplicada=deducao_aplicada,
        base_calculo_irrf=base_calculo,
        aliquota_marginal_percentual=irrf_aliq_marginal_pct,
        parcela_deduzir=irrf_ded,
        irrf_tabela_progressiva=irrf_tabela_progressiva,
        reducao_lei_15270_faixa=reducao_faixa,
        reducao_lei_15270_aplicada=reducao_aplicada,
        irrf_devido=irrf_devido,
    )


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
        inss_descontado, inss_no_teto, inss_faixas = compute_inss_progressivo(bruto, params)

    inss_aliq_efetiva = _percent(inss_descontado, bruto)

    # 2) IRRF comparando simplificado x deduções legais + redução Lei nº 15.270/2025
    irrf = compute_irrf_2026(
        rendimento_tributavel=bruto,
        inss_dedutivel=inss_descontado,
        numero_dependentes=inp.numero_dependentes,
        pensao_alimenticia=pensao,
        outras_deducoes_legais=outras_legais,
        params=params,
    )
    irrf_aliq_efetiva = _percent(irrf.irrf_devido, bruto)
    economia_anual = quantize_brl(irrf.reducao_lei_15270_aplicada * Decimal("13"))

    # 3) FGTS patronal (informativo), Salário-Família (isento) e salário líquido final
    fgts_deposito = quantize_brl(bruto * inss_cfg.fgts_aliquota)
    outros_descontos = quantize_brl(pensao + outros_folha)
    total_descontos = quantize_brl(inss_descontado + irrf.irrf_devido + outros_descontos)

    ben_cfg = params.inss_beneficios
    dependentes_sf = inp.dependentes_salario_familia
    salario_familia_elegivel = False
    salario_familia_cotas = 0
    salario_familia_valor = ZERO
    if dependentes_sf > 0 and bruto <= ben_cfg.salario_familia_limite_renda:
        salario_familia_elegivel = True
        salario_familia_cotas = dependentes_sf
        salario_familia_valor = quantize_brl(ben_cfg.salario_familia_cota * Decimal(dependentes_sf))

    salario_liquido = max(ZERO, quantize_brl(bruto - total_descontos + salario_familia_valor))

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
    if irrf.reducao_lei_15270_faixa == "isencao_total" and irrf.reducao_lei_15270_aplicada > ZERO:
        alerts.append(
            "Isenção total de IRRF pela Lei nº 15.270/2025 (rendimento bruto até "
            f"{format_brl(irrf_cfg.reducao_isencao_limite_rendimento)}): redução de "
            f"{format_brl(irrf.reducao_lei_15270_aplicada)} zera o imposto."
        )
    elif (
        irrf.reducao_lei_15270_faixa == "reducao_gradual" and irrf.reducao_lei_15270_aplicada > ZERO
    ):
        alerts.append(
            "Redução gradual da Lei nº 15.270/2025 aplicada sobre rendimentos de "
            f"{format_brl(irrf_cfg.reducao_isencao_limite_rendimento)} a "
            f"{format_brl(irrf_cfg.reducao_gradual_limite_rendimento)}: desconto de "
            f"{format_brl(irrf.reducao_lei_15270_aplicada)} no IRRF."
        )
    if irrf.metodo_deducao == "simplificado":
        alerts.append(
            f"Desconto simplificado mensal ({format_brl(irrf.desconto_simplificado)}) superou as "
            f"deduções legais ({format_brl(irrf.deducoes_legais_total)}) e foi aplicado "
            "automaticamente."
        )
    else:
        alerts.append(
            f"Deduções legais ({format_brl(irrf.deducoes_legais_total)}) superaram o desconto "
            f"simplificado ({format_brl(irrf.desconto_simplificado)}) e foram aplicadas na base "
            "do IRRF."
        )
    if salario_familia_elegivel:
        alerts.append(
            f"Salário-Família elegível ({dependentes_sf} cota(s) de "
            f"{format_brl(ben_cfg.salario_familia_cota)}): +{format_brl(salario_familia_valor)} "
            "acrescidos ao salário líquido (isento de INSS e IRRF)."
        )
    elif dependentes_sf > 0:
        alerts.append(
            f"Salário bruto ({format_brl(bruto)}) excede o limite de "
            f"{format_brl(ben_cfg.salario_familia_limite_renda)} para recebimento de "
            "Salário-Família."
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
        f"Deduções legais ({format_brl(irrf.deducoes_legais_total)}) vs. desconto simplificado "
        f"({format_brl(irrf.desconto_simplificado)}) -> aplicado método {irrf.metodo_deducao}: "
        f"{format_brl(irrf.deducao_aplicada)}.",
        f"Base de cálculo IRRF: {format_brl(irrf.base_calculo_irrf)} -> tabela progressiva "
        f"({irrf.aliquota_marginal_percentual}%): {format_brl(irrf.irrf_tabela_progressiva)}.",
        f"Redução Lei nº 15.270/2025 ({irrf.reducao_lei_15270_faixa}) sobre bruto "
        f"{format_brl(bruto)}: -{format_brl(irrf.reducao_lei_15270_aplicada)} -> IRRF devido: "
        f"{format_brl(irrf.irrf_devido)} ({irrf_aliq_efetiva}% efetiva).",
        f"Total descontos: {format_brl(total_descontos)} -> Salário líquido: "
        f"{format_brl(salario_liquido)} "
        f"(FGTS patronal 8% informativo: {format_brl(fgts_deposito)}).",
    ]
    if salario_familia_elegivel:
        audit_trail.append(
            f"Salário-Família (limite {format_brl(ben_cfg.salario_familia_limite_renda)}): "
            f"+{format_brl(salario_familia_valor)} ({dependentes_sf} cota(s))."
        )

    return SalarioLiquidoResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=ref_date,
        salario_bruto=bruto,
        inss_descontado=inss_descontado,
        inss_aliquota_efetiva_percentual=inss_aliq_efetiva,
        inss_no_teto=inss_no_teto,
        inss_faixas=inss_faixas,
        deducoes_legais_total=irrf.deducoes_legais_total,
        desconto_simplificado=irrf.desconto_simplificado,
        metodo_deducao=irrf.metodo_deducao,
        deducao_aplicada=irrf.deducao_aplicada,
        base_calculo_irrf=irrf.base_calculo_irrf,
        irrf_aliquota_marginal_percentual=irrf.aliquota_marginal_percentual,
        irrf_parcela_deduzir=irrf.parcela_deduzir,
        irrf_tabela_progressiva=irrf.irrf_tabela_progressiva,
        reducao_lei_15270_faixa=irrf.reducao_lei_15270_faixa,
        reducao_lei_15270_aplicada=irrf.reducao_lei_15270_aplicada,
        irrf_devido=irrf.irrf_devido,
        irrf_aliquota_efetiva_percentual=irrf_aliq_efetiva,
        economia_anual_lei_15270=economia_anual,
        fgts_deposito_empregador=fgts_deposito,
        outros_descontos=outros_descontos,
        total_descontos=total_descontos,
        salario_familia_elegivel=salario_familia_elegivel,
        salario_familia_cotas=salario_familia_cotas,
        salario_familia_valor=salario_familia_valor,
        salario_liquido=salario_liquido,
        alerts=alerts,
        legal_basis=[inss_cfg.legal_basis, irrf_cfg.legal_basis],
        audit_trail=audit_trail,
    )
