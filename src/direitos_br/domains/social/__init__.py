"""Wrapper de domínio `social` e `trabalho` preservando 100% de retrocompatibilidade."""

from __future__ import annotations

from direitos_br.core.registry import DomainSpec
from direitos_br.domains.social.mcp_tools import (
    READ_ONLY_ANNOTATIONS,
    SOCIAL_TOOL_NAMES,
    TRABALHO_TOOL_NAMES,
    register_shared_params_resource,
    register_social_tools,
    register_trabalho_tools,
)

SOCIAL_DOMAIN_SPEC = DomainSpec(
    name="social",
    title="Assistência Social, Moradia, Educação, Campo, Crédito, PcD, ANTT & Cidadania",
    description=(
        "Bolsa Família, BPC/LOAS, tarifas sociais, Gás do Povo, Pé-de-Meia, Farmácia Popular, "
        "MCMV, Reforma Casa Brasil, Inquilinato, Distrato Imobiliário, ProUni/FIES, PRONAF, PAA, "
        "Acredita, Move Brasil, PcD, CNH Social, Seguro-Defeso, Ônibus ANTT, Trânsito CTB e "
        "Prioridades/Meia-Entrada."
    ),
    tool_names=SOCIAL_TOOL_NAMES,
    register_mcp=register_social_tools,
)

TRABALHO_DOMAIN_SPEC = DomainSpec(
    name="trabalho",
    title="Trabalho CLT, Doméstico DAE, FGTS, IRPF, MEI & Previdência INSS",
    description=(
        "Seguro-Desemprego, Abono Salarial PIS/PASEP, INSS (aposentadoria, incapacidade, "
        "maternidade e pensão), Salário Líquido/IRRF 2026, Empregado Doméstico (DAE), Adicionais "
        "e Estabilidades CLT, Rescisão CLT, Férias, 13º, MEI, Comparador CLT vs PJ e FGTS."
    ),
    tool_names=TRABALHO_TOOL_NAMES,
    register_mcp=register_trabalho_tools,
)

__all__ = [
    "READ_ONLY_ANNOTATIONS",
    "SOCIAL_DOMAIN_SPEC",
    "SOCIAL_TOOL_NAMES",
    "TRABALHO_DOMAIN_SPEC",
    "TRABALHO_TOOL_NAMES",
    "register_shared_params_resource",
    "register_social_tools",
    "register_trabalho_tools",
]
