"""Registro de domínios e resolução de escopo para servidor MCP e API HTTP."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from mcp.server import MCPServer


@dataclass(frozen=True)
class DomainSpec:
    """Metadados e registrador MCP de um domínio de direitos."""

    name: str
    title: str
    description: str
    tool_names: tuple[str, ...]
    register_mcp: Callable[[MCPServer], int]


def parse_domains_spec(
    domains: Sequence[str] | str | None,
    *,
    available: Sequence[str],
) -> tuple[str, ...]:
    """Normaliza uma especificação de domínios, usando 'all' por padrão quando omitida."""
    ordered_available = tuple(available)
    if not ordered_available:
        raise ValueError("Nenhum domínio registrado para seleção.")

    if domains is None:
        return ordered_available

    raw_tokens: list[str] = []
    if isinstance(domains, str):
        for chunk in domains.split(","):
            token = chunk.strip().lower()
            if token:
                raw_tokens.append(token)
    else:
        for item in domains:
            for chunk in str(item).split(","):
                token = chunk.strip().lower()
                if token:
                    raw_tokens.append(token)

    if not raw_tokens:
        return ordered_available

    if "all" in raw_tokens or "*" in raw_tokens:
        invalid_with_all = [
            tok for tok in raw_tokens if tok not in {"all", "*"} and tok not in ordered_available
        ]
        if invalid_with_all:
            raise ValueError(
                f"Domínio(s) inválido(s): {', '.join(invalid_with_all)}. "
                f"Domínios disponíveis: all, {', '.join(ordered_available)}."
            )
        return ordered_available

    selected_set = set(raw_tokens)
    invalid = [tok for tok in raw_tokens if tok not in ordered_available]
    if invalid:
        dedup_invalid = list(dict.fromkeys(invalid))
        raise ValueError(
            f"Domínio(s) inválido(s): {', '.join(dedup_invalid)}. "
            f"Domínios disponíveis: all, {', '.join(ordered_available)}."
        )

    return tuple(name for name in ordered_available if name in selected_set)


class DomainRegistry:
    """Registro central de domínios disponíveis no servidor MCP."""

    def __init__(self) -> None:
        self._specs: dict[str, DomainSpec] = {}

    def register(self, spec: DomainSpec) -> None:
        normalized = spec.name.strip().lower()
        if not normalized or normalized != spec.name:
            raise ValueError(f"Nome de domínio deve ser minúsculo e sem espaços: '{spec.name}'.")
        if normalized in {"all", "*"}:
            raise ValueError(f"Nome de domínio reservado: '{spec.name}'.")
        if normalized in self._specs:
            raise ValueError(f"Domínio já registrado: '{spec.name}'.")
        self._specs[normalized] = spec

    def names(self) -> tuple[str, ...]:
        return tuple(self._specs.keys())

    def specs(self) -> tuple[DomainSpec, ...]:
        return tuple(self._specs.values())

    def get(self, name: str) -> DomainSpec:
        normalized = name.strip().lower()
        if normalized not in self._specs:
            available = ", ".join(self._specs.keys())
            raise KeyError(f"Domínio desconhecido: '{name}'. Disponíveis: {available}.")
        return self._specs[normalized]

    def resolve(self, domains: Sequence[str] | str | None = None) -> tuple[str, ...]:
        return parse_domains_spec(domains, available=self.names())


__all__ = [
    "DomainRegistry",
    "DomainSpec",
    "parse_domains_spec",
]
