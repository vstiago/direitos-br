"""Domínio determinístico `saude` (Farmácia Popular, RENAME e Falta no SUS)."""

from direitos_br.domains.saude.engine import (
    run_falta_sus,
    run_farmacia_popular,
    run_rename_componente,
)
from direitos_br.domains.saude.mcp_tools import (
    SAUDE_DOMAIN_SPEC,
    SAUDE_TOOL_NAMES,
    register_saude_tools,
)
from direitos_br.domains.saude.models import (
    CompetenciaJudicialInfo,
    FaltaSusInput,
    FaltaSusResult,
    FarmaciaPopularInput,
    FarmaciaPopularResult,
    RenameInput,
    RenameResult,
    SaudeStatus,
)
from direitos_br.domains.saude.params import (
    SaudeParams,
    list_saude_parameter_versions,
    load_saude_params,
)

__all__ = [
    "SAUDE_DOMAIN_SPEC",
    "SAUDE_TOOL_NAMES",
    "CompetenciaJudicialInfo",
    "FaltaSusInput",
    "FaltaSusResult",
    "FarmaciaPopularInput",
    "FarmaciaPopularResult",
    "RenameInput",
    "RenameResult",
    "SaudeParams",
    "SaudeStatus",
    "list_saude_parameter_versions",
    "load_saude_params",
    "register_saude_tools",
    "run_falta_sus",
    "run_farmacia_popular",
    "run_rename_componente",
]
