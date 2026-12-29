"""Orquestradores públicos do domínio `saude` (Core determinístico)."""

from __future__ import annotations

from datetime import date

from direitos_br.domains.saude._deprecation import warn_saude_domain_deprecated
from direitos_br.domains.saude.models import (
    FaltaSusInput,
    FaltaSusResult,
    FarmaciaPopularInput,
    FarmaciaPopularResult,
    RenameInput,
    RenameResult,
)
from direitos_br.domains.saude.params import load_saude_params
from direitos_br.domains.saude.rules import (
    evaluate_falta_sus,
    evaluate_farmacia_popular_saude,
    evaluate_rename_componente,
)
from direitos_br.params import load_params


def run_farmacia_popular(
    profile: FarmaciaPopularInput,
    reference_date: date | None = None,
) -> FarmaciaPopularResult:
    """Executa avaliação determinística do Farmácia Popular e Dignidade Menstrual."""
    warn_saude_domain_deprecated("run_farmacia_popular")
    ref_date = reference_date if reference_date is not None else date.today()
    s_params = load_saude_params(ref_date)
    social_params = load_params(ref_date)
    return evaluate_farmacia_popular_saude(profile, s_params, social_params, ref_date)


def run_rename_componente(
    profile: RenameInput,
    reference_date: date | None = None,
) -> RenameResult:
    """Executa roteamento determinístico nos Componentes da RENAME (CBAF/CESAF/CEAF)."""
    warn_saude_domain_deprecated("run_rename_componente")
    ref_date = reference_date if reference_date is not None else date.today()
    s_params = load_saude_params(ref_date)
    return evaluate_rename_componente(profile, s_params, ref_date)


def run_falta_sus(
    profile: FaltaSusInput,
    reference_date: date | None = None,
) -> FaltaSusResult:
    """Executa orientação determinística para falta no SUS (OuvSUS 136 / DPE / STF)."""
    warn_saude_domain_deprecated("run_falta_sus")
    ref_date = reference_date if reference_date is not None else date.today()
    s_params = load_saude_params(ref_date)
    social_params = load_params(ref_date)
    return evaluate_falta_sus(profile, s_params, social_params, ref_date)


__all__ = [
    "run_falta_sus",
    "run_farmacia_popular",
    "run_rename_componente",
]
