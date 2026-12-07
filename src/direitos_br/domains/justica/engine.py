"""Orquestradores públicos do domínio `justica`."""

from __future__ import annotations

from datetime import date

from direitos_br.domains.justica.models import (
    GratuidadeAcessoInput,
    GratuidadeAcessoResult,
    PensaoAlimenticiaInput,
    PensaoAlimenticiaResult,
)
from direitos_br.domains.justica.params import load_justica_params
from direitos_br.domains.justica.rules import (
    evaluate_gratuidade_acesso,
    evaluate_pensao_alimenticia,
)


def run_gratuidade_acesso(
    profile: GratuidadeAcessoInput,
    reference_date: date | None = None,
) -> GratuidadeAcessoResult:
    """Executa triagem determinística de Gratuidade de Justiça, Defensoria e Juizados."""
    j_params = load_justica_params(reference_date)
    return evaluate_gratuidade_acesso(profile, j_params)


def run_pensao_alimenticia(
    profile: PensaoAlimenticiaInput,
    reference_date: date | None = None,
) -> PensaoAlimenticiaResult:
    """Executa avaliação determinística de Pensão Alimentícia (Execução, Reajuste e Maioridade)."""
    j_params = load_justica_params(reference_date)
    return evaluate_pensao_alimenticia(profile, j_params)


__all__ = [
    "run_gratuidade_acesso",
    "run_pensao_alimenticia",
]
