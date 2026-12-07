"""Registro central dos domínios determinísticos expostos pelo direitos-br."""

from __future__ import annotations

from direitos_br.core.registry import DomainRegistry
from direitos_br.domains.consumidor import CONSUMIDOR_DOMAIN_SPEC
from direitos_br.domains.financeiro import FINANCEIRO_DOMAIN_SPEC
from direitos_br.domains.justica import JUSTICA_DOMAIN_SPEC
from direitos_br.domains.saude import SAUDE_DOMAIN_SPEC
from direitos_br.domains.social import SOCIAL_DOMAIN_SPEC, TRABALHO_DOMAIN_SPEC
from direitos_br.domains.tributario import TRIBUTARIO_DOMAIN_SPEC

DOMAIN_REGISTRY = DomainRegistry()
DOMAIN_REGISTRY.register(SOCIAL_DOMAIN_SPEC)
DOMAIN_REGISTRY.register(TRABALHO_DOMAIN_SPEC)
DOMAIN_REGISTRY.register(CONSUMIDOR_DOMAIN_SPEC)
DOMAIN_REGISTRY.register(SAUDE_DOMAIN_SPEC)
DOMAIN_REGISTRY.register(FINANCEIRO_DOMAIN_SPEC)
DOMAIN_REGISTRY.register(TRIBUTARIO_DOMAIN_SPEC)
DOMAIN_REGISTRY.register(JUSTICA_DOMAIN_SPEC)


def get_domain_registry() -> DomainRegistry:
    """Retorna o registro global de domínios habilitados."""
    return DOMAIN_REGISTRY


__all__ = [
    "DOMAIN_REGISTRY",
    "get_domain_registry",
]
