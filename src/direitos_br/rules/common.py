"""Funções utilitárias compartilhadas para cálculo monetário exato com Decimal."""

from __future__ import annotations

from decimal import Decimal

from direitos_br.core.money import (
    CENTAVOS as CENTAVOS,
)
from direitos_br.core.money import (
    format_brl as format_brl,
)
from direitos_br.core.money import (
    quantize_brl as quantize_brl,
)
from direitos_br.models import HouseholdProfile, PersonProfile
from direitos_br.params import StatutoryParams


def member_cadunico_income(member: PersonProfile, params: StatutoryParams) -> Decimal:
    """Calcula a renda bruta do membro considerada no CadÚnico.

    Exclui renda de aprendiz/estágio (Lei 14.601/2023) e Auxílio-Inclusão (Lei 14.176/2021).
    """
    total = member.renda_mensal
    if member.recebe_bpc:
        total += params.bpc_loas.valor_mensal
    if member.recebe_aposentadoria_ate_1sm:
        aposentadoria = (
            member.valor_aposentadoria_ate_1sm
            if member.valor_aposentadoria_ate_1sm is not None
            else params.salario_minimo.valor
        )
        total += aposentadoria
    return total


def household_cadunico_income(profile: HouseholdProfile, params: StatutoryParams) -> Decimal:
    """Soma a renda familiar bruta mensal considerada no CadÚnico."""
    return sum(
        (member_cadunico_income(member, params) for member in profile.membros),
        start=Decimal("0.00"),
    )


def per_capita_display(total_income: Decimal, member_count: int) -> Decimal:
    """Calcula a renda per capita arredondada apenas para exibição."""
    if member_count <= 0:
        raise ValueError("Número de membros deve ser positivo.")
    return quantize_brl(total_income / Decimal(member_count))


def within_per_capita_limit(
    total_income: Decimal,
    member_count: int,
    limit_per_capita: Decimal,
) -> bool:
    """Compara renda total <= limite_per_capita * membros sem erro de arredondamento."""
    if member_count <= 0:
        return False
    return total_income <= (limit_per_capita * Decimal(member_count))


def cadunico_is_current(profile: HouseholdProfile, max_months: int = 24) -> bool:
    """Verifica se o CadÚnico está inscrito, atualizado (<= max_months) e sem averiguação."""
    return (
        profile.cadunico_inscrito
        and profile.cadunico_meses_desde_atualizacao <= max_months
        and not profile.cadunico_em_averiguacao
    )
