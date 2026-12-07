"""Orquestradores públicos do domínio `tributario`."""

from __future__ import annotations

from datetime import date

from direitos_br.domains.tributario.models import (
    CashbackReformaInput,
    CashbackReformaResult,
    IrDoencaGraveInput,
    IrDoencaGraveResult,
    IrpfAnualInput,
    IrpfAnualResult,
)
from direitos_br.domains.tributario.params import load_tributario_params
from direitos_br.domains.tributario.rules import (
    evaluate_cashback_reforma,
    evaluate_ir_doenca_grave,
    evaluate_irpf_anual,
)


def run_ir_doenca_grave(
    profile: IrDoencaGraveInput,
    reference_date: date | None = None,
) -> IrDoencaGraveResult:
    """Executa avaliação determinística de isenção de IRPF por doença grave (Lei nº 7.713/88)."""
    t_params = load_tributario_params(reference_date)
    return evaluate_ir_doenca_grave(profile, t_params)


def run_irpf_anual(
    profile: IrpfAnualInput,
    reference_date: date | None = None,
) -> IrpfAnualResult:
    """Executa comparativo determinístico do IRPF Anual (Simplificado x Completo)."""
    t_params = load_tributario_params(reference_date)
    return evaluate_irpf_anual(profile, t_params)


def run_cashback_reforma(
    profile: CashbackReformaInput,
    reference_date: date | None = None,
) -> CashbackReformaResult:
    """Executa simulação determinística de Cashback CBS/IBS da Reforma Tributária."""
    t_params = load_tributario_params(reference_date)
    return evaluate_cashback_reforma(profile, t_params)


__all__ = [
    "run_cashback_reforma",
    "run_ir_doenca_grave",
    "run_irpf_anual",
]
