"""Domínio determinístico `tributario` (IR Doença Grave, IRPF Anual e Cashback CBS/IBS)."""

from direitos_br.domains.tributario.engine import (
    run_cashback_reforma,
    run_ir_doenca_grave,
    run_irpf_anual,
)
from direitos_br.domains.tributario.mcp_tools import (
    TRIBUTARIO_DOMAIN_SPEC,
    TRIBUTARIO_TOOL_NAMES,
    register_tributario_tools,
)
from direitos_br.domains.tributario.models import (
    CashbackReformaInput,
    CashbackReformaResult,
    CondicaoMedicaIr,
    IrDoencaGraveInput,
    IrDoencaGraveResult,
    IrpfAnualInput,
    IrpfAnualResult,
    TipoRendimentoIr,
    TributarioStatus,
)
from direitos_br.domains.tributario.params import (
    CashbackReformaParams,
    IrDoencaGraveParams,
    IrpfAnualParams,
    TributarioParams,
    list_tributario_parameter_versions,
    load_tributario_params,
)

__all__ = [
    "TRIBUTARIO_DOMAIN_SPEC",
    "TRIBUTARIO_TOOL_NAMES",
    "CashbackReformaInput",
    "CashbackReformaParams",
    "CashbackReformaResult",
    "CondicaoMedicaIr",
    "IrDoencaGraveInput",
    "IrDoencaGraveParams",
    "IrDoencaGraveResult",
    "IrpfAnualInput",
    "IrpfAnualParams",
    "IrpfAnualResult",
    "TipoRendimentoIr",
    "TributarioParams",
    "TributarioStatus",
    "list_tributario_parameter_versions",
    "load_tributario_params",
    "register_tributario_tools",
    "run_cashback_reforma",
    "run_ir_doenca_grave",
    "run_irpf_anual",
]
