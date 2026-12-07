"""Parâmetros normativos versionados do domínio `justica`."""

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


class GratuidadeAcessoParams(BaseModel):
    """Parâmetros de Gratuidade de Justiça (CPC 98-99), DPU (Res. CSDPU 240/25) e Juizados."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    salario_minimo: Decimal
    teto_rgps: Decimal
    dpu_renda_familiar_max_sm: Decimal
    dpu_renda_per_capita_max_sm: Decimal
    dpu_saude_renda_familiar_max_sm: Decimal
    dpu_saude_renda_per_capita_max_sm: Decimal
    dpu_idoso_beneficio_max_sm: Decimal
    dpu_prazo_doc_complementar_dias: int
    dpu_prazo_recurso_indeferimento_dias: int
    dpe_referencia_renda_familiar_sm: Decimal
    clt_gratuidade_teto_rgps_pct: Decimal
    cpc_suspensao_sucumbencia_anos: int
    jec_sem_advogado_sm: int
    jec_com_advogado_sm: int
    jef_teto_sm: int
    jefp_teto_sm: int
    legal_basis: str


class PensaoAlimenticiaParams(BaseModel):
    """Parâmetros legais e sumulares de Execução, Reajuste e Revisão de Pensão Alimentícia."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    salario_minimo: Decimal
    salario_minimo_anterior: Decimal
    prazo_pagamento_ou_justificativa_dias: int
    max_parcelas_anteriores_rito_prisao: int
    prisao_civil_min_meses: int
    prisao_civil_max_meses: int
    multa_rito_penhora_pct: Decimal
    honorarios_rito_penhora_pct: Decimal
    prazo_pagamento_rito_penhora_dias_uteis: int
    limite_desconto_folha_pct_ganhos_liquidos: Decimal
    prescricao_parcelas_vencidas_anos: int
    idade_maioridade_civil: int
    legal_basis: str


class JusticaParams(BaseModel):
    """Tabela normativa completa e versionada do domínio `justica`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    meta: DomainParamsMeta
    gratuidade_acesso: GratuidadeAcessoParams
    pensao_alimenticia: PensaoAlimenticiaParams


@lru_cache(maxsize=1)
def _load_all_justica_versions() -> tuple[JusticaParams, ...]:
    return load_toml_versions(
        "direitos_br.domains.justica.data",
        JusticaParams,
        get_effective_from=lambda item: item.meta.effective_from,
    )


def list_justica_parameter_versions() -> list[ParameterVersionSummary]:
    """Lista todas as versões normativas do domínio `justica` em ordem cronológica."""
    return summarize_versions(_load_all_justica_versions(), get_meta=lambda item: item.meta)


def load_justica_params(reference_date: date | None = None) -> JusticaParams:
    """Carrega os parâmetros do domínio `justica` vigentes na data informada."""
    return select_params_for_date(
        _load_all_justica_versions(),
        reference_date=reference_date,
        get_effective_from=lambda item: item.meta.effective_from,
    )


__all__ = [
    "GratuidadeAcessoParams",
    "JusticaParams",
    "PensaoAlimenticiaParams",
    "list_justica_parameter_versions",
    "load_justica_params",
]
