"""Regras de enquadramento nos Juizados Especiais Cíveis (Lei nº 9.099/1995)."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from direitos_br.core.money import format_brl, quantize_brl
from direitos_br.domains.consumidor.models import JecRoutingInfo
from direitos_br.domains.consumidor.params import JecParams


def evaluate_jec_routing(
    valor_causa: Decimal | None,
    *,
    salario_minimo: Decimal,
    jec_params: JecParams,
) -> JecRoutingInfo:
    """Enquadra o valor econômico estimado nas alçadas de 20 SM e 40 SM do JEC."""
    limite_sem = quantize_brl(salario_minimo * Decimal(jec_params.limite_sem_advogado_sm))
    limite_com = quantize_brl(salario_minimo * Decimal(jec_params.limite_com_advogado_sm))

    via: Literal[
        "jec_sem_advogado",
        "jec_com_advogado",
        "justica_comum",
        "valor_nao_informado",
    ]
    ref_val = quantize_brl(valor_causa) if valor_causa is not None else None

    if ref_val is None or ref_val <= Decimal("0.00"):
        via = "valor_nao_informado"
        resumo = (
            f"Sem valor econômico informado: causas de até {format_brl(limite_sem)} "
            f"(20 SM) tramitam no JEC sem advogado; até {format_brl(limite_com)} (40 SM) "
            "no JEC com advogado/Defensoria Pública."
        )
    elif ref_val <= limite_sem:
        via = "jec_sem_advogado"
        resumo = (
            f"Valor de referência ({format_brl(ref_val)}) dentro da alçada de até 20 SM "
            f"({format_brl(limite_sem)}): cabe ação gratuita no Juizado Especial Cível sem "
            "advogado em 1º grau (ou via Defensoria Pública)."
        )
    elif ref_val <= limite_com:
        via = "jec_com_advogado"
        resumo = (
            f"Valor de referência ({format_brl(ref_val)}) entre 20 SM e 40 SM "
            f"({format_brl(limite_com)}): cabe Juizado Especial Cível com assistência "
            "obrigatória de advogado ou Defensoria Pública."
        )
    else:
        via = "justica_comum"
        resumo = (
            f"Valor de referência ({format_brl(ref_val)}) supera 40 SM "
            f"({format_brl(limite_com)}): exige Justiça Comum com advogado ou "
            "Defensoria Pública (salvo renúncia expressa ao excedente no JEC)."
        )

    return JecRoutingInfo(
        valor_causa_referencia=ref_val,
        salario_minimo_referencia=quantize_brl(salario_minimo),
        limite_jec_sem_advogado=limite_sem,
        limite_jec_com_advogado=limite_com,
        via_recomendada=via,
        resumo=resumo,
    )


__all__ = ["evaluate_jec_routing"]
