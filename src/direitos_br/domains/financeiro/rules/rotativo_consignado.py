"""Regras determinísticas de teto do rotativo (100%) e margem consignável INSS/BPC/CLT."""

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
    RotativoConsignadoInput,
    RotativoConsignadoResult,
)
from direitos_br.domains.financeiro.params import FinanceiroParams

_URL_LEI_14690 = "https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2023/lei/l14690.htm"
_URL_CMN_5112 = (
    "https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo"
    "?tipo=Resolu%C3%A7%C3%A3o%20CMN&numero=5112"
)
_URL_LEI_10820 = "https://www.planalto.gov.br/ccivil_03/leis/2003/l10.820.htm"
_URL_BCB_RDR = "https://www.bcb.gov.br/meubc/registrar_reclamacao"
_URL_CONSUMIDOR_GOV = "https://www.consumidor.gov.br/"


def _rotativo_consignado_steps(modalidade: str) -> list[ActionStep]:
    if modalidade == "rotativo_cartao":
        return [
            ActionStep(
                ordem=1,
                canal="SAC / Ouvidoria do Emissor do Cartão",
                acao=(
                    "Contestar cobrança de juros/encargos superiores a 100% do saldo original "
                    "(Lei nº 14.690/2023 e Res. CMN nº 5.112/2023) exigindo recálculo da fatura."
                ),
                documentos_sugeridos=["Faturas do cartão desde a entrada no rotativo", "Protocolo"],
                url_oficial=_URL_CMN_5112,
            ),
            ActionStep(
                ordem=2,
                canal="Banco Central (RDR) & Consumidor.gov.br",
                acao="Protocolar reclamação se o emissor não aplicar o teto legal de 100%.",
                documentos_sugeridos=["Demonstrativo da fatura original vs. cobrada"],
                url_oficial=_URL_BCB_RDR,
            ),
            ActionStep(
                ordem=3,
                canal="Procon / Juizado Especial Cível (JEC)",
                acao=(
                    "Exigir revisão judicial do saldo e devolução em dobro de eventual excesso já "
                    "pago (art. 42 par. único CDC)."
                ),
                documentos_sugeridos=["Faturas", "Comprovantes de pagamento"],
            ),
        ]
    return [
        ActionStep(
            ordem=1,
            canal="Meu INSS / CTPS Digital / Banco Consignatário",
            acao=(
                "Emitir histórico de empréstimos consignados e identificar contratos acima da "
                "margem legal, juros acima do teto ou sem autorização."
            ),
            documentos_sugeridos=["Extrato de consignações (HISCON / eSocial)"],
        ),
        ActionStep(
            ordem=2,
            canal="Banco Central (RDR) & Consumidor.gov.br",
            acao=(
                "Contestar desconto indevido ou bloqueado exigindo suspensão da averbação e "
                "restituição dos descontos."
            ),
            documentos_sugeridos=["Contracheque / HISCON", "Protocolo do banco"],
            url_oficial=_URL_CONSUMIDOR_GOV,
        ),
        ActionStep(
            ordem=3,
            canal="Defensoria Pública / Procon / Juizado Especial",
            acao=(
                "Em caso de empréstimo não autorizado ou superação da margem, ingressar com pedido "
                "de cancelamento e devolução em dobro (art. 42 par. único CDC)."
            ),
            documentos_sugeridos=["Extrato de pagamento", "Declaração de não contratação"],
        ),
    ]


def evaluate_rotativo_consignado(
    inp: RotativoConsignadoInput,
    params: FinanceiroParams,
    *,
    salario_minimo: Decimal,
) -> RotativoConsignadoResult:
    """Avalia teto de 100% no rotativo do cartão e margem/teto do consignado INSS/BPC/CLT."""
    rc = params.rotativo_consignado
    direitos: list[str] = []
    prazos: list[StatutoryDeadline] = []
    citacoes: list[LegalCitation] = []
    ressalvas: list[str] = []

    violacao = False
    teto_legal = Decimal("0.00")
    excesso = Decimal("0.00")
    valor_restituicao = Decimal("0.00")
    devolucao_dobro = False
    lim_emp = Decimal("0.00")
    lim_cartao = Decimal("0.00")
    lim_total = Decimal("0.00")
    disp_emp = Decimal("0.00")
    disp_total = Decimal("0.00")
    excesso_mensal = Decimal("0.00")
    excede_juros = False

    if inp.modalidade == "rotativo_cartao":
        orig = quantize_brl(inp.valor_divida_original)
        cobrado = quantize_brl(inp.total_cobrado_com_juros)
        mult_teto = Decimal("1") + (rc.rotativo_teto_encargos_pct / Decimal("100"))
        teto_legal = quantize_brl(orig * mult_teto)
        excesso = quantize_brl(max(Decimal("0.00"), cobrado - teto_legal))
        violacao = excesso > Decimal("0.00")

        citacoes.extend(
            [
                LegalCitation(
                    norma="Lei nº 14.690/2023",
                    dispositivo="Art. 28, caput e § 1º",
                    url_oficial=_URL_LEI_14690,
                    resumo=(
                        "Juros e encargos financeiros no rotativo e parcelamento de fatura não "
                        "podem exceder o valor original da dívida (teto de 100% — máximo 2x)."
                    ),
                ),
                LegalCitation(
                    norma="Resolução CMN nº 5.112/2023",
                    dispositivo="Art. 1º e alterações",
                    url_oficial=_URL_CMN_5112,
                    resumo=(
                        "Regulamenta o limite acumulado de 100% do principal no saldo levado ao "
                        "rotativo ou parcelamento de fatura."
                    ),
                ),
            ]
        )

        if violacao:
            status = FinanceiroStatus.DIREITO_CONFIGURADO
            devolucao_dobro = inp.ja_pagou_excesso and not inp.engano_justificavel
            valor_restituicao = quantize_brl(excesso * Decimal("2")) if devolucao_dobro else excesso
            direitos.extend(
                [
                    f"Revisão imediata da fatura: limite máximo legal de {format_brl(teto_legal)} "
                    f"(principal {format_brl(orig)} + até {rc.rotativo_teto_encargos_pct}%).",
                    f"Abatimento ou restituição do excesso de {format_brl(excesso)}"
                    + (
                        f" — em dobro ({format_brl(valor_restituicao)}) por pagamento indevido "
                        "(art. 42 par. único CDC)."
                        if devolucao_dobro
                        else "."
                    ),
                ]
            )
            resumo = (
                f"Violação do teto de 100% do rotativo detectada: cobrado {format_brl(cobrado)} "
                f"contra teto máximo de {format_brl(teto_legal)} (excesso de "
                f"{format_brl(excesso)})."
            )
        elif orig > Decimal("0.00"):
            status = FinanceiroStatus.ELEGIVEL_COM_RESSALVAS
            direitos.append(
                f"Cobrança ({format_brl(cobrado)}) dentro do teto legal máximo de "
                f"{format_brl(teto_legal)} (2x o principal)."
            )
            ressalvas.append(
                "Mesmo dentro do teto de 100%, juros de rotativo são muito altos; compare "
                "parcelamento com CET menor ou portabilidade de dívida."
            )
            resumo = (
                f"Rotativo dentro do teto de 100%: total de {format_brl(cobrado)} abaixo ou igual "
                f"ao máximo legal de {format_brl(teto_legal)}."
            )
        else:
            status = FinanceiroStatus.FORA_DO_PRAZO_OU_LIMITE
            resumo = "Informe o valor original da dívida do rotativo maior que zero para apurar."

        valor_causa = valor_restituicao if valor_restituicao > Decimal("0.00") else cobrado
        jec = evaluate_jec_routing(
            valor_causa if valor_causa > Decimal("0.00") else None,
            salario_minimo=salario_minimo,
            jec_params=params.jec,
        )
    else:
        base = quantize_brl(inp.renda_liquida_base)
        desc_emp = quantize_brl(inp.desconto_emprestimo_atual)
        desc_cart = quantize_brl(inp.desconto_cartao_atual)
        desc_total = quantize_brl(desc_emp + desc_cart)

        if inp.perfil_consignado == "inss_aposentado_pensionista":
            pct_emp = rc.inss_margem_emprestimo_pct
            pct_cart = rc.inss_margem_cartao_credito_pct + rc.inss_margem_cartao_beneficio_pct
            pct_tot = rc.inss_margem_total_pct
            perfil_label = "INSS (Aposentado/Pensionista)"
        elif inp.perfil_consignado == "bpc_loas":
            pct_emp = rc.bpc_margem_emprestimo_pct
            pct_cart = rc.bpc_margem_cartao_pct
            pct_tot = rc.bpc_margem_total_pct
            perfil_label = "BPC/LOAS (Lei 14.601/2023)"
        else:
            pct_emp = rc.clt_margem_emprestimo_pct
            pct_cart = rc.clt_margem_cartao_pct
            pct_tot = rc.clt_margem_total_pct
            perfil_label = "CLT Privado (Crédito do Trabalhador)"

        lim_emp = quantize_brl(base * pct_emp / Decimal("100"))
        lim_cartao = quantize_brl(base * pct_cart / Decimal("100"))
        lim_total = quantize_brl(base * pct_tot / Decimal("100"))
        disp_emp = quantize_brl(max(Decimal("0.00"), lim_emp - desc_emp))
        disp_total = quantize_brl(max(Decimal("0.00"), lim_total - desc_total))
        exc_emp = quantize_brl(max(Decimal("0.00"), desc_emp - lim_emp))
        exc_tot = quantize_brl(max(Decimal("0.00"), desc_total - lim_total))
        excesso_mensal = max(exc_emp, exc_tot)

        if (
            inp.perfil_consignado in ("inss_aposentado_pensionista", "bpc_loas")
            and inp.taxa_juros_mensal_cobrada_pct is not None
        ):
            teto_juros_ref = (
                rc.inss_teto_juros_cartao_am
                if desc_cart > Decimal("0.00") and desc_emp == Decimal("0.00")
                else rc.inss_teto_juros_emprestimo_am
            )
            if inp.taxa_juros_mensal_cobrada_pct > teto_juros_ref:
                excede_juros = True

        bloqueio_90d = (
            inp.perfil_consignado in ("inss_aposentado_pensionista", "bpc_loas")
            and inp.dias_desde_concessao_inss < rc.inss_bloqueio_inicial_dias
        )

        citacoes.append(
            LegalCitation(
                norma="Lei nº 10.820/2003 (Leis 14.431/2022, 14.601/2023 e 15.179/2025)",
                dispositivo="Arts. 1º e 6º, §§ 5º e 5º-A",
                url_oficial=_URL_LEI_10820,
                resumo=(
                    f"{perfil_label}: margem de {pct_emp}% empréstimo + {pct_cart}% cartão "
                    f"(teto total {pct_tot}%)."
                ),
            )
        )
        if inp.perfil_consignado in ("inss_aposentado_pensionista", "bpc_loas"):
            prazos.append(
                StatutoryDeadline(
                    descricao="Bloqueio inicial para novos consignados após concessão do benefício",
                    prazo_quantidade=rc.inss_bloqueio_inicial_dias,
                    unidade="dias_corridos",
                    base_legal="IN PRES/INSS nº 138/2022",
                )
            )

        violacao = inp.desconto_nao_autorizado or excesso_mensal > Decimal("0.00") or excede_juros
        if inp.desconto_nao_autorizado:
            devolucao_dobro = not inp.engano_justificavel and desc_total > Decimal("0.00")
            valor_restituicao = (
                quantize_brl(desc_total * Decimal("2")) if devolucao_dobro else desc_total
            )
        elif excesso_mensal > Decimal("0.00"):
            valor_restituicao = excesso_mensal

        if violacao:
            status = FinanceiroStatus.DIREITO_CONFIGURADO
        elif bloqueio_90d:
            status = FinanceiroStatus.PENDENTE_ANALISE_OU_PRAZO
        elif base > Decimal("0.00"):
            status = FinanceiroStatus.ELEGIVEL_COM_RESSALVAS
        else:
            status = FinanceiroStatus.FORA_DO_PRAZO_OU_LIMITE

        direitos.append(
            f"Teto legal ({perfil_label}): {format_brl(lim_emp)} empréstimo ({pct_emp}%) + "
            f"{format_brl(lim_cartao)} cartão ({pct_cart}%) = {format_brl(lim_total)} total "
            f"({pct_tot}%)."
        )
        if inp.perfil_consignado == "clt_privado":
            direitos.append(
                f"Crédito do Trabalhador (Lei nº 15.179/2025): desconto via eSocial sem exigir "
                f"convênio da empresa; garantia rescisória opcional até "
                f"{rc.clt_garantia_fgts_max_pct}% do saldo FGTS + "
                f"{rc.clt_garantia_multa_fgts_pct}% da multa."
            )
        if inp.desconto_nao_autorizado:
            direitos.append(
                f"Desconto consignado não autorizado: cancelamento imediato e restituição "
                f"estimada por mês em dobro de {format_brl(valor_restituicao)} "
                "(art. 42 par. único CDC)."
            )
        if excesso_mensal > Decimal("0.00"):
            direitos.append(
                f"Margem consignável excedida em {format_brl(excesso_mensal)}/mês: exigir "
                "adequação ao limite legal sem custo."
            )
        if excede_juros:
            direitos.append(
                f"Taxa informada ({inp.taxa_juros_mensal_cobrada_pct}% a.m.) supera o teto "
                f"regulatório vigente do INSS ({rc.inss_teto_juros_emprestimo_am}% empréstimo / "
                f"{rc.inss_teto_juros_cartao_am}% cartão)."
            )
        if bloqueio_90d:
            ressalvas.append(
                f"Benefício concedido há {inp.dias_desde_concessao_inss} dias (< "
                f"{rc.inss_bloqueio_inicial_dias} dias): averbação de novos consignados fica "
                "bloqueada até completar 90 dias (desbloqueio no Meu INSS)."
            )
        if inp.perfil_consignado == "inss_aposentado_pensionista":
            ressalvas.append(
                "O adicional de 25% da aposentadoria por incapacidade permanente (grande "
                "invalidez) não entra na base da margem consignável."
            )

        resumo = (
            f"Consignado {perfil_label} sobre {format_brl(base)}: "
            f"teto total {format_brl(lim_total)}"
            f" ({pct_tot}%) | disponível hoje {format_brl(disp_total)}/mês"
            + (
                f" | ALERTA: violação detectada (excesso {format_brl(excesso_mensal)}/mês)."
                if violacao
                else "."
            )
        )
        valor_jec = (
            valor_restituicao
            if valor_restituicao > Decimal("0.00")
            else (lim_total if lim_total > Decimal("0.00") else None)
        )
        jec = evaluate_jec_routing(valor_jec, salario_minimo=salario_minimo, jec_params=params.jec)

    return RotativoConsignadoResult(
        versao_parametros=params.meta.version,
        status=status,
        modalidade=inp.modalidade,
        violacao_teto_detectada=violacao,
        teto_legal_total=teto_legal,
        excesso_acima_teto=excesso,
        valor_restituicao_estimado=valor_restituicao,
        devolucao_em_dobro=devolucao_dobro,
        limite_emprestimo_mensal=lim_emp,
        limite_cartao_mensal=lim_cartao,
        limite_total_mensal=lim_total,
        margem_disponivel_emprestimo=disp_emp,
        margem_disponivel_total=disp_total,
        excesso_mensal_desconto=excesso_mensal,
        excede_teto_juros_inss=excede_juros,
        direitos_aplicaveis=direitos,
        prazos=prazos,
        citacoes=citacoes,
        passos_acao=_rotativo_consignado_steps(inp.modalidade),
        juizado_especial=jec,
        ressalvas=ressalvas,
        resumo=resumo,
        aviso_legal=AVISO_LEGAL_FINANCEIRO,
    )


__all__ = ["evaluate_rotativo_consignado"]
