"""Carregador determinístico de tabelas normativas versionadas por data."""

from __future__ import annotations

import tomllib
from datetime import date
from decimal import Decimal
from functools import lru_cache
from importlib.resources import files

from pydantic import BaseModel, ConfigDict


class ParamsMeta(BaseModel):
    """Metadados da versão de parâmetros legais."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    version: str
    effective_from: date
    description: str
    legal_sources: list[str]


class SalarioMinimoParams(BaseModel):
    """Valores e frações oficiais do salário mínimo nacional."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    valor: Decimal
    um_quarto: Decimal
    meio: Decimal
    dois: Decimal
    tres: Decimal
    legal_basis: str


class BolsaFamiliaParams(BaseModel):
    """Parâmetros vigentes do Programa Bolsa Família e Regra de Proteção."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    limite_entrada_per_capita: Decimal
    brc_por_pessoa: Decimal
    piso_familiar: Decimal
    bpi_menor_7_anos: Decimal
    bvf_7_a_17_gestante_nutriz: Decimal
    regra_protecao_atual_limite_per_capita: Decimal
    regra_protecao_atual_meses: int
    regra_protecao_legada_limite_per_capita: Decimal
    regra_protecao_legada_meses: int
    regra_protecao_percentual: Decimal
    retorno_garantido_meses: int
    cadunico_max_meses_atualizacao: int
    legal_basis: str


class BpcLoasParams(BaseModel):
    """Parâmetros do BPC/LOAS e Auxílio-Inclusão."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    valor_mensal: Decimal
    parcelas_anuais: int
    limite_per_capita_administrativo: Decimal
    idade_minima_idoso: int
    auxilio_inclusao_valor: Decimal
    auxilio_inclusao_limite_remuneracao: Decimal
    cadunico_max_meses_atualizacao: int
    legal_basis: str


class TarifaSocialEnergiaParams(BaseModel):
    """Parâmetros da Tarifa Social de Energia Elétrica e Desconto Social."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    tsee_faixa_gratuita_kwh: int
    tsee_limite_per_capita_cadunico: Decimal
    tsee_limite_renda_familiar_aparelho_medico: Decimal
    desconto_social_faixa_cde_kwh: int
    desconto_social_limite_per_capita_min_exclusivo: Decimal
    desconto_social_limite_per_capita_max: Decimal
    cadunico_max_meses_atualizacao: int
    legal_basis: str


class TarifaSocialAguaParams(BaseModel):
    """Parâmetros da Tarifa Social de Água e Esgoto."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    desconto_percentual: Decimal
    faixa_consumo_m3: int
    limite_per_capita_cadunico: Decimal
    cadunico_max_meses_atualizacao: int
    legal_basis: str


class GasDoPovoParams(BaseModel):
    """Parâmetros do Programa Gás do Povo."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    limite_per_capita_cadunico: Decimal
    cadunico_max_meses_atualizacao: int
    minimo_membros_familia: int
    recargas_ano_2_a_3_membros: int
    recargas_ano_4_ou_mais_membros: int
    legal_basis: str


class PeDeMeiaParams(BaseModel):
    """Parâmetros do Programa Pé-de-Meia (Regular e EJA)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    limite_per_capita_cadunico: Decimal
    regular_idade_min: int
    regular_idade_max: int
    regular_matricula: Decimal
    regular_frequencia_parcela: Decimal
    regular_frequencia_parcelas_ano: int
    regular_conclusao: Decimal
    regular_enem: Decimal
    eja_idade_min: int
    eja_idade_max: int
    eja_matricula: Decimal
    eja_frequencia_parcela: Decimal
    eja_frequencia_parcelas_semestre: int
    eja_conclusao: Decimal
    eja_enem: Decimal
    legal_basis: str


class ExtrasParams(BaseModel):
    """Parâmetros dos demais programas sociais federais cobertos."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    farmacia_popular_itens_gratuitos: int
    farmacia_popular_fralda_idade_min: int
    dignidade_menstrual_idade_min: int
    dignidade_menstrual_idade_max: int
    dignidade_menstrual_limite_per_capita_geral: Decimal
    dignidade_menstrual_limite_per_capita_estudante: Decimal
    id_jovem_idade_min: int
    id_jovem_idade_max: int
    id_jovem_limite_renda_familiar_total: Decimal
    carteira_idoso_idade_min: int
    carteira_idoso_limite_renda_individual: Decimal
    isencao_concursos_limite_per_capita: Decimal
    legal_basis_farmacia_popular: str
    legal_basis_id_jovem: str
    legal_basis_carteira_idoso: str
    legal_basis_isencao_concursos: str


class StatutoryParams(BaseModel):
    """Conjunto completo e versionado de parâmetros legais federais."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    meta: ParamsMeta
    salario_minimo: SalarioMinimoParams
    bolsa_familia: BolsaFamiliaParams
    bpc_loas: BpcLoasParams
    tarifa_social_energia: TarifaSocialEnergiaParams
    tarifa_social_agua: TarifaSocialAguaParams
    gas_do_povo: GasDoPovoParams
    pe_de_meia: PeDeMeiaParams
    extras: ExtrasParams


class ParameterVersionSummary(BaseModel):
    """Resumo de uma versão de parâmetros disponível no pacote."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    version: str
    effective_from: date
    description: str


@lru_cache(maxsize=1)
def _load_all_versions() -> tuple[StatutoryParams, ...]:
    data_dir = files("direitos_br.data")
    loaded: list[StatutoryParams] = []
    for entry in data_dir.iterdir():
        if entry.name.endswith(".toml"):
            raw_bytes = entry.read_bytes()
            parsed = tomllib.loads(raw_bytes.decode("utf-8"))
            loaded.append(StatutoryParams.model_validate(parsed))
    loaded.sort(key=lambda item: item.meta.effective_from)
    if not loaded:
        raise RuntimeError("Nenhuma tabela de parâmetros (.toml) encontrada em direitos_br.data.")
    return tuple(loaded)


def list_parameter_versions() -> list[ParameterVersionSummary]:
    """Lista todas as versões de parâmetros ordenadas cronologicamente."""
    return [
        ParameterVersionSummary(
            version=item.meta.version,
            effective_from=item.meta.effective_from,
            description=item.meta.description,
        )
        for item in _load_all_versions()
    ]


def load_params(reference_date: date | None = None) -> StatutoryParams:
    """Carrega a tabela de parâmetros vigente na data de referência informada."""
    ref_date = reference_date if reference_date is not None else date.today()
    versions = _load_all_versions()
    applicable = [item for item in versions if item.meta.effective_from <= ref_date]
    if not applicable:
        earliest = versions[0].meta.effective_from.isoformat()
        raise ValueError(
            f"Data de referência {ref_date.isoformat()} é anterior à primeira tabela "
            f"vigente disponível ({earliest})."
        )
    return applicable[-1]
