"""Regras determinísticas da Lei do Superendividamento (Lei nº 14.181/2021)."""

from __future__ import annotations

from decimal import Decimal

from direitos_br.core.citations import (
    AVISO_LEGAL_FINANCEIRO,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.core.money import format_brl, quantize_brl
from direitos_br.domains.consumidor.rules.jec import evaluate_jec_routing
from direitos_br.domains.financeiro.models import (
    FinanceiroStatus,
    SuperendividamentoInput,
    SuperendividamentoResult,
)
from direitos_br.domains.financeiro.params import FinanceiroParams

_URL_LEI_14181 = "https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2021/lei/l14181.htm"
_URL_DEC_11567 = "https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2023/decreto/d11567.htm"
_URL_CONSUMIDOR_GOV = "https://www.consumidor.gov.br/"


def _superendividamento_steps() -> list[ActionStep]:
    return [
        ActionStep(
            ordem=1,
            canal="Planilha de Gastos e Dívidas de Consumo",
            acao=(
                "Listar todas as dívidas de consumo (bancos, cartões, financeiras, carnês e "
                "contas atrasadas), separando gastos essenciais de sobrevivência."
            ),
            documentos_sugeridos=["Contratos/faturas atuais", "Comprovantes de renda e despesas"],
        ),
        ActionStep(
            ordem=2,
            canal="Procon / CEJUSC (Tribunal de Justiça) — Conciliação em Bloco",
            acao=(
                "Solicitar audiência global de repactuação de dívidas (art. 104-A do CDC) "
                "chamando todos os credores ao mesmo tempo."
            ),
            documentos_sugeridos=["Proposta de plano em até 5 anos", "Rol completo de credores"],
            url_oficial=_URL_CONSUMIDOR_GOV,
        ),
        ActionStep(
            ordem=3,
            canal="Defensoria Pública / Vara Cível ou JEC (Processo de Repactuação)",
            acao=(
                "Se credores recusarem acordo justo, pedir plano judicial compulsório "
                "(art. 104-B do CDC) preservando o mínimo existencial."
            ),
            documentos_sugeridos=["Ata de conciliação frustrada", "Comprovação de boa-fé"],
        ),
    ]


def evaluate_superendividamento(
    inp: SuperendividamentoInput,
    params: FinanceiroParams,
    *,
    salario_minimo: Decimal,
) -> SuperendividamentoResult:
    """Avalia enquadramento no art. 54-A / 104-A do CDC e preservação do mínimo existencial."""
    sup = params.superendividamento
    renda = quantize_brl(inp.renda_mensal_liquida)
    parcelas = quantize_brl(inp.parcelas_dividas_consumo_mensais)
    total_acum = quantize_brl(inp.total_dividas_consumo_acumulado)
    minimo = quantize_brl(sup.minimo_existencial_decreto)

    renda_disp = quantize_brl(max(Decimal("0.00"), renda - minimo))
    sobra = quantize_brl(renda - parcelas)
    compromete = sobra < minimo
    deficit = quantize_brl(max(Decimal("0.00"), minimo - sobra))
    comprometimento_pct = (
        Decimal("0.00")
        if renda == Decimal("0.00")
        else quantize_brl((parcelas * Decimal("100")) / renda)
    )
    meses_max = sup.prazo_max_plano_anos * 12
    parcela_60x = (
        quantize_brl(total_acum / Decimal(meses_max))
        if total_acum > Decimal("0.00")
        else Decimal("0.00")
    )

    enquadra = (
        not inp.ja_repactuou_nos_ultimos_2_anos
        and parcelas > Decimal("0.00")
        and (compromete or comprometimento_pct >= sup.comprometimento_alerta_pct)
    )

    direitos: list[str] = []
    ressalvas: list[str] = []
    prazos: list[StatutoryDeadline] = [
        StatutoryDeadline(
            descricao="Prazo máximo legal do plano de pagamento de superendividamento",
            prazo_quantidade=sup.prazo_max_plano_anos,
            unidade="anos",
            base_legal="CDC art. 104-A, caput (Lei nº 14.181/2021)",
        ),
        StatutoryDeadline(
            descricao="Carência máxima até o pagamento da 1ª parcela do plano judicial",
            prazo_quantidade=sup.carencia_primeira_parcela_max_dias,
            unidade="dias_corridos",
            base_legal="CDC art. 104-B, § 4º",
        ),
        StatutoryDeadline(
            descricao="Intervalo mínimo para requerer nova repactuação judicial",
            prazo_quantidade=sup.intervalo_nova_repactuacao_anos,
            unidade="anos",
            base_legal="CDC art. 104-A, § 5º",
        ),
    ]
    citacoes: list[LegalCitation] = [
        LegalCitation(
            norma="Lei nº 14.181/2021 (CDC)",
            dispositivo="Arts. 54-A, 104-A, 104-B e 104-C",
            url_oficial=_URL_LEI_14181,
            resumo=(
                "Garante audiência global e plano compulsório de até 5 anos para consumidor de "
                "boa-fé, preservado o mínimo existencial."
            ),
        ),
        LegalCitation(
            norma="Decreto nº 11.567/2023",
            dispositivo="Art. 3º",
            url_oficial=_URL_DEC_11567,
            resumo=(
                f"Fixa o mínimo existencial em {format_brl(minimo)} mensais (sob debate no "
                "STF — ADPFs 1005, 1006 e 1097)."
            ),
        ),
    ]

    if inp.ja_repactuou_nos_ultimos_2_anos:
        status = FinanceiroStatus.FORA_DO_PRAZO_OU_LIMITE
        ressalvas.append(
            f"O pedido de repactuação judicial exige intervalo de "
            f"{sup.intervalo_nova_repactuacao_anos} anos desde acordo homologado anteriormente "
            "(art. 104-A, § 5º do CDC)."
        )
        resumo = (
            "Repactuação judicial recente (< 2 anos): bloqueio temporal do art. 104-A § 5º do "
            "CDC; priorize renegociação extrajudicial ou Procon."
        )
    elif enquadra:
        status = (
            FinanceiroStatus.DIREITO_CONFIGURADO
            if compromete
            else FinanceiroStatus.ELEGIVEL_COM_RESSALVAS
        )
        direitos.extend(
            [
                f"Direito à audiência conciliatória global no Procon/CEJUSC com todos os credores "
                f"(comprometimento de {comprometimento_pct}% da renda líquida).",
                f"Preservação obrigatória do mínimo existencial (piso normativo do Decreto "
                f"nº 11.567/2023: {format_brl(minimo)}/mês — parcela teto sugerida ao plano: "
                f"{format_brl(renda_disp)}/mês).",
                f"Plano de até {meses_max} meses ({sup.prazo_max_plano_anos} anos) com carência "
                f"inicial de até {sup.carencia_primeira_parcela_max_dias} dias.",
            ]
        )
        if inp.inclui_emprestimo_consignado:
            direitos.append(
                "Empréstimo consignado integra a repactuação global de consumo (Recomendação "
                "CNJ 125/2021 e STF 2026: descontos não podem violar o mínimo existencial)."
            )
        if compromete:
            resumo = (
                f"Superendividamento caracterizado: após {format_brl(parcelas)} de parcelas, "
                f"sobram {format_brl(sobra)} — déficit de {format_brl(deficit)} frente ao mínimo "
                f"existencial de {format_brl(minimo)}."
            )
        else:
            resumo = (
                f"Alto comprometimento de renda ({comprometimento_pct}%): elegível à "
                f"repactuação em bloco (capacidade máxima estimada de {format_brl(renda_disp)}/mês "
                f"em até {meses_max} meses)."
            )
    else:
        status = FinanceiroStatus.FORA_DO_PRAZO_OU_LIMITE
        resumo = (
            f"Comprometimento de {comprometimento_pct}% preserva o mínimo existencial de "
            f"{format_brl(minimo)} (sobra de {format_brl(sobra)}/mês)."
        )

    if inp.dividas_excluidas_garantia_ou_fiscais > Decimal("0.00"):
        ressalvas.append(
            f"Parcelas de {format_brl(inp.dividas_excluidas_garantia_ou_fiscais)}/mês em dívidas "
            "com garantia real (imóvel/veículo alienado), tributos, pensão ou crédito rural "
            "ficam excluídas da repactuação forçada (art. 104-A, § 1º CDC)."
        )
    if params.meta.provisional:
        ressalvas.append(
            "Valor de mínimo existencial em R$ 600,00 é provisório para 2027 e depende de "
            "julgamento definitivo das ADPFs 1005/1006/1097 no STF."
        )
    else:
        ressalvas.append(
            "Observação: o STF analisa nas ADPFs 1005/1006/1097 a constitucionalidade do piso "
            "de R$ 600,00 fixado pelo Decreto nº 11.567/2023; tribunais frequentemente adotam "
            "critério ampliado conforme o caso."
        )

    valor_jec = total_acum if total_acum > Decimal("0.00") else (parcelas * Decimal("12"))
    jec = evaluate_jec_routing(
        valor_jec if valor_jec > Decimal("0.00") else None,
        salario_minimo=salario_minimo,
        jec_params=params.jec,
    )

    return SuperendividamentoResult(
        versao_parametros=params.meta.version,
        status=status,
        enquadra_superendividamento=enquadra,
        compromete_minimo_existencial=compromete,
        minimo_existencial_decreto=minimo,
        renda_disponivel_para_dividas=renda_disp,
        sobra_apos_parcelas=sobra,
        deficit_mensal_minimo_existencial=deficit,
        comprometimento_dividas_pct=comprometimento_pct,
        parcela_mensal_maxima_plano_5_anos=renda_disp,
        parcela_referencia_60x=parcela_60x,
        direitos_aplicaveis=direitos,
        prazos=prazos,
        citacoes=citacoes,
        passos_acao=_superendividamento_steps(),
        juizado_especial=jec,
        ressalvas=ressalvas,
        resumo=resumo,
        aviso_legal=AVISO_LEGAL_FINANCEIRO,
    )


__all__ = ["evaluate_superendividamento"]
