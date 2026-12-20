"""Regras determinísticas do Cashback da Reforma Tributária (LC nº 214/2025)."""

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
    CashbackReformaInput,
    CashbackReformaResult,
    TributarioStatus,
)
from direitos_br.domains.tributario.params import TributarioParams

_URL_LCP_214 = "https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm"
_URL_CADUNICO = "https://cadunico.dataprev.gov.br/"


def evaluate_cashback_reforma(
    inp: CashbackReformaInput,
    params: TributarioParams,
) -> CashbackReformaResult:
    """Simula elegibilidade e devolução personalizada de CBS/IBS (LC nº 214/2025)."""
    cb = params.cashback_reforma
    renda_per_capita = quantize_brl(inp.renda_familiar_mensal / Decimal(inp.membros_familia))
    limite_per_capita = quantize_brl(cb.salario_minimo * cb.limite_renda_per_capita_sm)

    criterios_elegiveis = (
        inp.inscrito_cadunico
        and inp.cpf_regular
        and inp.reside_no_brasil
        and renda_per_capita <= limite_per_capita
    )

    gasto_essenciais = quantize_brl(
        quantize_brl(inp.gasto_mensal_energia)
        + quantize_brl(inp.gasto_mensal_agua_esgoto)
        + quantize_brl(inp.gasto_mensal_gas_botijao_ou_canalizado)
        + quantize_brl(inp.gasto_mensal_telecom)
    )
    gasto_demais = quantize_brl(inp.gasto_mensal_demais_itens_tributados)

    divisor_iva = (
        Decimal("100.00") + cb.aliquota_ref_cbs_estimada_pct + cb.aliquota_ref_ibs_estimada_pct
    )

    if criterios_elegiveis:
        tributo_cbs_ess = quantize_brl(
            (gasto_essenciais * cb.aliquota_ref_cbs_estimada_pct) / divisor_iva
        )
        tributo_ibs_ess = quantize_brl(
            (gasto_essenciais * cb.aliquota_ref_ibs_estimada_pct) / divisor_iva
        )
        cashback_cbs_ess = quantize_brl(
            (tributo_cbs_ess * cb.cbs_essenciais_devolucao_pct) / Decimal("100.00")
        )
        cashback_ibs_ess = quantize_brl(
            (tributo_ibs_ess * cb.ibs_essenciais_devolucao_pct) / Decimal("100.00")
        )

        tributo_cbs_ger = quantize_brl(
            (gasto_demais * cb.aliquota_ref_cbs_estimada_pct) / divisor_iva
        )
        tributo_ibs_ger = quantize_brl(
            (gasto_demais * cb.aliquota_ref_ibs_estimada_pct) / divisor_iva
        )
        cashback_cbs_ger = quantize_brl(
            (tributo_cbs_ger * cb.cbs_geral_devolucao_pct) / Decimal("100.00")
        )
        cashback_ibs_ger = quantize_brl(
            (tributo_ibs_ger * cb.ibs_geral_devolucao_pct) / Decimal("100.00")
        )

        cashback_2027_cbs = quantize_brl(cashback_cbs_ess + cashback_cbs_ger)
        cashback_pleno = quantize_brl(cashback_2027_cbs + cashback_ibs_ess + cashback_ibs_ger)
        anual_2027 = quantize_brl(cashback_2027_cbs * Decimal("12"))
        anual_pleno = quantize_brl(cashback_pleno * Decimal("12"))
        vigente_data = cashback_2027_cbs if cb.cashback_cbs_ativo else Decimal("0.00")
        status = (
            TributarioStatus.ELEGIVEL
            if cb.cashback_cbs_ativo
            else TributarioStatus.AGUARDANDO_VIGENCIA
        )
    else:
        cashback_2027_cbs = Decimal("0.00")
        cashback_pleno = Decimal("0.00")
        anual_2027 = Decimal("0.00")
        anual_pleno = Decimal("0.00")
        vigente_data = Decimal("0.00")
        status = TributarioStatus.NAO_ELEGIVEL

    prazos = [
        StatutoryDeadline(
            descricao="Prazo máximo para utilização do saldo de cashback devolvido",
            prazo_quantidade=cb.prazo_utilizacao_meses,
            unidade="meses",
            base_legal="LC nº 214/2025, art. 114, § 1º, VIII",
        ),
        StatutoryDeadline(
            descricao="Dia limite mensal de pagamento após o período de apuração",
            prazo_quantidade=cb.dia_pagamento_mes_seguinte,
            unidade="dias_corridos",
            base_legal=(
                "Decreto nº 12.955/2026, art. 497, § 2º e Res. CGIBS nº 6/2026, art. 494, § 2º"
            ),
        ),
    ]
    citacoes = [
        LegalCitation(
            norma="Lei Complementar nº 214/2025 (alterada pela LC nº 227/2026)",
            dispositivo="Arts. 112 a 124",
            url_oficial=_URL_LCP_214,
            resumo=(
                "Devolve 100% da CBS e 20% do IBS sobre energia, água, esgoto, gás encanado, "
                "botijão GLP 13 kg e telecom, além de 20% nos demais bens (CadÚnico <= 0,5 SM)."
            ),
        )
    ]

    direitos: list[str] = []
    ressalvas = [
        (
            f"Simulação estimativa com alíquotas de referência "
            f"{cb.aliquota_ref_cbs_estimada_pct}% (CBS) + "
            f"{cb.aliquota_ref_ibs_estimada_pct}% (IBS); itens da Cesta Básica Nacional já têm "
            "alíquota zero e bens sujeitos ao Imposto Seletivo não geram cashback (LC nº 227/2026)."
        ),
        (
            "O Cashback é cumulativo com Tarifa Social de Energia Elétrica, Tarifa Social de Água "
            "e Gás do Povo, exigindo CPF na nota no varejo e titularidade/cadastro nas faturas."
        ),
    ]
    if not cb.cashback_cbs_ativo:
        ressalvas.append(
            f"Em 2026 vigoram regras preparatórias: a devolução efetiva da CBS inicia no consumo "
            f"de janeiro/{cb.ano_inicio_cbs} e a do IBS em janeiro/{cb.ano_inicio_ibs} "
            "(LC nº 214/2025, art. 123)."
        )
    if params.meta.version.startswith("2027"):
        ressalvas.append(
            "Status no STF (19/12/2026): o Plenário manteve o início em 01/01/2027 "
            "(18/12/2026), mas Fazenda/AGU/CG-IBS propuseram acordo judicial para estender "
            "os testes até 01/03/2027 (pendente de homologação). Até decisão final do STF, "
            "01/01/2027 segue vigente."
        )

    passos: list[ActionStep] = [
        ActionStep(
            ordem=1,
            canal="CadÚnico / CRAS & CPF na Nota",
            acao=(
                "Manter o CadÚnico atualizado (renda per capita <= 0,5 SM), o CPF regular e "
                "informar o CPF em todas as compras e contas residenciais."
            ),
            documentos_sugeridos=[
                "Cadastro Único atualizado no CRAS",
                "Contas de energia/água/gás/telecom vinculadas ao grupo familiar",
            ],
            url_oficial=_URL_CADUNICO,
        )
    ]

    if criterios_elegiveis:
        direitos.extend(
            [
                "100% da CBS e 20% do IBS em energia elétrica, água, esgoto, gás canalizado, "
                "botijão de gás GLP até 13 kg e telecomunicações (art. 118, I).",
                "20% da CBS e 20% do IBS nos demais bens e serviços tributados com CPF na nota "
                "(art. 118, II; desconto na própria fatura para concessionárias).",
                "Inclusão automática para famílias elegíveis do CadÚnico (art. 113, § 1º).",
            ]
        )
        resumo = (
            f"Elegível ao Cashback da Reforma Tributária (renda per capita "
            f"{format_brl(renda_per_capita)} <= {format_brl(limite_per_capita)}). "
            f"Estimativa mensal a partir de 2027 (CBS): {format_brl(cashback_2027_cbs)} "
            f"({format_brl(anual_2027)}/ano); fase plena CBS+IBS (2029+): "
            f"{format_brl(cashback_pleno)}/mês ({format_brl(anual_pleno)}/ano)."
        )
    else:
        motivos: list[str] = []
        if not inp.inscrito_cadunico:
            motivos.append("sem inscrição ativa no CadÚnico")
        if not inp.cpf_regular:
            motivos.append("CPF não regularizado")
        if not inp.reside_no_brasil:
            motivos.append("sem residência no Brasil")
        if renda_per_capita > limite_per_capita:
            motivos.append(
                f"renda per capita de {format_brl(renda_per_capita)} excede 0,5 SM "
                f"({format_brl(limite_per_capita)})"
            )
        motivo_txt = "; ".join(motivos)
        direitos.append(
            "Critérios cumulativos do art. 113 da LC nº 214/2025: CadÚnico ativo, CPF regular, "
            "residência no Brasil e renda per capita de até 0,5 SM."
        )
        resumo = f"Não elegível ao Cashback da Reforma Tributária ({motivo_txt})."

    return CashbackReformaResult(
        versao_parametros=params.meta.version,
        status=status,
        criterios_elegiveis=criterios_elegiveis,
        cashback_cbs_ativo_na_data=cb.cashback_cbs_ativo,
        cashback_ibs_ativo_na_data=cb.cashback_ibs_ativo,
        renda_per_capita=renda_per_capita,
        limite_renda_per_capita=limite_per_capita,
        gasto_essenciais=gasto_essenciais,
        cashback_mensal_fase_2027_cbs=cashback_2027_cbs,
        cashback_mensal_fase_plena_cbs_ibs=cashback_pleno,
        cashback_anual_fase_2027_cbs=anual_2027,
        cashback_anual_fase_plena_cbs_ibs=anual_pleno,
        cashback_mensal_vigente_na_data=vigente_data,
        direitos_aplicaveis=direitos,
        prazos=prazos,
        citacoes=citacoes,
        passos_acao=passos,
        ressalvas=ressalvas,
        resumo=resumo,
        aviso_legal=AVISO_LEGAL_TRIBUTARIO,
    )


__all__ = ["evaluate_cashback_reforma"]
