"""Domínio determinístico `financeiro` (Pix MED, Rotativo, Consignado, Dívidas e SPC)."""

from direitos_br.domains.financeiro.engine import (
    run_consultar_instituicao_bcb_rdr,
    run_juros_bancarios,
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
    ConsultarInstituicaoBcbRdrInput,
    ConsultarInstituicaoBcbRdrResult,
    EnquadramentoTema27,
    FinanceiroStatus,
    InstituicaoBcbRdrItem,
    JecRoutingInfo,
    JurosBancariosInput,
    JurosBancariosResult,
    ModalidadeCreditoPf,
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
    JurosBancariosParams,
    list_financeiro_parameter_versions,
    load_financeiro_params,
)
from direitos_br.domains.financeiro.rules.bcb_rdr import (
    AVISO_NAO_COMERCIAL_BCB_RDR,
    ORIENTACAO_CANAIS_BCB_RDR,
)

__all__ = [
    "AVISO_NAO_COMERCIAL_BCB_RDR",
    "FINANCEIRO_DOMAIN_SPEC",
    "FINANCEIRO_TOOL_NAMES",
    "ORIENTACAO_CANAIS_BCB_RDR",
    "ConsultarInstituicaoBcbRdrInput",
    "ConsultarInstituicaoBcbRdrResult",
    "EnquadramentoTema27",
    "FinanceiroParams",
    "FinanceiroStatus",
    "InstituicaoBcbRdrItem",
    "JecRoutingInfo",
    "JurosBancariosInput",
    "JurosBancariosParams",
    "JurosBancariosResult",
    "ModalidadeCreditoPf",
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
    "run_consultar_instituicao_bcb_rdr",
    "run_juros_bancarios",
    "run_negativacao_spc_serasa",
    "run_pix_med_banco",
    "run_rotativo_consignado",
    "run_superendividamento",
]
