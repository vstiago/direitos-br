"""Testes da política estrita zero-PII (rejeição de CPF, NIS, nome, endereço e extras)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from direitos_br.models import HouseholdProfile, PersonProfile


@pytest.mark.parametrize(
    "pii_key,pii_value",
    [
        ("cpf", "12345678900"),
        ("NIS", "12345678901"),
        ("nome", "Maria Silva"),
        ("name", "Maria Silva"),
        ("endereco", "Rua das Flores, 10"),
        ("address", "Rua das Flores, 10"),
        ("email", "maria@example.com"),
        ("telefone", "11999990000"),
        ("rg", "1234567"),
    ],
)
def test_person_profile_rejects_pii_keys(pii_key: str, pii_value: str) -> None:
    payload: dict[str, object] = {"idade": 30, pii_key: pii_value}
    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        PersonProfile.model_validate(payload)


@pytest.mark.parametrize(
    "pii_key,pii_value",
    [
        ("cpf", "12345678900"),
        ("nis", "12345678901"),
        ("nome_completo", "João Santos"),
        ("endereco", "Av. Brasil, 500"),
        ("cep", "01001-000"),
    ],
)
def test_household_profile_rejects_pii_keys(pii_key: str, pii_value: str) -> None:
    payload: dict[str, object] = {
        "membros": [{"idade": 40}],
        pii_key: pii_value,
    }
    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        HouseholdProfile.model_validate(payload)


def test_extra_forbid_rejects_arbitrary_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        PersonProfile.model_validate({"idade": 25, "campo_desconhecido": "valor"})

    with pytest.raises(ValidationError):
        HouseholdProfile.model_validate(
            {
                "membros": [{"idade": 25}],
                "observacao_livre": "texto arbitrario",
            }
        )


@pytest.mark.parametrize(
    "pii_key,pii_value",
    [
        ("cartao_sus", "700000000000000"),
        ("numero_carteirinha", "000123456789"),
        ("codigo_reserva", "XYZ123"),
        ("localizador", "ABC987"),
        ("pnr", "PNR456"),
        ("unidade_consumidora", "1234567890"),
        ("numero_protocolo", "2026000112233"),
        ("placa", "ABC1D23"),
        ("chassi", "9BWZZZ377VT004251"),
    ],
)
def test_extended_consumer_and_health_pii_keys_rejected(pii_key: str, pii_value: str) -> None:
    payload: dict[str, object] = {"idade": 35, pii_key: pii_value}
    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        PersonProfile.model_validate(payload)
