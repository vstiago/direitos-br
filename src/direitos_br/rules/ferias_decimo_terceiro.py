"""Regras determinísticas de Férias CLT (c/ abono pecuniário) e 13º Salário 2026/2027."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from direitos_br.models import (
    DecimoTerceiroInput,
    DecimoTerceiroResult,
    FeriasInput,
    FeriasResult,
)
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl, quantize_brl
from direitos_br.rules.irpf_clt import compute_inss_progressivo, compute_irrf_2026

ZERO = Decimal("0.00")


def evaluate_ferias(
    inp: FeriasInput,
    params: StatutoryParams,
    reference_date: date | None = None,
) -> FeriasResult:
    """Calcula férias CLT, terço constitucional, abono pecuniário isento e adiantamento de 13º."""
    ref_date = reference_date if reference_date is not None else date.today()
    remuneracao_base = quantize_brl(inp.salario_bruto + inp.media_variaveis)
    alerts: list[str] = []

    if params.meta.provisional:
        alerts.append(
            "Tabela normativa provisória para o exercício: faixas de INSS e IRRF aguardam "
            "atualização oficial de janeiro."
        )

    valor_ferias_gozadas = quantize_brl((remuneracao_base * Decimal(inp.dias_gozo)) / Decimal("30"))
    terco_ferias_gozadas = quantize_brl(valor_ferias_gozadas / Decimal("3"))
    base_tributavel = quantize_brl(valor_ferias_gozadas + terco_ferias_gozadas)

    valor_abono = quantize_brl(
        (remuneracao_base * Decimal(inp.dias_abono_pecuniario)) / Decimal("30")
    )
    terco_abono = quantize_brl(valor_abono / Decimal("3"))
    total_abono_isento = quantize_brl(valor_abono + terco_abono)
    if inp.dias_abono_pecuniario > 0:
        alerts.append(
            f"Abono pecuniário ({inp.dias_abono_pecuniario}d) e seu terço constitucional "
            f"({format_brl(total_abono_isento)}) são isentos de INSS e IRRF (CLT art. 143/144)."
        )

    adiantamento_13 = (
        quantize_brl(remuneracao_base / Decimal("2")) if inp.adiantar_primeira_parcela_13 else ZERO
    )
    if adiantamento_13 > ZERO:
        alerts.append(
            f"Adiantamento de 1ª parcela do 13º ({format_brl(adiantamento_13)}) não sofre "
            "desconto de INSS ou IRRF nas férias; os tributos incidem sobre o 13º na 2ª parcela."
        )

    total_bruto = quantize_brl(base_tributavel + total_abono_isento + adiantamento_13)

    inss_descontado, _, _ = compute_inss_progressivo(base_tributavel, params)
    irrf = compute_irrf_2026(
        rendimento_tributavel=base_tributavel,
        inss_dedutivel=inss_descontado,
        numero_dependentes=inp.numero_dependentes,
        pensao_alimenticia=inp.pensao_alimenticia,
        outras_deducoes_legais=inp.outras_deducoes_legais,
        params=params,
    )
    pensao = quantize_brl(inp.pensao_alimenticia)
    total_descontos = quantize_brl(inss_descontado + irrf.irrf_devido + pensao)
    valor_liquido = max(ZERO, quantize_brl(total_bruto - total_descontos))

    audit_trail = [
        (
            f"Remuneração base: {format_brl(remuneracao_base)} | Férias ({inp.dias_gozo}d) "
            f"{format_brl(valor_ferias_gozadas)} + 1/3 {format_brl(terco_ferias_gozadas)} "
            f"= Base tributável {format_brl(base_tributavel)}."
        ),
        (
            f"Abono pecuniário ({inp.dias_abono_pecuniario}d c/ 1/3 isento): "
            f"{format_brl(total_abono_isento)} | Adiant. 13º: {format_brl(adiantamento_13)} -> "
            f"Total bruto: {format_brl(total_bruto)}."
        ),
        (
            f"INSS {format_brl(inss_descontado)} + IRRF ({irrf.metodo_deducao}, "
            f"redução -{format_brl(irrf.reducao_lei_15270_aplicada)}) "
            f"{format_brl(irrf.irrf_devido)} + Pensão {format_brl(pensao)} "
            f"= Líquido férias: {format_brl(valor_liquido)}."
        ),
    ]

    return FeriasResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=ref_date,
        remuneracao_base=remuneracao_base,
        dias_gozo=inp.dias_gozo,
        dias_abono_pecuniario=inp.dias_abono_pecuniario,
        valor_ferias_gozadas=valor_ferias_gozadas,
        terco_ferias_gozadas=terco_ferias_gozadas,
        base_tributavel=base_tributavel,
        valor_abono_pecuniario=valor_abono,
        terco_abono_pecuniario=terco_abono,
        total_abono_isento=total_abono_isento,
        adiantamento_primeira_parcela_13=adiantamento_13,
        total_bruto=total_bruto,
        inss_descontado=inss_descontado,
        metodo_deducao_irrf=irrf.metodo_deducao,
        base_calculo_irrf=irrf.base_calculo_irrf,
        irrf_tabela_progressiva=irrf.irrf_tabela_progressiva,
        reducao_lei_15270_aplicada=irrf.reducao_lei_15270_aplicada,
        irrf_devido=irrf.irrf_devido,
        pensao_alimenticia=pensao,
        total_descontos=total_descontos,
        valor_liquido=valor_liquido,
        alerts=alerts,
        legal_basis=[
            "CLT (arts. 129 a 145) e CF/1988 art. 7º, XVII (adicional de 1/3); Súmula 386 STJ",
            params.inss_contribuicao.legal_basis,
            params.irrf.legal_basis,
        ],
        audit_trail=audit_trail,
    )


def evaluate_decimo_terceiro(
    inp: DecimoTerceiroInput,
    params: StatutoryParams,
    reference_date: date | None = None,
) -> DecimoTerceiroResult:
    """Calcula 13º salário integral/proporcional, 1ª e 2ª parcelas, INSS e IRRF exclusivo."""
    ref_date = reference_date if reference_date is not None else date.today()
    remuneracao_base = quantize_brl(inp.salario_bruto + inp.media_variaveis)
    alerts: list[str] = []

    if params.meta.provisional:
        alerts.append(
            "Tabela normativa provisória para o exercício: faixas de INSS e IRRF aguardam "
            "atualização oficial de janeiro."
        )

    valor_bruto_total = quantize_brl(
        (remuneracao_base * Decimal(inp.meses_trabalhados)) / Decimal("12")
    )
    primeira_parcela = (
        quantize_brl(inp.adiantamento_ja_recebido)
        if inp.adiantamento_ja_recebido is not None
        else quantize_brl(valor_bruto_total / Decimal("2"))
    )

    inss_descontado, _, _ = compute_inss_progressivo(valor_bruto_total, params)
    irrf = compute_irrf_2026(
        rendimento_tributavel=valor_bruto_total,
        inss_dedutivel=inss_descontado,
        numero_dependentes=inp.numero_dependentes,
        pensao_alimenticia=inp.pensao_alimenticia,
        outras_deducoes_legais=inp.outras_deducoes_legais,
        params=params,
    )
    pensao = quantize_brl(inp.pensao_alimenticia)
    total_descontos = quantize_brl(inss_descontado + irrf.irrf_devido + pensao)
    valor_liquido_total = max(ZERO, quantize_brl(valor_bruto_total - total_descontos))

    if primeira_parcela > valor_liquido_total:
        alerts.append(
            f"Adiantamento da 1ª parcela ({format_brl(primeira_parcela)}) supera o líquido "
            f"total apurado ({format_brl(valor_liquido_total)}); 2ª parcela ajustada para R$ 0,00."
        )
    segunda_parcela_liquida = max(ZERO, quantize_brl(valor_liquido_total - primeira_parcela))
    fgts_total = quantize_brl(valor_bruto_total * params.inss_contribuicao.fgts_aliquota)

    if irrf.reducao_lei_15270_aplicada > ZERO:
        alerts.append(
            f"Redução Lei nº 15.270/2025 ({irrf.reducao_lei_15270_faixa}, art. 3º-A par. 3º) "
            f"aplicada no IRRF exclusivo do 13º: -{format_brl(irrf.reducao_lei_15270_aplicada)}."
        )

    audit_trail = [
        (
            f"13º bruto ({inp.meses_trabalhados}/12 de {format_brl(remuneracao_base)}): "
            f"{format_brl(valor_bruto_total)} | 1ª parcela: {format_brl(primeira_parcela)}."
        ),
        (
            f"Descontos na 2ª parcela: INSS {format_brl(inss_descontado)} + IRRF exclusivo "
            f"({irrf.metodo_deducao}, redução -{format_brl(irrf.reducao_lei_15270_aplicada)}) "
            f"{format_brl(irrf.irrf_devido)} + Pensão {format_brl(pensao)}."
        ),
        (
            f"Líquido total: {format_brl(valor_liquido_total)} | 2ª parcela líquida: "
            f"{format_brl(segunda_parcela_liquida)} | FGTS patronal (8%): {format_brl(fgts_total)}."
        ),
    ]

    return DecimoTerceiroResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=ref_date,
        remuneracao_base=remuneracao_base,
        meses_trabalhados=inp.meses_trabalhados,
        valor_bruto_total=valor_bruto_total,
        primeira_parcela=primeira_parcela,
        inss_descontado=inss_descontado,
        metodo_deducao_irrf=irrf.metodo_deducao,
        base_calculo_irrf=irrf.base_calculo_irrf,
        irrf_tabela_progressiva=irrf.irrf_tabela_progressiva,
        reducao_lei_15270_faixa=irrf.reducao_lei_15270_faixa,
        reducao_lei_15270_aplicada=irrf.reducao_lei_15270_aplicada,
        irrf_devido=irrf.irrf_devido,
        pensao_alimenticia=pensao,
        total_descontos=total_descontos,
        valor_liquido_total=valor_liquido_total,
        segunda_parcela_liquida=segunda_parcela_liquida,
        fgts_total_empregador=fgts_total,
        alerts=alerts,
        legal_basis=[
            "Lei nº 4.090/1962 e Lei nº 4.749/1965 (13º salário e adiantamento da 1ª parcela)",
            params.inss_contribuicao.legal_basis,
            params.irrf.legal_basis,
        ],
        audit_trail=audit_trail,
    )
