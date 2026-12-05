"""Motor determinístico, zero-PII e servidor MCP para benefícios sociais federais do Brasil."""

from direitos_br.engine import (
    run_abono_salarial,
    run_checkup,
    run_inss_retirement,
    run_mcmv,
    run_pronaf,
    run_salario_liquido,
    run_seguro_desemprego,
)
from direitos_br.models import (
    AbonoSalarialInput,
    AbonoSalarialResult,
    CheckupReport,
    EligibilityStatus,
    HouseholdProfile,
    InssProfile,
    InssSimulationResult,
    McmvInput,
    McmvResult,
    PersonProfile,
    ProgramResult,
    PronafProfile,
    PronafResult,
    SalarioLiquidoInput,
    SalarioLiquidoResult,
    SeguroDesempregoInput,
    SeguroDesempregoResult,
)
from direitos_br.params import StatutoryParams, list_parameter_versions, load_params

__all__ = [
    "AbonoSalarialInput",
    "AbonoSalarialResult",
    "CheckupReport",
    "EligibilityStatus",
    "HouseholdProfile",
    "InssProfile",
    "InssSimulationResult",
    "McmvInput",
    "McmvResult",
    "PersonProfile",
    "ProgramResult",
    "PronafProfile",
    "PronafResult",
    "SalarioLiquidoInput",
    "SalarioLiquidoResult",
    "SeguroDesempregoInput",
    "SeguroDesempregoResult",
    "StatutoryParams",
    "list_parameter_versions",
    "load_params",
    "run_abono_salarial",
    "run_checkup",
    "run_inss_retirement",
    "run_mcmv",
    "run_pronaf",
    "run_salario_liquido",
    "run_seguro_desemprego",
]

__version__ = "0.6.0"
