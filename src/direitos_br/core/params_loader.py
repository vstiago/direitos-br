"""Shim fino reexportando o carregador TOML versionado de ``ecobr_core.params``."""

from __future__ import annotations

from ecobr_core.params import (
    DomainParamsMeta,
    MetaLike,
    ParameterVersionSummary,
    load_toml_versions,
    select_params_for_date,
    summarize_versions,
)

__all__ = [
    "DomainParamsMeta",
    "MetaLike",
    "ParameterVersionSummary",
    "load_toml_versions",
    "select_params_for_date",
    "summarize_versions",
]
