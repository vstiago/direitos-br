"""Regras determinísticas do Ajuste Anual IRPF (Simplificado x Completo + Lei nº 15.270)."""

from __future__ import annotations

from decimal import Decimal

from direitos_br.core.citations import (
    AVISO_LEGAL_TRIBUTARIO,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.core.money import format_brl, quantize_brl
from direitos_br.domains.tributario.models import (
    IrpfAnualInput,
    IrpfAnualResult,
    TributarioStatus,
)
from direitos_br.domains.tributario.params import IrpfAnualParams, TributarioParams

_URL_LEI_15270 = "https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15270.htm"
_URL_LEI_9250 = "https://www.planalto.gov.br/ccivil_03/leis/l9250.htm"
_URL_RFB_TABELAS = (
    "https://www.gov.br/receitafederal/pt-br/assuntos/meu-imposto-de-renda/tabelas/2026"
)


def _calc_tabela_anual(base: Decimal, p: IrpfAnualParams) -> Decimal:
    if base <= p.faixa_1_limite:
        return Decimal("0.00")
    if base <= p.faixa_2_limite:
        return max(Decimal("0.00"), quantize_brl(base * p.faixa_2_aliquota - p.faixa_2_deducao))
    if base <= p.faixa_3_limite:
        return max(Decimal("0.00"), quantize_brl(base * p.faixa_3_aliquota - p.faixa_3_deducao))
    if base <= p.faixa_4_limite:
        return max(Decimal("0.00"), quantize_brl(base * p.faixa_4_aliquota - p.faixa_4_deducao))
    return max(Decimal("0.00"), quantize_brl(base * p.faixa_5_aliquota - p.faixa_5_deducao))


def _calc_reducao_anual(rend: Decimal, imposto_tabela: Decimal, p: IrpfAnualParams) -> Decimal:
    if rend <= p.reducao_anual_isencao_limite:
        return min(imposto_tabela, p.reducao_anual_isencao_teto)
    if rend <= p.reducao_anual_gradual_limite:
        raw = quantize_brl(
            p.reducao_anual_gradual_constante - (p.reducao_anual_gradual_fator * rend)
        )
        return max(Decimal("0.00"), min(imposto_tabela, raw))
    return Decimal("0.00")


def evaluate_irpf_anual(
    inp: IrpfAnualInput,
    params: TributarioParams,
) -> IrpfAnualResult:
    """Compara Declaração Simplificada e Completa com redutor anual da Lei nº 15.270/2025."""
    p = params.irpf_anual
    rend = quantize_brl(inp.rendimentos_tributaveis_anuais)
    irrf = quantize_brl(inp.irrf_retido_ou_carne_leao_anual)

    # 1. Desconto Simplificado (20% até R$ 17.640,00 pela Lei nº 15.270/2025)
    desconto_simplificado = min(
        quantize_brl(rend * p.desconto_simplificado_pct),
        p.desconto_simplificado_limite,
    )
    base_simplificada = max(Decimal("0.00"), quantize_brl(rend - desconto_simplificado))
    imp_tab_simp = _calc_tabela_anual(base_simplificada, p)
    red_simp = _calc_reducao_anual(rend, imp_tab_simp, p)
    imp_dev_simp = max(Decimal("0.00"), quantize_brl(imp_tab_simp - red_simp))
    saldo_simp = quantize_brl(imp_dev_simp - irrf)

    # 2. Deduções Legais (Declaração Completa)
    ded_dep = quantize_brl(Decimal(inp.numero_dependentes) * p.deducao_dependente_anual)
    pessoas_edu = min(inp.qtd_pessoas_educacao, 1 + inp.numero_dependentes)
    teto_edu = quantize_brl(Decimal(pessoas_edu) * p.limite_educacao_anual_por_pessoa)
    ded_edu = min(quantize_brl(inp.despesas_educacao_anuais), teto_edu)

    elegivel_pgbl = (
        inp.contribuicao_previdencia_oficial > Decimal("0.00")
    ) or inp.aposentado_65_mais
    teto_pgbl = quantize_brl(rend * p.limite_pgbl_pct_rendimentos)
    ded_pgbl = (
        min(quantize_brl(inp.contribuicao_pgbl_anual), teto_pgbl)
        if elegivel_pgbl
        else Decimal("0.00")
    )

    total_legais = quantize_brl(
        quantize_brl(inp.contribuicao_previdencia_oficial)
        + ded_dep
        + quantize_brl(inp.despesas_medicas_anuais)
        + ded_edu
        + ded_pgbl
        + quantize_brl(inp.pensao_alimenticia_judicial_anual)
    )
    base_completa = max(Decimal("0.00"), quantize_brl(rend - total_legais))
    imp_tab_comp = _calc_tabela_anual(base_completa, p)
    red_comp = _calc_reducao_anual(rend, imp_tab_comp, p)
    imp_dev_comp = max(Decimal("0.00"), quantize_brl(imp_tab_comp - red_comp))
    saldo_comp = quantize_brl(imp_dev_comp - irrf)

    # 3. Comparativo entre modelos
    if imp_dev_simp < imp_dev_comp:
        modelo = "simplificado"
        melhor_imp = imp_dev_simp
    elif imp_dev_comp < imp_dev_simp:
        modelo = "completo"
        melhor_imp = imp_dev_comp
    else:
        modelo = "empate"
        melhor_imp = imp_dev_simp

    economia_escolha = quantize_brl(abs(imp_dev_simp - imp_dev_comp))
    aliq_efetiva = (
        quantize_brl((melhor_imp * Decimal("100")) / rend)
        if rend > Decimal("0.00")
        else Decimal("0.00")
    )

    renda_total_global = quantize_brl(
        rend + quantize_brl(inp.outros_rendimentos_isentos_ou_exclusivos_anuais)
    )
    alerta_altas_rendas = renda_total_global > p.altas_rendas_piso_anual
    pgbl_sem_inss = inp.contribuicao_pgbl_anual > Decimal("0.00") and not elegivel_pgbl

    status = (
        TributarioStatus.ELEGIVEL_COM_RESSALVAS
        if (alerta_altas_rendas or pgbl_sem_inss or inp.aposentado_65_mais)
        else TributarioStatus.ELEGIVEL
    )

    lim_simp_fmt = format_brl(p.desconto_simplificado_limite)
    direitos: list[str] = [
        (
            f"Desconto simplificado anual elevado para até {lim_simp_fmt} a partir do "
            "ano-calendário 2026 (Lei nº 9.250/1995, art. 10, X, Lei nº 15.270/2025)."
        ),
        (
            f"Redução anual do art. 11-A sobre o rendimento tributável bruto: isenção até "
            f"{format_brl(p.reducao_anual_isencao_limite)} e transição até "
            f"{format_brl(p.reducao_anual_gradual_limite)}."
        ),
        "Despesas médicas comprovadas e pensão alimentícia judicial não têm teto na Completa.",
    ]

    ressalvas: list[str] = []
    if alerta_altas_rendas:
        ressalvas.append(
            f"Renda global informada ({format_brl(renda_total_global)}) supera "
            f"{format_brl(p.altas_rendas_piso_anual)}: sujeita à Tributação Mínima Anual de "
            "Altas Rendas (art. 16-A da Lei nº 9.250/1995, alíquota progressiva até 10% em R$ "
            "1,2 milhão), observado redutor art. 16-B e exclusões (poupança, LCI/LCA, moléstia)."
        )
    if pgbl_sem_inss:
        ressalvas.append(
            "Aporte em PGBL só é dedutível (até 12%) quando há contribuição simultânea à "
            "Previdência Oficial (INSS/RPPS) ou condição de aposentado/pensionista com 65+ anos."
        )
    elif inp.contribuicao_pgbl_anual > teto_pgbl and elegivel_pgbl:
        ressalvas.append(
            f"PGBL limitado ao teto de 12% dos rendimentos tributáveis ({format_brl(teto_pgbl)})."
        )
    if inp.despesas_educacao_anuais > teto_edu:
        ressalvas.append(
            f"Despesas com instrução limitadas a {format_brl(p.limite_educacao_anual_por_pessoa)} "
            f"por pessoa ({pessoas_edu} pessoa(s) = {format_brl(teto_edu)})."
        )
    if inp.aposentado_65_mais:
        isenta_65_fmt = format_brl(p.parcela_isenta_65_anos_anual)
        ressalvas.append(
            f"Contribuinte 65+ anos possui ainda parcela isenta extra de até "
            f"{isenta_65_fmt}/ano nos proventos de aposentadoria/pensão."
        )
    if (
        inp.rendimentos_tributaveis_anuais > Decimal("0.00")
        and rend <= p.reducao_anual_gradual_limite
    ):
        ressalvas.append(
            "Importante: caso tenha recebido de duas fontes abaixo de R$ 5 mil/mês cada, a soma "
            "anual entra na faixa do ajuste anual e pode gerar imposto complementar na DAA."
        )

    prazos = [
        StatutoryDeadline(
            descricao="Prazo legal padrão de entrega da Declaração de Ajuste Anual do IRPF",
            prazo_quantidade=1,
            unidade="anos",
            base_legal="Lei nº 9.250/1995, art. 7º e IN RFB anual vigente",
        )
    ]
    citacoes = [
        LegalCitation(
            norma="Lei nº 15.270/2025 e Lei nº 9.250/1995",
            dispositivo="Arts. 8º, 10 (inc. X), 11-A e 16-A",
            url_oficial=_URL_LEI_15270,
            resumo=(
                "Define o desconto simplificado de R$ 17.640,00, a redução anual até R$ 88.200,00 "
                "e a tributação mínima para rendas globais acima de R$ 600 mil/ano."
            ),
        ),
        LegalCitation(
            norma="Tabelas Progressivas Anuais da Receita Federal / Lei nº 15.191/2025",
            dispositivo="Tabela de Incidência Anual 2026 (DIRPF 2027)",
            url_oficial=_URL_RFB_TABELAS,
            resumo="Fixa faixas anuais de 0% a 27,5%, R$ 2.275,08/dep e R$ 3.561,50 educação.",
        ),
    ]
    passos = [
        ActionStep(
            ordem=1,
            canal="Meu Imposto de Renda / PGD DIRPF ou e-CAC",
            acao=(
                f"Conferir os informes de rendimento, comparar as duas abas na declaração "
                f"pré-preenchida e optar pelo modelo '{modelo}' (se não houver empate)."
            ),
            documentos_sugeridos=[
                "Informes de rendimentos (inclusive 13º separado)",
                "Recibos médicos, comprovantes de ensino e previdência",
            ],
            url_oficial=_URL_LEI_9250,
        )
    ]

    melhor_saldo = saldo_simp if modelo == "simplificado" else saldo_comp
    saldo_txt = (
        f"restituição estimada de {format_brl(-melhor_saldo)}"
        if melhor_saldo < Decimal("0.00")
        else f"imposto a pagar estimado de {format_brl(melhor_saldo)}"
    )
    if modelo == "empate":
        resumo = (
            f"Empate entre Simplificada e Completa: imposto devido de {format_brl(melhor_imp)} "
            f"(alíquota efetiva {aliq_efetiva}%, {saldo_txt})."
        )
    else:
        resumo = (
            f"Declaração '{modelo}' é mais vantajosa: imposto devido de {format_brl(melhor_imp)} "
            f"(economia de {format_brl(economia_escolha)} sobre a outra opção; "
            f"alíquota efetiva {aliq_efetiva}%, {saldo_txt})."
        )

    return IrpfAnualResult(
        versao_parametros=params.meta.version,
        status=status,
        rendimentos_tributaveis_anuais=rend,
        desconto_simplificado=desconto_simplificado,
        base_simplificada=base_simplificada,
        imposto_tabela_simplificado=imp_tab_simp,
        reducao_lei_15270_simplificado=red_simp,
        imposto_devido_simplificado=imp_dev_simp,
        saldo_simplificado=saldo_simp,
        deducao_dependentes=ded_dep,
        deducao_educacao_aproveitada=ded_edu,
        deducao_pgbl_aproveitada=ded_pgbl,
        total_deducoes_legais=total_legais,
        base_completa=base_completa,
        imposto_tabela_completa=imp_tab_comp,
        reducao_lei_15270_completa=red_comp,
        imposto_devido_completa=imp_dev_comp,
        saldo_completo=saldo_comp,
        modelo_mais_vantajoso=modelo,  # type: ignore[arg-type]
        economia_escolha=economia_escolha,
        aliquota_efetiva_melhor_pct=aliq_efetiva,
        alerta_altas_rendas=alerta_altas_rendas,
        direitos_aplicaveis=direitos,
        prazos=prazos,
        citacoes=citacoes,
        passos_acao=passos,
        ressalvas=ressalvas,
        resumo=resumo,
        aviso_legal=AVISO_LEGAL_TRIBUTARIO,
    )


__all__ = ["evaluate_irpf_anual"]
