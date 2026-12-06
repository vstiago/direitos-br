"""Carregador genérico de tabelas TOML versionadas por data de vigência."""

from __future__ import annotations

import tomllib
from collections.abc import Callable, Sequence
from datetime import date
from importlib.resources import files
from typing import Protocol

from pydantic import BaseModel, ConfigDict


class DomainParamsMeta(BaseModel):
    """Metadados padrão de uma tabela normativa versionada de domínio."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    version: str
    effective_from: date
    provisional: bool = False
    description: str
    legal_sources: list[str] = []


class ParameterVersionSummary(BaseModel):
    """Resumo de uma versão de parâmetros disponível no pacote."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    version: str
    effective_from: date
    provisional: bool = False
    description: str


class MetaLike(Protocol):
    """Protocolo estrutural para leitura de metadados de versão normativa."""

    @property
    def version(self) -> str: ...

    @property
    def effective_from(self) -> date: ...

    @property
    def provisional(self) -> bool: ...

    @property
    def description(self) -> str: ...


def load_toml_versions[ParamsT: BaseModel](
    package: str,
    model_cls: type[ParamsT],
    *,
    get_effective_from: Callable[[ParamsT], date],
) -> tuple[ParamsT, ...]:
    """Carrega e valida todos os arquivos .toml de um pacote, ordenados por vigência."""
    data_dir = files(package)
    loaded: list[ParamsT] = []
    for entry in data_dir.iterdir():
        if entry.name.endswith(".toml"):
            raw_bytes = entry.read_bytes()
            parsed = tomllib.loads(raw_bytes.decode("utf-8"))
            loaded.append(model_cls.model_validate(parsed))
    loaded.sort(key=get_effective_from)
    if not loaded:
        raise RuntimeError(f"Nenhuma tabela de parâmetros (.toml) encontrada em {package}.")
    return tuple(loaded)


def select_params_for_date[ParamsT](
    versions: Sequence[ParamsT],
    reference_date: date | None = None,
    *,
    get_effective_from: Callable[[ParamsT], date],
) -> ParamsT:
    """Seleciona a tabela normativa vigente na data de referência informada."""
    if not versions:
        raise RuntimeError("Lista de versões de parâmetros vazia.")
    ref_date = reference_date if reference_date is not None else date.today()
    applicable = [item for item in versions if get_effective_from(item) <= ref_date]
    if not applicable:
        earliest = get_effective_from(versions[0]).isoformat()
        raise ValueError(
            f"Data de referência {ref_date.isoformat()} é anterior à primeira tabela "
            f"vigente disponível ({earliest})."
        )
    return applicable[-1]


def summarize_versions[ParamsT](
    versions: Sequence[ParamsT],
    *,
    get_meta: Callable[[ParamsT], MetaLike],
) -> list[ParameterVersionSummary]:
    """Gera resumos cronológicos das versões normativas carregadas."""
    summaries: list[ParameterVersionSummary] = []
    for item in versions:
        meta = get_meta(item)
        summaries.append(
            ParameterVersionSummary(
                version=meta.version,
                effective_from=meta.effective_from,
                provisional=meta.provisional,
                description=meta.description,
            )
        )
    return summaries


__all__ = [
    "DomainParamsMeta",
    "MetaLike",
    "ParameterVersionSummary",
    "load_toml_versions",
    "select_params_for_date",
    "summarize_versions",
]
