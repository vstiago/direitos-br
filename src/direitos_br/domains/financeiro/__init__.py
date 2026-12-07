"""Domínio determinístico `financeiro` (Pix MED, Rotativo, Consignado, Dívidas e SPC)."""

from direitos_br.domains.financeiro.engine import (
    run_negativacao_spc_serasa,
    run_pix_med_banco,
    run_rotativo_consignado,
    run_superendividamento,
)
from direitos_br.domains.financeiro.mcp_tools import (
    FINANCEIRO_DOMAIN_SPEC,
    FINANCEIRO_TOOL_NAMES,
    register_financeiro_tools,
)
from direitos_br.domains.financeiro.models import (
    FinanceiroStatus,
    JecRoutingInfo,
    NegativacaoInput,
    NegativacaoResult,
    PixMedBancoInput,
    PixMedBancoResult,
    RotativoConsignadoInput,
    RotativoConsignadoResult,
    SuperendividamentoInput,
    SuperendividamentoResult,
)
from direitos_br.domains.financeiro.params import (
    FinanceiroParams,
    list_financeiro_parameter_versions,
    load_financeiro_params,
)

__all__ = [
    "FINANCEIRO_DOMAIN_SPEC",
    "FINANCEIRO_TOOL_NAMES",
    "FinanceiroParams",
    "FinanceiroStatus",
    "JecRoutingInfo",
    "NegativacaoInput",
    "NegativacaoResult",
    "PixMedBancoInput",
    "PixMedBancoResult",
    "RotativoConsignadoInput",
    "RotativoConsignadoResult",
    "SuperendividamentoInput",
    "SuperendividamentoResult",
    "list_financeiro_parameter_versions",
    "load_financeiro_params",
    "register_financeiro_tools",
    "run_negativacao_spc_serasa",
    "run_pix_med_banco",
    "run_rotativo_consignado",
    "run_superendividamento",
]
