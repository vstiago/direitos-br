"""Regras determinísticas de MEI (DAS, teto, desenquadramento) e Comparador CLT vs. PJ."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from direitos_br.models import (
    ComparadorCltPjInput,
    ComparadorCltPjResult,
    DecimoTerceiroInput,
    FeriasInput,
    MeiInput,
    MeiResult,
    SalarioLiquidoInput,
)
from direitos_br.params import SimplesNacionalParams, StatutoryParams
from direitos_br.rules.common import format_brl, quantize_brl
from direitos_br.rules.ferias_decimo_terceiro import evaluate_decimo_terceiro, evaluate_ferias
from direitos_br.rules.irpf_clt import compute_irrf_2026, evaluate_salario_liquido

ZERO = Decimal("0.00")
CEM = Decimal("100")


def _select_simples_bracket(
    rbt12: Decimal,
    anexo: Literal["anexo_3", "anexo_5"],
    sn: SimplesNacionalParams,
) -> tuple[Decimal, Decimal]:
    if anexo == "anexo_3":
        brackets = [
            (sn.anexo_3_faixa_1_limite, sn.anexo_3_faixa_1_aliquota, sn.anexo_3_faixa_1_deducao),
            (sn.anexo_3_faixa_2_limite, sn.anexo_3_faixa_2_aliquota, sn.anexo_3_faixa_2_deducao),
            (sn.anexo_3_faixa_3_limite, sn.anexo_3_faixa_3_aliquota, sn.anexo_3_faixa_3_deducao),
            (sn.anexo_3_faixa_4_limite, sn.anexo_3_faixa_4_aliquota, sn.anexo_3_faixa_4_deducao),
            (sn.anexo_3_faixa_5_limite, sn.anexo_3_faixa_5_aliquota, sn.anexo_3_faixa_5_deducao),
            (sn.anexo_3_faixa_6_limite, sn.anexo_3_faixa_6_aliquota, sn.anexo_3_faixa_6_deducao),
        ]
    else:
        brackets = [
            (sn.anexo_5_faixa_1_limite, sn.anexo_5_faixa_1_aliquota, sn.anexo_5_faixa_1_deducao),
            (sn.anexo_5_faixa_2_limite, sn.anexo_5_faixa_2_aliquota, sn.anexo_5_faixa_2_deducao),
            (sn.anexo_5_faixa_3_limite, sn.anexo_5_faixa_3_aliquota, sn.anexo_5_faixa_3_deducao),
            (sn.anexo_5_faixa_4_limite, sn.anexo_5_faixa_4_aliquota, sn.anexo_5_faixa_4_deducao),
            (sn.anexo_5_faixa_5_limite, sn.anexo_5_faixa_5_aliquota, sn.anexo_5_faixa_5_deducao),
            (sn.anexo_5_faixa_6_limite, sn.anexo_5_faixa_6_aliquota, sn.anexo_5_faixa_6_deducao),
        ]
    for limite, aliq, ded in brackets:
        if rbt12 <= limite:
            return aliq, ded
    return brackets[-1][1], brackets[-1][2]


def evaluate_mei(
    inp: MeiInput,
    params: StatutoryParams,
    reference_date: date | None = None,
) -> MeiResult:
    """Calcula DAS-MEI, limite proporcional, tolerância de 20%, parcela isenta de IRPF e INSS."""
    ref_date = reference_date if reference_date is not None else date.today()
    mei_cfg = params.mei
    sm = params.salario_minimo.valor
    alerts: list[str] = []

    if params.meta.provisional:
        alerts.append(
            "Tabela normativa provisória para o exercício: teto de faturamento da LC nº 238/2026 "
            "e salário mínimo aguardam regulamentação/decreto de 2027."
        )

    is_caminhoneiro = inp.categoria.startswith("caminhoneiro_")
    inss_aliquota = (
        mei_cfg.inss_aliquota_caminhoneiro if is_caminhoneiro else mei_cfg.inss_aliquota_geral
    )
    das_inss = quantize_brl(sm * inss_aliquota)
    das_icms = (
        mei_cfg.icms_fixo
        if inp.categoria
        in {"comercio_industria", "comercio_e_servicos", "caminhoneiro_icms", "caminhoneiro_ambos"}
        else ZERO
    )
    das_iss = (
        mei_cfg.iss_fixo
        if inp.categoria
        in {"servicos", "comercio_e_servicos", "caminhoneiro_iss", "caminhoneiro_ambos"}
        else ZERO
    )
    das_mensal = quantize_brl(das_inss + das_icms + das_iss)
    das_anual = quantize_brl(das_mensal * Decimal(inp.meses_atividade_no_ano))

    lim_integral = (
        mei_cfg.limite_anual_caminhoneiro if is_caminhoneiro else mei_cfg.limite_anual_geral
    )
    lim_mensal_medio = quantize_brl(lim_integral / Decimal("12"))
    lim_prop = quantize_brl((lim_integral * Decimal(inp.meses_atividade_no_ano)) / Decimal("12"))
    lim_tol20 = quantize_brl(lim_prop * (Decimal("1") + mei_cfg.tolerancia_excesso_percentual))

    fat = quantize_brl(inp.faturamento_anual_acumulado)
    desp = quantize_brl(inp.despesas_comprovadas_anuais)
    perc_uso = quantize_brl((fat * CEM) / lim_prop) if lim_prop > ZERO else ZERO
    excedente = max(ZERO, quantize_brl(fat - lim_prop))

    status: Literal["regular", "excesso_ate_20_porcento", "desenquadramento_retroativo"]
    if fat <= lim_prop:
        status = "regular"
    elif fat <= lim_tol20:
        status = "excesso_ate_20_porcento"
        alerts.append(
            f"Faturamento ({format_brl(fat)}) excedeu o teto ({format_brl(lim_prop)}) em até "
            "20%: permanece MEI até 31/12 com guia DAS complementar sobre o excesso e migra para "
            "ME do Simples Nacional em 1º de janeiro seguinte."
        )
    else:
        status = "desenquadramento_retroativo"
        alerts.append(
            f"Faturamento ({format_brl(fat)}) superou a tolerância de 20% "
            f"({format_brl(lim_tol20)}): desenquadramento retroativo ao início do período "
            "com recolhimento pelo Simples Nacional."
        )

    if inp.categoria == "servicos":
        presuncao_ratio = mei_cfg.presuncao_isencao_servicos
    else:
        presuncao_ratio = mei_cfg.presuncao_isencao_comercio
        if inp.categoria == "comercio_e_servicos":
            alerts.append(
                "Para atividade mista (Comércio e Serviços), a parcela isenta no IRPF usa 8% sobre "
                "vendas/transporte carga e 32% apenas sobre receitas de serviços segregadas."
            )

    presuncao_pct = quantize_brl(presuncao_ratio * CEM)
    lucro_evidenciado = max(ZERO, quantize_brl(fat - desp))
    parcela_isenta = min(lucro_evidenciado, quantize_brl(fat * presuncao_ratio))
    parcela_tributavel = max(ZERO, quantize_brl(lucro_evidenciado - parcela_isenta))

    cobertura = [
        (
            f"Aposentadoria por idade (1 SM = {format_brl(sm)} via guia DAS "
            f"{format_brl(das_inss)}; requer 15 anos + idade mínima)."
        ),
        "Auxílio por incapacidade temporária (carência de 12 contribuições mensais em dia).",
        "Salário-maternidade (10 contribuições mensais; isento de carência para CLT).",
        "Pensão por morte e auxílio-reclusão para dependentes (após 24 meses ou regra geral).",
        (
            "Aposentadoria por tempo de contribuição requer complementação opcional para 20% "
            "(+15% na guia GPS código 1910, exceto caminheiro 12% +8% = 20%)."
        ),
    ]

    audit_trail = [
        (
            f"Categoria {inp.categoria}: INSS {format_brl(das_inss)} + ICMS {format_brl(das_icms)} "
            f"+ ISS {format_brl(das_iss)} = DAS mensal {format_brl(das_mensal)} "
            f"(anual {inp.meses_atividade_no_ano}m: {format_brl(das_anual)})."
        ),
        (
            f"Limite proporcional ({inp.meses_atividade_no_ano}/12): {format_brl(lim_prop)} "
            f"(tolerância +20%: {format_brl(lim_tol20)}) | Receita {format_brl(fat)} "
            f"({perc_uso}% -> status: {status})."
        ),
        (
            f"Lucro evidenciado IRPF: {format_brl(lucro_evidenciado)} | Parcela isenta "
            f"({presuncao_pct}%): {format_brl(parcela_isenta)} | Parcela tributável: "
            f"{format_brl(parcela_tributavel)}."
        ),
    ]

    return MeiResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=ref_date,
        categoria=inp.categoria,
        das_inss=das_inss,
        das_icms=das_icms,
        das_iss=das_iss,
        das_mensal_total=das_mensal,
        das_anual_estimado=das_anual,
        limite_anual_integral=lim_integral,
        limite_mensal_medio=lim_mensal_medio,
        limite_proporcional=lim_prop,
        limite_tolerancia_20_porcento=lim_tol20,
        faturamento_anual_acumulado=fat,
        percentual_uso_limite=perc_uso,
        valor_excedente=excedente,
        enquadramento_status=status,
        max_empregados=mei_cfg.max_empregados,
        presuncao_isencao_percentual=presuncao_pct,
        lucro_evidenciado=lucro_evidenciado,
        parcela_isenta_irpf=parcela_isenta,
        parcela_tributavel_irpf=parcela_tributavel,
        cobertura_previdenciaria=cobertura,
        alerts=alerts,
        legal_basis=[mei_cfg.legal_basis],
        audit_trail=audit_trail,
    )


def evaluate_comparador_clt_pj(
    inp: ComparadorCltPjInput,
    params: StatutoryParams,
    reference_date: date | None = None,
) -> ComparadorCltPjResult:
    """Compara remuneração líquida total anual/mensal CLT (c/ 13º, férias e FGTS) vs. PJ."""
    ref_date = reference_date if reference_date is not None else date.today()
    sn = params.simples_nacional
    mei_cfg = params.mei
    sm = params.salario_minimo.valor
    alerts: list[str] = []

    if params.meta.provisional:
        alerts.append(
            "Tabela normativa provisória para o exercício: valores de SM, MEI e faixas de "
            "INSS/IRRF aguardam consolidação oficial de 2027."
        )

    # 1) Lado CLT: 11 salários + férias (+1/3) + 13º + FGTS (12m + 1/3 férias + 13º) + benefícios
    clt_mes = evaluate_salario_liquido(
        SalarioLiquidoInput(
            salario_bruto=inp.salario_clt_bruto,
            numero_dependentes=inp.numero_dependentes,
            pensao_alimenticia=inp.pensao_alimenticia,
        ),
        params,
        reference_date=ref_date,
    )
    clt_ferias = evaluate_ferias(
        FeriasInput(
            salario_bruto=inp.salario_clt_bruto,
            dias_gozo=30,
            dias_abono_pecuniario=0,
            numero_dependentes=inp.numero_dependentes,
            pensao_alimenticia=inp.pensao_alimenticia,
        ),
        params,
        reference_date=ref_date,
    )
    clt_13 = evaluate_decimo_terceiro(
        DecimoTerceiroInput(
            salario_bruto=inp.salario_clt_bruto,
            meses_trabalhados=12,
            numero_dependentes=inp.numero_dependentes,
            pensao_alimenticia=inp.pensao_alimenticia,
        ),
        params,
        reference_date=ref_date,
    )

    clt_renda_liquida_anual = quantize_brl(
        clt_mes.salario_liquido * Decimal("11")
        + clt_ferias.valor_liquido
        + clt_13.valor_liquido_total
    )
    fgts_terco_ferias = quantize_brl(
        clt_ferias.terco_ferias_gozadas * params.inss_contribuicao.fgts_aliquota
    )
    clt_fgts_anual = quantize_brl(
        clt_mes.fgts_deposito_empregador * Decimal("12")
        + clt_13.fgts_total_empregador
        + fgts_terco_ferias
    )
    clt_beneficios_anuais = quantize_brl(inp.beneficios_clt_mensais * Decimal("12"))
    clt_total_anual = quantize_brl(
        clt_renda_liquida_anual
        + clt_beneficios_anuais
        + (clt_fgts_anual if inp.incluir_fgts_no_comparativo else ZERO)
    )
    clt_equivalente_mensal = quantize_brl(clt_total_anual / Decimal("12"))

    # 2) Lado PJ (MEI ou Simples Nacional Anexo III / V + Fator R 28%)
    fat = quantize_brl(inp.faturamento_pj_mensal)
    custos_fixos = quantize_brl(inp.custos_fixos_pj_mensais)
    pensao = quantize_brl(inp.pensao_alimenticia)
    rbt12 = quantize_brl(fat * Decimal("12"))

    pj_anexo: Literal["anexo_3", "anexo_5", "mei"]
    if inp.regime_pj == "mei":
        pj_anexo = "mei"
        pj_das_mensal = quantize_brl(
            quantize_brl(sm * mei_cfg.inss_aliquota_geral) + mei_cfg.iss_fixo
        )
        pj_aliq_efetiva_pct = quantize_brl((pj_das_mensal * CEM) / fat)
        pj_pro_labore = ZERO
        pj_inss_pl = ZERO
        pj_irrf_pl = ZERO
        pj_fator_r = ZERO
        if rbt12 > mei_cfg.limite_anual_geral:
            alerts.append(
                f"Atenção: faturamento anual estimado ({format_brl(rbt12)}) excede o teto geral "
                f"do MEI ({format_brl(mei_cfg.limite_anual_geral)}). Simule também no Simples "
                "Nacional (Anexo III ou Anexo V)."
            )
    else:
        if inp.pro_labore_mensal is not None:
            pj_pro_labore = quantize_brl(inp.pro_labore_mensal)
        elif inp.regime_pj == "simples_fator_r":
            pj_pro_labore = max(sm, quantize_brl(fat * sn.fator_r_limite))
        else:
            pj_pro_labore = sm

        pj_fator_r = quantize_brl((pj_pro_labore * CEM) / fat)
        if inp.regime_pj == "simples_anexo_3" or (
            inp.regime_pj == "simples_fator_r" and (pj_pro_labore * CEM) >= (fat * Decimal("28"))
        ):
            pj_anexo = "anexo_3"
        else:
            pj_anexo = "anexo_5"
            if inp.regime_pj == "simples_fator_r":
                alerts.append(
                    f"Pró-labore informado ({format_brl(pj_pro_labore)}, Fator R {pj_fator_r}%) "
                    "ficou abaixo de 28%; receita tributada no Anexo V."
                )

        if rbt12 > sn.teto_anual_simples:
            alerts.append(
                f"Faturamento anual ({format_brl(rbt12)}) excede o teto de "
                f"{format_brl(sn.teto_anual_simples)} do Simples Nacional "
                "(exigirá Lucro Presumido ou Lucro Real)."
            )
        elif rbt12 > sn.sublimite_iss_icms:
            alerts.append(
                f"Faturamento anual acima do sublimite de {format_brl(sn.sublimite_iss_icms)}: "
                "ISS passa a ser recolhido em guia municipal fora do DAS."
            )

        aliq_nom, deducao = _select_simples_bracket(rbt12, pj_anexo, sn)
        num_anual = (rbt12 * aliq_nom) - deducao
        pj_das_mensal = max(ZERO, quantize_brl(num_anual / Decimal("12")))
        pj_aliq_efetiva_pct = max(ZERO, quantize_brl((num_anual * CEM) / rbt12))

        base_inss_pl = min(pj_pro_labore, params.inss_contribuicao.faixa_4_limite)
        pj_inss_pl = quantize_brl(base_inss_pl * sn.inss_pro_labore_aliquota)
        pj_irrf_pl = compute_irrf_2026(
            rendimento_tributavel=pj_pro_labore,
            inss_dedutivel=pj_inss_pl,
            numero_dependentes=inp.numero_dependentes,
            pensao_alimenticia=inp.pensao_alimenticia,
            outras_deducoes_legais=ZERO,
            params=params,
        ).irrf_devido

    pj_total_impostos = quantize_brl(pj_das_mensal + pj_inss_pl + pj_irrf_pl)
    pj_carga_trib_pct = quantize_brl((pj_total_impostos * CEM) / fat)
    pj_liquido_mensal = max(ZERO, quantize_brl(fat - pj_total_impostos - custos_fixos - pensao))
    pj_liquido_anual = quantize_brl(pj_liquido_mensal * Decimal("12"))

    dif_mensal = quantize_brl(pj_liquido_mensal - clt_equivalente_mensal)
    dif_anual = quantize_brl(pj_liquido_anual - clt_total_anual)
    razao_pct = quantize_brl((pj_liquido_anual * CEM) / clt_total_anual)
    vantagem: Literal["pj", "clt", "empate"] = (
        "pj" if dif_anual > ZERO else ("clt" if dif_anual < ZERO else "empate")
    )

    audit_trail = [
        (
            f"CLT equivalente: líquido mensal {format_brl(clt_mes.salario_liquido)} | "
            f"Total anual (11m + férias + 13º + FGTS/benef.): {format_brl(clt_total_anual)} "
            f"({format_brl(clt_equivalente_mensal)}/mês)."
        ),
        (
            f"PJ ({pj_anexo}, RBT12 {format_brl(rbt12)}, Fator R {pj_fator_r}%): DAS "
            f"{format_brl(pj_das_mensal)} ({pj_aliq_efetiva_pct}%) + INSS pró-labore "
            f"{format_brl(pj_inss_pl)} + IRRF {format_brl(pj_irrf_pl)} + Custos "
            f"{format_brl(custos_fixos)} -> Líquido {format_brl(pj_liquido_mensal)}/mês."
        ),
        (
            f"Resultado: vantagem {vantagem.upper()} ({format_brl(dif_mensal)}/mês | "
            f"{format_brl(dif_anual)}/ano | PJ = {razao_pct}% da CLT)."
        ),
    ]

    return ComparadorCltPjResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=ref_date,
        clt_salario_bruto=clt_mes.salario_bruto,
        clt_salario_liquido_mensal=clt_mes.salario_liquido,
        clt_inss_mensal=clt_mes.inss_descontado,
        clt_irrf_mensal=clt_mes.irrf_devido,
        clt_ferias_liquidas=clt_ferias.valor_liquido,
        clt_decimo_terceiro_liquido=clt_13.valor_liquido_total,
        clt_fgts_anual=clt_fgts_anual,
        clt_beneficios_anuais=clt_beneficios_anuais,
        clt_total_anual=clt_total_anual,
        clt_equivalente_mensal=clt_equivalente_mensal,
        pj_faturamento_mensal=fat,
        pj_rbt12_estimado=rbt12,
        pj_regime_solicitado=inp.regime_pj,
        pj_anexo_aplicado=pj_anexo,
        pj_fator_r_percentual=pj_fator_r,
        pj_aliquota_efetiva_das_percentual=pj_aliq_efetiva_pct,
        pj_das_mensal=pj_das_mensal,
        pj_pro_labore_mensal=pj_pro_labore,
        pj_inss_pro_labore_mensal=pj_inss_pl,
        pj_irrf_pro_labore_mensal=pj_irrf_pl,
        pj_total_impostos_mensal=pj_total_impostos,
        pj_custos_fixos_mensais=custos_fixos,
        pj_carga_tributaria_efetiva_percentual=pj_carga_trib_pct,
        pj_liquido_mensal=pj_liquido_mensal,
        pj_liquido_anual=pj_liquido_anual,
        diferenca_mensal_pj_menos_clt=dif_mensal,
        diferenca_anual_pj_menos_clt=dif_anual,
        razao_pj_sobre_clt_percentual=razao_pct,
        regime_mais_vantajoso=vantagem,
        alerts=alerts,
        legal_basis=[sn.legal_basis, mei_cfg.legal_basis, params.irrf.legal_basis],
        audit_trail=audit_trail,
    )
