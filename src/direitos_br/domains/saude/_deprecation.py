"""Aviso centralizado de descontinuação (janela de 1 minor release) do domínio ``saude``."""

from __future__ import annotations

import warnings

SAUDE_BR_WEB_URL = "https://vstiago.github.io/saude-br/"
SAUDE_BR_PYPI_CMD = "uvx saude-br mcp"

SAUDE_DEPRECATION_SHORT_NOTE = (
    f"[Descontinuado: use saude-br / {SAUDE_BR_PYPI_CMD} — {SAUDE_BR_WEB_URL}; "
    "remoção prevista após 1 ciclo de minor release]"
)

SAUDE_DEPRECATION_MESSAGE = (
    "O domínio `direitos_br.domains.saude` está descontinuado e será removido após "
    f"1 ciclo de minor release. Migre para o pacote dedicado `saude-br` "
    f"({SAUDE_BR_PYPI_CMD} | {SAUDE_BR_WEB_URL})."
)


def warn_saude_domain_deprecated(symbol: str, *, stacklevel: int = 3) -> None:
    """Emite ``DeprecationWarning`` mantendo o contrato atual intacto."""
    warnings.warn(
        f"`{symbol}`: {SAUDE_DEPRECATION_MESSAGE}",
        DeprecationWarning,
        stacklevel=stacklevel,
    )


__all__ = [
    "SAUDE_BR_PYPI_CMD",
    "SAUDE_BR_WEB_URL",
    "SAUDE_DEPRECATION_MESSAGE",
    "SAUDE_DEPRECATION_SHORT_NOTE",
    "warn_saude_domain_deprecated",
]
