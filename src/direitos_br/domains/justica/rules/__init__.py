"""Regras determinísticas puras do domínio `justica`."""

from direitos_br.domains.justica.rules.gratuidade_acesso import evaluate_gratuidade_acesso
from direitos_br.domains.justica.rules.pensao_alimenticia import evaluate_pensao_alimenticia

__all__ = [
    "evaluate_gratuidade_acesso",
    "evaluate_pensao_alimenticia",
]
