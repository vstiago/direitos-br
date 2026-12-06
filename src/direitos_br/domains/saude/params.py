"""Parâmetros normativos versionados do domínio `saude`."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from functools import lru_cache

from pydantic import BaseModel, ConfigDict

from direitos_br.core.params_loader import (
    DomainParamsMeta,
    ParameterVersionSummary,
    load_toml_versions,
    select_params_for_date,
    summarize_versions,
)


class FarmaciaPopularParams(BaseModel):
    """Parâmetros do Programa Farmácia Popular do Brasil e Dignidade Menstrual."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    versao_regulamento: str
    total_itens_gratuitos: int
    total_indicacoes: int
    validade_receita_geral_dias: int
    validade_receita_anticoncepcional_dias: int
    validade_receita_fralda_dias: int
    validade_autorizacao_dignidade_dias: int
    intervalo_dispensacao_medicamento_dias: int
    fralda_idade_minima: int
    fralda_max_unidades_dia: int
    fralda_intervalo_retirada_dias: int
    fralda_max_unidades_por_retirada: int
    dignidade_idade_min: int
    dignidade_idade_max: int
    dignidade_renda_per_capita_geral: Decimal
    dignidade_renda_per_capita_estudante_fracao_sm: Decimal
    dignidade_absorventes_por_ciclo_duplo: int
    dignidade_intervalo_renovacao_dias: int
    dignidade_dispensa_responsavel_menor_16: bool
    legal_basis: str
    indicacoes_exemplos: dict[str, str]


class RenameParams(BaseModel):
    """Parâmetros da RENAME, LME/PCDT e prazos CONITEC no SUS."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    edicao_rename: str
    portaria_rename: str
    lme_validade_protocolo_dias: int
    lme_vigencia_autorizacao_meses: int
    conitec_prazo_analise_dias: int
    conitec_prorrogacao_dias: int
    legal_basis: str


class FaltaSusParams(BaseModel):
    """Parâmetros de Ouvidoria SUS 136, Defensoria Pública, Juizados e Temas STF."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    ouvidoria_sus_telefone: str
    ouvidoria_prazo_resposta_dias: int
    ouvidoria_prorrogacao_dias: int
    stf_t1234_competencia_federal_sm_anual: int
    stf_t1234_ressarcimento_uniao_min_sm_anual: int
    stf_t1234_ressarcimento_geral_pct: int
    stf_t1234_ressarcimento_oncologico_pct: int
    juizado_fazenda_limite_sm: int
    juizado_federal_limite_sm: int
    defensoria_renda_referencia_sm: int
    oncologia_prazo_diagnostico_dias: int
    oncologia_prazo_inicio_tratamento_dias: int
    conitec_prazo_analise_dias: int
    conitec_prorrogacao_dias: int
    legal_basis: str


class SaudeParams(BaseModel):
    """Tabela normativa completa e versionada do domínio `saude`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    meta: DomainParamsMeta
    farmacia_popular: FarmaciaPopularParams
    rename: RenameParams
    falta_sus: FaltaSusParams


@lru_cache(maxsize=1)
def _load_all_saude_versions() -> tuple[SaudeParams, ...]:
    return load_toml_versions(
        "direitos_br.domains.saude.data",
        SaudeParams,
        get_effective_from=lambda item: item.meta.effective_from,
    )


def list_saude_parameter_versions() -> list[ParameterVersionSummary]:
    """Lista todas as versões normativas do domínio `saude` em ordem cronológica."""
    return summarize_versions(_load_all_saude_versions(), get_meta=lambda item: item.meta)


def load_saude_params(reference_date: date | None = None) -> SaudeParams:
    """Carrega os parâmetros do domínio `saude` vigentes na data informada."""
    return select_params_for_date(
        _load_all_saude_versions(),
        reference_date=reference_date,
        get_effective_from=lambda item: item.meta.effective_from,
    )


__all__ = [
    "FaltaSusParams",
    "FarmaciaPopularParams",
    "RenameParams",
    "SaudeParams",
    "_load_all_saude_versions",
    "list_saude_parameter_versions",
    "load_saude_params",
]
