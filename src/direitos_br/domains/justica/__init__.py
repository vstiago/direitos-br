"""Domínio determinístico `justica` (Gratuidade de Justiça, DPU/DPE, Juizados e Pensão)."""

from direitos_br.domains.justica.engine import (
    run_gratuidade_acesso,
    run_pensao_alimenticia,
)
from direitos_br.domains.justica.mcp_tools import (
    JUSTICA_DOMAIN_SPEC,
    JUSTICA_TOOL_NAMES,
    register_justica_tools,
)
from direitos_br.domains.justica.models import (
    CenarioPensao,
    GratuidadeAcessoInput,
    GratuidadeAcessoResult,
    JusticaStatus,
    PensaoAlimenticiaInput,
    PensaoAlimenticiaResult,
    TipoCausaJustica,
)
from direitos_br.domains.justica.params import (
    GratuidadeAcessoParams,
    JusticaParams,
    PensaoAlimenticiaParams,
    list_justica_parameter_versions,
    load_justica_params,
)

__all__ = [
    "JUSTICA_DOMAIN_SPEC",
    "JUSTICA_TOOL_NAMES",
    "CenarioPensao",
    "GratuidadeAcessoInput",
    "GratuidadeAcessoParams",
    "GratuidadeAcessoResult",
    "JusticaParams",
    "JusticaStatus",
    "PensaoAlimenticiaInput",
    "PensaoAlimenticiaParams",
    "PensaoAlimenticiaResult",
    "TipoCausaJustica",
    "list_justica_parameter_versions",
    "load_justica_params",
    "register_justica_tools",
    "run_gratuidade_acesso",
    "run_pensao_alimenticia",
]
