"""Política estrutural Zero-PII delegada a ``ecobr_core.zero_pii`` (``DIREITOS_PII_PACK``)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ecobr_core.zero_pii import BASE_ZERO_PII_POLICY, DIREITOS_PII_PACK
from ecobr_core.zero_pii import detect_pii_in_string as _detect_pii_in_string
from ecobr_core.zero_pii import scan_payload_zero_pii as _scan_payload_zero_pii
from pydantic import BaseModel, ConfigDict, model_validator

# Campos estritamente booleanos ou inteiros de elegibilidade cujos nomes contêm
# tokens ("cpf", "cnpj", "cnh", "pis") mas jamais carregam identificadores pessoais.
_DIREITOS_ALLOWED_BOOLEAN_KEYS: frozenset[str] = frozenset(
    {
        "cpf_regular",
        "cnpj_regular_e_declaracao_entregue",
        "possui_cpf_regular",
        "cpf_responsavel_regular",
        "cnh_compativel",
        "contrato_ativo_reforma_mesmo_cpf",
        "cnh_provisoria_ppd",
    }
)
_DIREITOS_ALLOWED_INTEGER_KEYS: dict[str, tuple[int, int]] = {
    "anos_cadastro_pis_pasep": (0, 80),
}

DIREITOS_ZERO_PII_POLICY = DIREITOS_PII_PACK.merge(BASE_ZERO_PII_POLICY).extend(
    allowed_boolean_keys=_DIREITOS_ALLOWED_BOOLEAN_KEYS,
    allowed_integer_keys=_DIREITOS_ALLOWED_INTEGER_KEYS,
    key_error_hint=DIREITOS_PII_PACK.key_error_hint,
)
FORBIDDEN_PII_KEYS: frozenset[str] = DIREITOS_ZERO_PII_POLICY.prohibited_keys


def detect_pii_in_string(value: str) -> str | None:
    """Detecta padrões estruturados de PII em texto livre."""
    return _detect_pii_in_string(value, policy=DIREITOS_ZERO_PII_POLICY)


def validate_no_pii_text(value: str, field_name: str = "entrada") -> str:
    """Valida que uma string não contém padrões estruturados de PII."""
    reason = detect_pii_in_string(value)
    if reason is not None:
        raise ValueError(
            f"Possível dado pessoal ({reason}) detectado no campo '{field_name}' "
            "e rejeitado pela política Zero-PII."
        )
    return value


def scan_payload_zero_pii(value: Any, path: str = "entrada") -> None:
    """Valida recursivamente ausência de chaves proibidas e padrões PII."""
    _scan_payload_zero_pii(value, policy=DIREITOS_ZERO_PII_POLICY, path=path)


class StrictZeroPIIModel(BaseModel):
    """Base estrita vinculada à ``DIREITOS_ZERO_PII_POLICY`` (``extra='forbid'``)."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_default=True,
    )

    @model_validator(mode="before")
    @classmethod
    def _reject_pii(cls, data: Any) -> Any:
        if isinstance(data, BaseModel):
            scan_payload_zero_pii(data.model_dump())
        elif isinstance(data, Mapping):
            scan_payload_zero_pii(data)
        return data


__all__ = [
    "DIREITOS_ZERO_PII_POLICY",
    "FORBIDDEN_PII_KEYS",
    "StrictZeroPIIModel",
    "detect_pii_in_string",
    "scan_payload_zero_pii",
    "validate_no_pii_text",
]
