"""Domínio determinístico `consumidor` (CDC, ANAC, ANEEL, ANATEL e ANS)."""

from direitos_br.domains.consumidor.engine import (
    run_anac_voo,
    run_anatel_telecom,
    run_aneel_energia,
    run_ans_plano_saude,
    run_cdc,
)
from direitos_br.domains.consumidor.mcp_tools import (
    CONSUMIDOR_DOMAIN_SPEC,
    CONSUMIDOR_TOOL_NAMES,
    register_consumidor_tools,
)
from direitos_br.domains.consumidor.models import (
    AnacVooInput,
    AnacVooResult,
    AnatelTelecomInput,
    AnatelTelecomResult,
    AneelEnergiaInput,
    AneelEnergiaResult,
    AnsPlanoSaudeInput,
    AnsPlanoSaudeResult,
    CdcInput,
    CdcResult,
    ConsumidorStatus,
    JecRoutingInfo,
    ProdistCompensacaoInput,
    ProdistCompensacaoResult,
    ProdistEventoInput,
)
from direitos_br.domains.consumidor.params import (
    AneelProdistParams,
    ConsumidorParams,
    list_consumidor_parameter_versions,
    load_consumidor_params,
)

__all__ = [
    "CONSUMIDOR_DOMAIN_SPEC",
    "CONSUMIDOR_TOOL_NAMES",
    "AnacVooInput",
    "AnacVooResult",
    "AnatelTelecomInput",
    "AnatelTelecomResult",
    "AneelEnergiaInput",
    "AneelEnergiaResult",
    "AneelProdistParams",
    "AnsPlanoSaudeInput",
    "AnsPlanoSaudeResult",
    "CdcInput",
    "CdcResult",
    "ConsumidorParams",
    "ConsumidorStatus",
    "JecRoutingInfo",
    "ProdistCompensacaoInput",
    "ProdistCompensacaoResult",
    "ProdistEventoInput",
    "list_consumidor_parameter_versions",
    "load_consumidor_params",
    "register_consumidor_tools",
    "run_anac_voo",
    "run_anatel_telecom",
    "run_aneel_energia",
    "run_ans_plano_saude",
    "run_cdc",
]
