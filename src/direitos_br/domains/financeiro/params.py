"""Parâmetros normativos versionados do domínio `financeiro`."""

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
from direitos_br.domains.consumidor.params import JecParams


class PixMedParams(BaseModel):
    """Parâmetros do Pix MED (Res. BCB nº 103/493, IN 766/2026) e Pacote Essencial (CMN 3.919)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    prazo_vitima_dias: int
    prazo_contestacao_recebedor_dias: int
    bloqueio_cautelar_horas: int
    analise_psp_dias: int
    devolucao_apos_analise_horas: int
    rastreamento_multicamadas_ativo: bool
    prazo_judicial_cdc_anos: int
    servicos_essenciais_saques_mes: int
    servicos_essenciais_extratos_mes: int
    servicos_essenciais_transferencias_mes: int
    servicos_essenciais_folhas_cheque_mes: int
    legal_basis: str


class RotativoConsignadoParams(BaseModel):
    """Parâmetros do teto do rotativo (Lei 14.690/2023) e margens consignáveis INSS/BPC/CLT."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    rotativo_teto_encargos_pct: Decimal
    inss_margem_emprestimo_pct: Decimal
    inss_margem_cartao_credito_pct: Decimal
    inss_margem_cartao_beneficio_pct: Decimal
    inss_margem_total_pct: Decimal
    inss_teto_juros_emprestimo_am: Decimal
    inss_teto_juros_cartao_am: Decimal
    inss_bloqueio_inicial_dias: int
    bpc_margem_emprestimo_pct: Decimal
    bpc_margem_cartao_pct: Decimal
    bpc_margem_total_pct: Decimal
    clt_margem_emprestimo_pct: Decimal
    clt_margem_cartao_pct: Decimal
    clt_margem_total_pct: Decimal
    clt_garantia_fgts_max_pct: Decimal
    clt_garantia_multa_fgts_pct: Decimal
    legal_basis: str


class SuperendividamentoParams(BaseModel):
    """Parâmetros da Lei do Superendividamento (Lei 14.181/2021) e mínimo existencial."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    minimo_existencial_decreto: Decimal
    prazo_max_plano_anos: int
    carencia_primeira_parcela_max_dias: int
    intervalo_nova_repactuacao_anos: int
    comprometimento_alerta_pct: Decimal
    legal_basis: str


class NegativacaoParams(BaseModel):
    """Parâmetros legais e sumulares de inscrição/baixa em cadastros restritivos (SPC/Serasa)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    prazo_max_cadastro_anos: int
    prazo_max_cadastro_dias: int
    prazo_baixa_pos_pagamento_dias_uteis: int
    notificacao_previa_obrigatoria: bool
    legal_basis: str


class JurosBancariosParams(BaseModel):
    """Parâmetros normativos de auditoria de juros bancários (Tema 27 STJ, CMN 4.765/3.517)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    cheque_especial_teto_am: Decimal
    cheque_especial_teto_aa: Decimal
    cheque_especial_teto_vigencia: date
    faixa_discrepancia_relevante_mult: Decimal
    faixa_discrepancia_substancial_mult: Decimal
    tolerancia_parcela_divergencia_pct: Decimal
    iof_aliquota_fixa_pct: Decimal
    iof_aliquota_diaria_pct: Decimal
    iof_max_dias: int
    legal_basis: str


class FinanceiroParams(BaseModel):
    """Tabela normativa completa e versionada do domínio `financeiro`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    meta: DomainParamsMeta
    jec: JecParams
    pix_med: PixMedParams
    rotativo_consignado: RotativoConsignadoParams
    superendividamento: SuperendividamentoParams
    negativacao: NegativacaoParams
    juros_bancarios: JurosBancariosParams


@lru_cache(maxsize=1)
def _load_all_financeiro_versions() -> tuple[FinanceiroParams, ...]:
    return load_toml_versions(
        "direitos_br.domains.financeiro.data",
        FinanceiroParams,
        get_effective_from=lambda item: item.meta.effective_from,
    )


def list_financeiro_parameter_versions() -> list[ParameterVersionSummary]:
    """Lista todas as versões normativas do domínio `financeiro` em ordem cronológica."""
    return summarize_versions(_load_all_financeiro_versions(), get_meta=lambda item: item.meta)


def load_financeiro_params(reference_date: date | None = None) -> FinanceiroParams:
    """Carrega os parâmetros do domínio `financeiro` vigentes na data informada."""
    return select_params_for_date(
        _load_all_financeiro_versions(),
        reference_date=reference_date,
        get_effective_from=lambda item: item.meta.effective_from,
    )


__all__ = [
    "FinanceiroParams",
    "JurosBancariosParams",
    "NegativacaoParams",
    "PixMedParams",
    "RotativoConsignadoParams",
    "SuperendividamentoParams",
    "list_financeiro_parameter_versions",
    "load_financeiro_params",
]
