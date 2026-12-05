"""Motor determinístico, zero-PII e servidor MCP para benefícios sociais federais do Brasil."""

from direitos_br.engine import run_checkup
from direitos_br.models import (
    CheckupReport,
    EligibilityStatus,
    HouseholdProfile,
    PersonProfile,
    ProgramResult,
)
from direitos_br.params import StatutoryParams, list_parameter_versions, load_params

__all__ = [
    "CheckupReport",
    "EligibilityStatus",
    "HouseholdProfile",
    "PersonProfile",
    "ProgramResult",
    "StatutoryParams",
    "list_parameter_versions",
    "load_params",
    "run_checkup",
]

__version__ = "0.1.0"
