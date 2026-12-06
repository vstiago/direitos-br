"""Primitivas compartilhadas entre domínios (Zero-PII, Decimal, citações, TOML e registro)."""

from direitos_br.core.citations import (
    AVISO_LEGAL,
    AVISO_LEGAL_CONSUMIDOR,
    AVISO_LEGAL_SAUDE,
    ActionStep,
    LegalCitation,
    StatutoryDeadline,
)
from direitos_br.core.money import CENTAVOS, format_brl, quantize_brl
from direitos_br.core.params_loader import (
    DomainParamsMeta,
    MetaLike,
    ParameterVersionSummary,
    load_toml_versions,
    select_params_for_date,
    summarize_versions,
)
from direitos_br.core.registry import DomainRegistry, DomainSpec, parse_domains_spec
from direitos_br.core.zero_pii import FORBIDDEN_PII_KEYS, StrictZeroPIIModel

__all__ = [
    "AVISO_LEGAL",
    "AVISO_LEGAL_CONSUMIDOR",
    "AVISO_LEGAL_SAUDE",
    "CENTAVOS",
    "FORBIDDEN_PII_KEYS",
    "ActionStep",
    "DomainParamsMeta",
    "DomainRegistry",
    "DomainSpec",
    "LegalCitation",
    "MetaLike",
    "ParameterVersionSummary",
    "StatutoryDeadline",
    "StrictZeroPIIModel",
    "format_brl",
    "load_toml_versions",
    "parse_domains_spec",
    "quantize_brl",
    "select_params_for_date",
    "summarize_versions",
]
