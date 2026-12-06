"""Regras determinísticas do FGTS Saque-Aniversário vs. Saque-Rescisão (Lei 8.036/1990)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from direitos_br.models import FgtsSaqueAniversarioInput, FgtsSaqueAniversarioResult
from direitos_br.params import StatutoryParams
from direitos_br.rules.common import format_brl, quantize_brl

DATA_TRANSICAO_ANTECIPACAO_CCFGTS = date(2027, 4, 1)

MESES_PT = (
    "",
    "Janeiro",
    "Fevereiro",
    "Março",
    "Abril",
    "Maio",
    "Junho",
    "Julho",
    "Agosto",
    "Setembro",
    "Outubro",
    "Novembro",
    "Dezembro",
)


def _add_months_first_day(base_date: date, months_ahead: int) -> date:
    """Retorna o 1º dia do `months_ahead`-ésimo mês subsequente ao mês de `base_date`."""
    total_months = base_date.year * 12 + (base_date.month - 1) + months_ahead
    year, month0 = divmod(total_months, 12)
    return date(year, month0 + 1, 1)


def evaluate_fgts_saque_aniversario(
    inp: FgtsSaqueAniversarioInput,
    params: StatutoryParams,
    reference_date: date,
) -> FgtsSaqueAniversarioResult:
    """Calcula cota do Saque-Aniversário, janela, impacto na demissão e retorno de 25 meses."""
    fg = params.fgts_saque_aniversario
    saldo = quantize_brl(inp.saldo_fgts_total)
    bloqueio = quantize_brl(inp.valor_bloqueado_antecipacao)
    saldo_livre = quantize_brl(max(Decimal("0.00"), saldo - bloqueio))

    # Enquadramento nas 7 faixas do Anexo da Lei nº 8.036/1990
    faixa_idx = len(fg.faixas)
    faixa_sel = fg.faixas[-1]
    prev_limit = Decimal("0.00")
    for idx, faixa in enumerate(fg.faixas, start=1):
        if faixa.ate is None or saldo <= faixa.ate:
            faixa_idx = idx
            faixa_sel = faixa
            break
        prev_limit = faixa.ate

    if faixa_sel.ate is None:
        faixa_desc = f"Faixa {faixa_idx} (acima de {format_brl(prev_limit)})"
    elif faixa_idx == 1:
        faixa_desc = f"Faixa 1 (até {format_brl(faixa_sel.ate)})"
    else:
        faixa_desc = (
            f"Faixa {faixa_idx} (de {format_brl(prev_limit + Decimal('0.01'))} "
            f"até {format_brl(faixa_sel.ate)})"
        )

    valor_saque_anual = quantize_brl(
        saldo * faixa_sel.aliquota_pct / Decimal("100") + faixa_sel.parcela_adicional
    )

    mes_inicio = inp.mes_aniversario
    mes_fim = ((mes_inicio - 1 + fg.janela_saque_meses_apos_aniversario) % 12) + 1
    mes_inicio_nome = MESES_PT[mes_inicio]
    mes_fim_nome = MESES_PT[mes_fim]
    meses_janela = {
        ((mes_inicio - 1 + offset) % 12) + 1
        for offset in range(fg.janela_saque_meses_apos_aniversario + 1)
    }
    em_janela_ref = reference_date.month in meses_janela

    sufixo_ano_seguinte = " do ano seguinte" if mes_fim < mes_inicio else ""
    janela_desc = (
        f"1º dia útil de {mes_inicio_nome} até o último dia útil de "
        f"{mes_fim_nome}{sufixo_ano_seguinte} (3 meses)"
    )

    # Comparativo na rescisão conforme cenário escolhido
    if inp.cenario_demissao == "sem_justa_causa":
        multa_pct = fg.multa_sem_justa_causa_pct
        valor_multa = quantize_brl(saldo * multa_pct / Decimal("100"))
        total_rescisao = quantize_brl(saldo + valor_multa)
        total_aniversario = valor_multa
        saldo_retido = saldo
    elif inp.cenario_demissao == "acordo_mutuo":
        multa_pct = fg.multa_acordo_mutuo_pct
        valor_multa = quantize_brl(saldo * multa_pct / Decimal("100"))
        # CLT art. 484-A: no Saque-Rescisão libera 80% de (saldo + multa de 20%);
        # no Saque-Aniversário libera apenas a multa rescisória de 20%.
        total_rescisao = quantize_brl((saldo + valor_multa) * Decimal("0.80"))
        total_aniversario = valor_multa
        saldo_retido = saldo
    else:
        # pedido_demissao ou justa_causa: sem multa rescisória e sem saque imediato
        multa_pct = Decimal("0.00")
        valor_multa = Decimal("0.00")
        total_rescisao = Decimal("0.00")
        total_aniversario = Decimal("0.00")
        saldo_retido = saldo

    diferenca_imediata = quantize_brl(total_rescisao - total_aniversario)

    data_efetivacao_retorno = _add_months_first_day(
        reference_date,
        fg.carencia_retorno_mes_efetivacao,
    )
    retorno_bloqueado = inp.possui_antecipacao_ativa or bloqueio > Decimal("0.00")

    elegivel_antecipacao = (
        inp.modalidade_atual == "saque_aniversario"
        and inp.dias_desde_adesao_saque_aniversario >= fg.antecipacao_carencia_dias
    )
    if reference_date < DATA_TRANSICAO_ANTECIPACAO_CCFGTS:
        max_parcelas_vigente = fg.antecipacao_max_parcelas
    else:
        max_parcelas_vigente = fg.antecipacao_max_parcelas_pos_transicao

    nota_mp_1331 = (
        "Atenção sobre a MP nº 1.331/2025: a liberação extraordinária de saldos retidos "
        "valeu apenas para demissões sem justa causa ocorridas até 23/12/2025. Para "
        "demissões posteriores sem nova norma vigente, quem está no Saque-Aniversário "
        "recebe na rescisão apenas a multa rescisória (40% ou 20%), permanecendo o saldo "
        "retido na conta vinculada (mantidas as demais hipóteses legais, como moradia)."
    )

    alerts: list[str] = []
    if inp.cenario_demissao in ("sem_justa_causa", "acordo_mutuo") and saldo > Decimal("0.00"):
        alerts.append(
            f"Impacto na demissão ({inp.cenario_demissao}): no Saque-Aniversário você saca "
            f"de imediato apenas {format_brl(total_aniversario)} (multa de {multa_pct}%), "
            f"contra {format_brl(total_rescisao)} no Saque-Rescisão; ficam retidos "
            f"{format_brl(saldo_retido)} do saldo (diferença imediata de "
            f"{format_brl(diferenca_imediata)})."
        )
    else:
        alerts.append(
            f"Em {inp.cenario_demissao}, nenhuma das duas modalidades libera o saldo na "
            f"demissão; porém, quem opta pelo Saque-Aniversário mantém o saque anual de "
            f"{format_brl(valor_saque_anual)} na janela de aniversário."
        )

    if retorno_bloqueado:
        alerts.append(
            "Retorno ao Saque-Rescisão bloqueado: enquanto houver contrato ativo ou saldo "
            "bloqueado por empréstimo de antecipação do Saque-Aniversário, a alteração para "
            "Saque-Rescisão não é concluída (Lei nº 8.036/1990, art. 20-C, § 3º)."
        )
    elif inp.simular_retorno_saque_rescisao or inp.modalidade_atual == "saque_aniversario":
        alerts.append(
            f"Carência de retorno ao Saque-Rescisão: solicitando em {reference_date.isoformat()}, "
            f"a volta só passa a produzir efeitos em {data_efetivacao_retorno.isoformat()} "
            f"(1º dia do {fg.carencia_retorno_mes_efetivacao}º mês subsequente)."
        )

    if inp.modalidade_atual == "saque_aniversario":
        if not elegivel_antecipacao:
            faltam = max(0, fg.antecipacao_carencia_dias - inp.dias_desde_adesao_saque_aniversario)
            alerts.append(
                f"Carência CCFGTS nº 1.130/2025: faltam {faltam} dias para completar os "
                f"{fg.antecipacao_carencia_dias} dias mínimos desde a adesão para contratar "
                "antecipação bancária."
            )
        else:
            alerts.append(
                f"Regras da antecipação bancária na data ({reference_date.isoformat()}): "
                f"até {max_parcelas_vigente} parcelas anuais, limitadas de "
                f"{format_brl(fg.antecipacao_valor_min_parcela)} a "
                f"{format_brl(fg.antecipacao_valor_max_parcela)} por parcela "
                f"(cai para {fg.antecipacao_max_parcelas_pos_transicao} parcelas a partir "
                "de 01/04/2027)."
            )

    if bloqueio > Decimal("0.00"):
        alerts.append(
            f"Saldo bloqueado por antecipação: {format_brl(bloqueio)} (saldo livre restante: "
            f"{format_brl(saldo_livre)}). O valor anual calculado pela tabela incide sobre "
            "o saldo total, mas a parcela cedida fica vinculada à instituição financeira."
        )

    proximos_passos = [
        (
            "Conferir no app FGTS (Caixa) sua modalidade atual, extrato de contas vinculadas "
            "e eventuais bloqueios de antecipação."
        ),
        (
            "Se desejar voltar ao Saque-Rescisão sem operação ativa, registrar o pedido no app "
            f"FGTS — a contagem de {fg.carencia_retorno_mes_efetivacao} meses inicia no mês do "
            "pedido."
        ),
        (
            "Acompanhar a janela anual de saque no app FGTS e manter conta bancária "
            "cadastrada para crédito automático."
        ),
    ]

    audit_trail = [
        (
            f"Versão normativa: {params.meta.version} (data ref. {reference_date.isoformat()}); "
            f"saldo total={format_brl(saldo)}, bloqueado={format_brl(bloqueio)}."
        ),
        (
            f"Tabela Lei 8.036/1990 Anexo: {faixa_desc} -> {faixa_sel.aliquota_pct}% + "
            f"{format_brl(faixa_sel.parcela_adicional)} = {format_brl(valor_saque_anual)}."
        ),
        (
            f"Janela aniversário mês {mes_inicio} ({mes_inicio_nome}): até mês {mes_fim} "
            f"({mes_fim_nome}); na data de ref.: {'aberta' if em_janela_ref else 'fechada'}."
        ),
        (
            f"Comparativo {inp.cenario_demissao}: Rescisão={format_brl(total_rescisao)} vs. "
            f"Aniversário={format_brl(total_aniversario)}; diferença imediata="
            f"{format_brl(diferenca_imediata)}; retorno em "
            f"{data_efetivacao_retorno.isoformat()}."
        ),
    ]

    return FgtsSaqueAniversarioResult(
        parameter_version=params.meta.version,
        provisional=params.meta.provisional,
        reference_date=reference_date,
        saldo_fgts_total=saldo,
        saldo_livre_sem_bloqueio_antecipacao=saldo_livre,
        valor_bloqueado_antecipacao=bloqueio,
        faixa_indice=faixa_idx,
        faixa_descricao=faixa_desc,
        aliquota_faixa_pct=faixa_sel.aliquota_pct,
        parcela_adicional_faixa=faixa_sel.parcela_adicional,
        valor_saque_aniversario_anual=valor_saque_anual,
        mes_aniversario=inp.mes_aniversario,
        mes_aniversario_nome=mes_inicio_nome,
        mes_fim_janela=mes_fim,
        mes_fim_janela_nome=mes_fim_nome,
        janela_saque_descricao=janela_desc,
        em_janela_saque_na_data_referencia=em_janela_ref,
        modalidade_atual=inp.modalidade_atual,
        cenario_demissao=inp.cenario_demissao,
        multa_rescisoria_pct=multa_pct,
        valor_multa_rescisoria=valor_multa,
        total_no_saque_rescisao=total_rescisao,
        total_no_saque_aniversario=total_aniversario,
        saldo_retido_na_demissao=saldo_retido,
        diferenca_imediata_demissao=diferenca_imediata,
        data_efetivacao_retorno_rescisao=data_efetivacao_retorno,
        carencia_retorno_mes_efetivacao=fg.carencia_retorno_mes_efetivacao,
        retorno_bloqueado_por_antecipacao=retorno_bloqueado,
        elegivel_antecipacao_na_data=elegivel_antecipacao,
        antecipacao_carencia_dias=fg.antecipacao_carencia_dias,
        antecipacao_valor_min_parcela=fg.antecipacao_valor_min_parcela,
        antecipacao_valor_max_parcela=fg.antecipacao_valor_max_parcela,
        antecipacao_max_parcelas_vigente=max_parcelas_vigente,
        antecipacao_max_parcelas_pos_transicao=fg.antecipacao_max_parcelas_pos_transicao,
        nota_mp_1331_2025=nota_mp_1331,
        alerts=alerts,
        proximos_passos=proximos_passos,
        audit_trail=audit_trail,
        legal_basis=fg.legal_basis,
    )
