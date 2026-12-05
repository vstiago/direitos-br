"""Testes das tabelas normativas versionadas por data e precisão Decimal."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from direitos_br.params import list_parameter_versions, load_params


def test_list_parameter_versions_sorted() -> None:
    versions = list_parameter_versions()
    assert [v.version for v in versions] == ["2026-01", "2026-10", "2027-01"]
    assert versions[0].effective_from == date(2026, 1, 1)
    assert versions[0].provisional is False
    assert versions[1].effective_from == date(2026, 10, 1)
    assert versions[1].provisional is False
    assert versions[2].effective_from == date(2027, 1, 1)
    assert versions[2].provisional is True


def test_load_params_date_routing() -> None:
    pre_oct = load_params(date(2026, 6, 15))
    assert pre_oct.meta.version == "2026-01"
    assert pre_oct.meta.provisional is False
    assert pre_oct.bolsa_familia.brc_por_pessoa == Decimal("142.00")
    assert pre_oct.bolsa_familia.piso_familiar == Decimal("600.00")
    assert pre_oct.bolsa_familia.bpi_menor_7_anos == Decimal("150.00")
    assert pre_oct.bolsa_familia.bvf_7_a_17_gestante_nutriz == Decimal("50.00")

    oct_exact = load_params(date(2026, 10, 1))
    assert oct_exact.meta.version == "2026-10"
    assert oct_exact.meta.provisional is False
    assert oct_exact.bolsa_familia.brc_por_pessoa == Decimal("164.00")
    assert oct_exact.bolsa_familia.piso_familiar == Decimal("691.00")
    assert oct_exact.bolsa_familia.bpi_menor_7_anos == Decimal("173.00")
    assert oct_exact.bolsa_familia.bvf_7_a_17_gestante_nutriz == Decimal("58.00")

    dec_2026 = load_params(date(2026, 12, 5))
    assert dec_2026.meta.version == "2026-10"
    assert dec_2026.meta.provisional is False

    jan_2027 = load_params(date(2027, 1, 1))
    assert jan_2027.meta.version == "2027-01"
    assert jan_2027.meta.provisional is True
    assert jan_2027.salario_minimo.valor == Decimal("1744.00")
    assert jan_2027.inss_aposentadoria.pontos_mulher == 94
    assert jan_2027.inss_aposentadoria.pontos_homem == 104


def test_minimum_wage_2026_exact_decimals() -> None:
    params = load_params(date(2026, 10, 1))
    sm = params.salario_minimo
    assert sm.valor == Decimal("1621.00")
    assert sm.um_quarto == Decimal("405.25")
    assert sm.meio == Decimal("810.50")
    assert sm.dois == Decimal("3242.00")
    assert sm.tres == Decimal("4863.00")
    assert params.inss_aposentadoria.teto == Decimal("8475.55")
    assert params.seguro_desemprego.teto == Decimal("2518.65")
    assert params.abono_salarial.limite_remuneracao_mensal == Decimal("2766.00")


def test_load_params_before_earliest_date_raises() -> None:
    with pytest.raises(ValueError, match="anterior à primeira tabela"):
        load_params(date(2025, 12, 31))
