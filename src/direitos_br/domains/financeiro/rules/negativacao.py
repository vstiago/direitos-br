"""Regras determinísticas de negativação indevida e prescrição em cadastros (SPC/Serasa)."""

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
    NegativacaoInput,
    NegativacaoResult,
)
from direitos_br.domains.financeiro.params import FinanceiroParams

_URL_CDC = "https://www.planalto.gov.br/ccivil_03/leis/l8078compilado.htm"
_URL_STJ_SUMULAS = (
    "https://scon.stj.jus.br/SCON/pesquisar.jsp?b=SUMU&"
    "livre=%40num%3D%22323%22+ou+%40num%3D%22359%22+ou+%40num%3D%22385%22+ou+%40num%3D%22548%22"
)
_URL_CONSUMIDOR_GOV = "https://www.consumidor.gov.br/"


def _negativacao_steps() -> list[ActionStep]:
    return [
        ActionStep(
            ordem=1,
            canal="Credor & Birô de Crédito (Serasa / SPC / SCPC Boa Vista)",
            acao=(
                "Capturar tela da anotação com data de disponibilização/origem e protocolar pedido "
                "de exclusão junto ao credor e ao birô."
            ),
            documentos_sugeridos=["Print completo do apontamento", "Comprovante de quitação/B.O."],
        ),
        ActionStep(
            ordem=2,
            canal="Consumidor.gov.br / Procon",
            acao=(
                "Se a baixa não ocorrer imediatamente, abrir reclamação com o comprovante de "
                "pagamento ou ausência de notificação prévia."
            ),
            documentos_sugeridos=["Comprovante de quitação", "Protocolo prévio"],
            url_oficial=_URL_CONSUMIDOR_GOV,
        ),
        ActionStep(
            ordem=3,
            canal="Juizado Especial Cível (JEC) / Defensoria Pública",
            acao=(
                "Requerer tutela de urgência para retirada do nome, declaração de inexistência "
                "do débito e eventual indenização (observada Súmula 385 STJ)."
            ),
            documentos_sugeridos=["Certidão negativa anterior", "Recibos/prints datados"],
        ),
    ]


def evaluate_negativacao_spc_serasa(
    inp: NegativacaoInput,
    params: FinanceiroParams,
    *,
    salario_minimo: Decimal,
) -> NegativacaoResult:
    """Avalia prazo de baixa (Súmula 548), 5 anos (323), notificação (359) e Súmula 385 STJ."""
    neg = params.negativacao
    direitos: list[str] = []
    prazos: list[StatutoryDeadline] = [
        StatutoryDeadline(
            descricao="Prazo máximo para o credor excluir anotação após quitação integral",
            prazo_quantidade=neg.prazo_baixa_pos_pagamento_dias_uteis,
            unidade="dias_uteis",
            base_legal="Súmula 548 do STJ",
        ),
        StatutoryDeadline(
            descricao="Prazo máximo de permanência de restrição em cadastro de inadimplentes",
            prazo_quantidade=neg.prazo_max_cadastro_anos,
            unidade="anos",
            base_legal="CDC art. 43 § 1º e Súmula 323 do STJ",
        ),
    ]
    citacoes: list[LegalCitation] = [
        LegalCitation(
            norma="Lei nº 8.078/1990 (CDC)",
            dispositivo="Art. 43, §§ 1º e 2º e Art. 42, parágrafo único",
            url_oficial=_URL_CDC,
            resumo=(
                "Limita negativação a 5 anos e exige notificação prévia por escrito ao consumidor."
            ),
        ),
        LegalCitation(
            norma="Súmulas 323, 359, 385 e 548 do STJ",
            dispositivo="Enunciados STJ",
            url_oficial=_URL_STJ_SUMULAS,
            resumo=(
                "Baixa em 5 dias úteis pós-pagamento (548), notificação pelo birô (359), "
                "limite de 5 anos (323) e ausência de dano moral se houver anotação anterior "
                "legítima (385)."
            ),
        ),
    ]
    ressalvas: list[str] = []
    valor_in = quantize_brl(inp.valor_cobrado_ou_pago_indevido)
    valor_restituicao = Decimal("0.00")
    devolucao_dobro = False
    direito_exclusao = False
    status = FinanceiroStatus.FORA_DO_PRAZO_OU_LIMITE

    if inp.tipo_ocorrencia == "divida_paga_nao_baixada":
        if inp.dias_uteis_apos_quitacao > neg.prazo_baixa_pos_pagamento_dias_uteis:
            direito_exclusao = True
            status = FinanceiroStatus.DIREITO_CONFIGURADO
            direitos.append(
                f"Exclusão imediata obrigatória: decorridos {inp.dias_uteis_apos_quitacao} dias "
                f"úteis após a quitação (prazo máximo de "
                f"{neg.prazo_baixa_pos_pagamento_dias_uteis} dias úteis pela Súmula 548 do STJ)."
            )
            resumo = (
                f"Manutenção indevida pós-quitação ({inp.dias_uteis_apos_quitacao} > "
                f"{neg.prazo_baixa_pos_pagamento_dias_uteis} dias úteis): exigível exclusão "
                "imediata (Súmula 548 STJ)."
            )
        else:
            status = FinanceiroStatus.PENDENTE_ANALISE_OU_PRAZO
            direitos.append(
                f"Credor ainda está dentro do prazo de "
                f"{neg.prazo_baixa_pos_pagamento_dias_uteis} dias úteis após pagamento integral "
                f"({inp.dias_uteis_apos_quitacao} dias úteis informados)."
            )
            resumo = (
                f"Ainda dentro do prazo legal de {neg.prazo_baixa_pos_pagamento_dias_uteis} dias "
                f"úteis pós-quitação (Súmula 548 STJ)."
            )

    elif inp.tipo_ocorrencia == "sem_notificacao_previa":
        if not inp.recebeu_notificacao_previa:
            direito_exclusao = True
            status = FinanceiroStatus.DIREITO_CONFIGURADO
            direitos.append(
                "Cancelamento imediato da inscrição por ausência de notificação prévia por "
                "escrito pelo órgão mantenedor do cadastro (art. 43 § 2º CDC e Súmula 359 STJ)."
            )
            resumo = (
                "Negativação irregular sem comunicação prévia (CDC art. 43 § 2º / Súmula 359 STJ): "
                "cabe cancelamento imediato."
            )
        else:
            resumo = (
                "Com notificação prévia recebida, a regularidade depende da existência/validade "
                "e não pagamento do débito."
            )

    elif inp.tipo_ocorrencia == "divida_mais_5_anos":
        limite_anos = Decimal(neg.prazo_max_cadastro_anos)
        if inp.anos_desde_vencimento_divida >= limite_anos:
            direito_exclusao = True
            status = FinanceiroStatus.DIREITO_CONFIGURADO
            direitos.append(
                f"Exclusão definitiva do cadastro restritivo (dívida vencida há "
                f"{inp.anos_desde_vencimento_divida} anos >= teto de "
                f"{neg.prazo_max_cadastro_anos} anos — CDC art. 43 § 1º e Súmula 323 STJ)."
            )
            resumo = (
                f"Prazo quinquenal expirado ({inp.anos_desde_vencimento_divida} anos): obrigatória "
                "exclusão do apontamento restritivo (Súmula 323 STJ)."
            )
        else:
            direitos.append(
                f"Cadastro dentro do limite temporal de {neg.prazo_max_cadastro_anos} anos "
                f"({inp.anos_desde_vencimento_divida} anos desde o vencimento)."
            )
            resumo = (
                f"Restrição ainda dentro do prazo quinquenal ({inp.anos_desde_vencimento_divida} "
                f"< {neg.prazo_max_cadastro_anos} anos)."
            )

    else:  # divida_inexistente_fraude
        direito_exclusao = True
        status = FinanceiroStatus.DIREITO_CONFIGURADO
        if inp.ja_pagou_valor_indevido and valor_in > Decimal("0.00"):
            devolucao_dobro = not inp.engano_justificavel
            valor_restituicao = (
                quantize_brl(valor_in * Decimal("2")) if devolucao_dobro else valor_in
            )
        direitos.extend(
            [
                "Cancelamento imediato da negativação e declaração de inexigibilidade da dívida.",
                f"Restituição estimada de {format_brl(valor_restituicao)}"
                + (
                    " em dobro (art. 42 par. único CDC)."
                    if devolucao_dobro
                    else " (quando houver pagamento indevido comprovado)."
                ),
            ]
        )
        resumo = (
            "Negativação por dívida inexistente ou fraude: exclusão imediata e inexigibilidade "
            + (
                f"com restituição de {format_brl(valor_restituicao)}."
                if valor_restituicao > Decimal("0.00")
                else "no JEC/Procon."
            )
        )

    cabimento_dano_moral = direito_exclusao and not inp.outra_negativacao_legitima_preexistente
    if inp.outra_negativacao_legitima_preexistente and direito_exclusao:
        ressalvas.append(
            "Súmula 385 do STJ: havendo outra negativação legítima preexistente, mantém-se o "
            "direito ao cancelamento da inscrição irregular, mas não cabe indenização por dano "
            "moral."
        )
        status = FinanceiroStatus.ELEGIVEL_COM_RESSALVAS

    valor_jec = (
        valor_restituicao
        if valor_restituicao > Decimal("0.00")
        else (valor_in if valor_in > Decimal("0.00") else None)
    )
    jec = evaluate_jec_routing(valor_jec, salario_minimo=salario_minimo, jec_params=params.jec)

    return NegativacaoResult(
        versao_parametros=params.meta.version,
        status=status,
        tipo_ocorrencia=inp.tipo_ocorrencia,
        direito_exclusao_imediata=direito_exclusao,
        cabimento_dano_moral=cabimento_dano_moral,
        prazo_baixa_dias_uteis=neg.prazo_baixa_pos_pagamento_dias_uteis,
        prazo_max_cadastro_anos=neg.prazo_max_cadastro_anos,
        devolucao_em_dobro=devolucao_dobro,
        valor_restituicao_estimado=valor_restituicao,
        direitos_aplicaveis=direitos,
        prazos=prazos,
        citacoes=citacoes,
        passos_acao=_negativacao_steps(),
        juizado_especial=jec,
        ressalvas=ressalvas,
        resumo=resumo,
        aviso_legal=AVISO_LEGAL_FINANCEIRO,
    )


__all__ = ["evaluate_negativacao_spc_serasa"]
