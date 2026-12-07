"""Parâmetros normativos versionados do domínio `tributario`."""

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


class IrDoencaGraveParams(BaseModel):
    """Parâmetros de isenção de IRPF por moléstia grave (Lei nº 7.713/1988, art. 6º, XIV)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    prazo_restituicao_anos: int
    prazo_restituicao_meses: int
    jef_teto_sm: int
    salario_minimo: Decimal
    doencas_rol_taxativo: list[str]
    legal_basis: str


class IrpfAnualParams(BaseModel):
    """Parâmetros da Declaração de Ajuste Anual IRPF (Lei nº 9.250/1995 e Lei nº 15.270/2025)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    ano_calendario_padrao: int
    faixa_1_limite: Decimal
    faixa_1_aliquota: Decimal
    faixa_1_deducao: Decimal
    faixa_2_limite: Decimal
    faixa_2_aliquota: Decimal
    faixa_2_deducao: Decimal
    faixa_3_limite: Decimal
    faixa_3_aliquota: Decimal
    faixa_3_deducao: Decimal
    faixa_4_limite: Decimal
    faixa_4_aliquota: Decimal
    faixa_4_deducao: Decimal
    faixa_5_aliquota: Decimal
    faixa_5_deducao: Decimal
    desconto_simplificado_pct: Decimal
    desconto_simplificado_limite: Decimal
    deducao_dependente_anual: Decimal
    limite_educacao_anual_por_pessoa: Decimal
    limite_pgbl_pct_rendimentos: Decimal
    parcela_isenta_65_anos_mensal: Decimal
    parcela_isenta_65_anos_anual: Decimal
    reducao_anual_isencao_limite: Decimal
    reducao_anual_isencao_teto: Decimal
    reducao_anual_gradual_limite: Decimal
    reducao_anual_gradual_constante: Decimal
    reducao_anual_gradual_fator: Decimal
    altas_rendas_piso_anual: Decimal
    altas_rendas_teto_anual: Decimal
    altas_rendas_aliquota_max_pct: Decimal
    legal_basis: str


class CashbackReformaParams(BaseModel):
    """Parâmetros do Cashback personalizado da Reforma Tributária (LC nº 214/2025)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    salario_minimo: Decimal
    limite_renda_per_capita_sm: Decimal
    cbs_essenciais_devolucao_pct: Decimal
    ibs_essenciais_devolucao_pct: Decimal
    cbs_geral_devolucao_pct: Decimal
    ibs_geral_devolucao_pct: Decimal
    aliquota_ref_cbs_estimada_pct: Decimal
    aliquota_ref_ibs_estimada_pct: Decimal
    cashback_cbs_ativo: bool
    cashback_ibs_ativo: bool
    ano_inicio_cbs: int
    ano_inicio_ibs: int
    dia_pagamento_mes_seguinte: int
    prazo_utilizacao_meses: int
    legal_basis: str


class TributarioParams(BaseModel):
    """Tabela normativa completa e versionada do domínio `tributario`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    meta: DomainParamsMeta
    ir_doenca_grave: IrDoencaGraveParams
    irpf_anual: IrpfAnualParams
    cashback_reforma: CashbackReformaParams


@lru_cache(maxsize=1)
def _load_all_tributario_versions() -> tuple[TributarioParams, ...]:
    return load_toml_versions(
        "direitos_br.domains.tributario.data",
        TributarioParams,
        get_effective_from=lambda item: item.meta.effective_from,
    )


def list_tributario_parameter_versions() -> list[ParameterVersionSummary]:
    """Lista todas as versões normativas do domínio `tributario` em ordem cronológica."""
    return summarize_versions(_load_all_tributario_versions(), get_meta=lambda item: item.meta)


def load_tributario_params(reference_date: date | None = None) -> TributarioParams:
    """Carrega os parâmetros do domínio `tributario` vigentes na data informada."""
    return select_params_for_date(
        _load_all_tributario_versions(),
        reference_date=reference_date,
        get_effective_from=lambda item: item.meta.effective_from,
    )


__all__ = [
    "CashbackReformaParams",
    "IrDoencaGraveParams",
    "IrpfAnualParams",
    "TributarioParams",
    "list_tributario_parameter_versions",
    "load_tributario_params",
]
