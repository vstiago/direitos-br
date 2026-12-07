"""Regras determinísticas puras do domínio `tributario`."""

from direitos_br.domains.tributario.rules.cashback_reforma import evaluate_cashback_reforma
from direitos_br.domains.tributario.rules.ir_doenca_grave import evaluate_ir_doenca_grave
from direitos_br.domains.tributario.rules.irpf_anual import evaluate_irpf_anual

__all__ = [
    "evaluate_cashback_reforma",
    "evaluate_ir_doenca_grave",
    "evaluate_irpf_anual",
]
