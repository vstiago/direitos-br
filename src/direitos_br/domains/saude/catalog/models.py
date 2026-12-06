"""Modelos Pydantic v2 Zero-PII para o catálogo opcional ANVISA + CNES (`[saude-dados]`)."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from direitos_br.core.citations import AVISO_LEGAL_SAUDE, LegalCitation
from direitos_br.core.zero_pii import StrictZeroPIIModel

VALID_UFS: frozenset[str] = frozenset(
    {
        "AC",
        "AL",
        "AP",
        "AM",
        "BA",
        "CE",
        "DF",
        "ES",
        "GO",
        "MA",
        "MT",
        "MS",
        "MG",
        "PA",
        "PB",
        "PR",
        "PE",
        "PI",
        "RJ",
        "RN",
        "RS",
        "RO",
        "RR",
        "SC",
        "SP",
        "SE",
        "TO",
    }
)

CnesCategoria = Literal[
    "todas",
    "ubs",
    "upa",
    "caps",
    "farmacia_sus",
    "hospital",
    "pronto_socorro",
    "policlinica",
    "unidade_mista",
]


class SaudeCatalogStatus(BaseModel):
    """Metadados e integridade do catálogo offline local ANVISA + CNES."""

    model_config = ConfigDict(extra="forbid")

    disponivel: bool
    extras_instalados: bool
    fuzzy_engine: Literal["rapidfuzz", "difflib"]
    snapshot_tag: str | None = None
    built_at_utc: str | None = None
    schema_version: int | None = None
    total_medicamentos_anvisa: int = 0
    total_unidades_cnes: int = 0
    sqlite_sha256: str | None = None
    fontes: dict[str, str] = Field(default_factory=dict)
    instrucao_sync: str


class SaudeSyncResult(BaseModel):
    """Resultado da sincronização offline (`direitos-br data sync saude`)."""

    model_config = ConfigDict(extra="forbid")

    snapshot_tag: str
    atualizado: bool
    sqlite_path: str
    manifest_path: str
    sqlite_sha256: str
    archive_sha256: str
    total_medicamentos_anvisa: int
    total_unidades_cnes: int
    origem: str


class AnvisaGenericosInput(StrictZeroPIIModel):
    """Entrada anônima para consulta de medicamentos genéricos e similares ANVISA."""

    consulta: str = Field(
        ...,
        min_length=2,
        max_length=120,
        description="Nome comercial ou princípio ativo (DCB) do medicamento (mín. 2 chars).",
    )
    somente_genericos: bool = Field(
        default=False,
        description="Quando True, oculta medicamentos similares e lista apenas genéricos.",
    )
    limite: int = Field(
        default=15,
        ge=1,
        le=50,
        description="Número máximo de registros retornados por lista.",
    )

    @field_validator("consulta")
    @classmethod
    def _reject_pii_in_query(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Consulta deve ter pelo menos 2 caracteres úteis.")
        if "@" in cleaned:
            raise ValueError("Consulta não pode conter endereço de e-mail (política zero-PII).")
        digit_count = sum(1 for ch in cleaned if ch.isdigit())
        if digit_count >= 11:
            raise ValueError(
                "Consulta com 11+ dígitos rejeitada pela política zero-PII (use apenas fármaco)."
            )
        return cleaned


class AnvisaMedicamentoItem(BaseModel):
    """Item regularizado no cadastro aberto da ANVISA."""

    model_config = ConfigDict(extra="forbid")

    nome_produto: str
    principio_ativo: str
    categoria_regulatoria: str
    numero_registro: str
    situacao_registro: str
    classe_terapeutica: str
    empresa_detentora: str
    score_similaridade: Decimal | None = None


class AnvisaGenericosResult(BaseModel):
    """Resultado determinístico e fuzzy da busca de equivalentes ANVISA."""

    model_config = ConfigDict(extra="forbid")

    consulta_normalizada: str
    principios_ativos_identificados: list[str]
    correspondencias_diretas: list[AnvisaMedicamentoItem]
    equivalentes_genericos: list[AnvisaMedicamentoItem]
    equivalentes_similares: list[AnvisaMedicamentoItem]
    total_genericos_encontrados: int
    fuzzy_engine: Literal["rapidfuzz", "difflib"]
    snapshot_tag: str | None = None
    resumo: str
    citacoes: list[LegalCitation]
    aviso_legal: str = AVISO_LEGAL_SAUDE


class CnesUnidadesInput(StrictZeroPIIModel):
    """Entrada anônima para localização de UBS/UPA/CAPS/Farmácia SUS no CNES."""

    uf: str | None = Field(
        default=None,
        min_length=2,
        max_length=2,
        description="Sigla da UF (ex.: 'SP', 'MG', 'BA').",
    )
    codigo_ibge: str | None = Field(
        default=None,
        pattern=r"^\d{6,7}$",
        description="Código IBGE municipal de 6 ou 7 dígitos (Zero-PII).",
    )
    latitude: float | None = Field(
        default=None,
        ge=-34.5,
        le=6.0,
        description="Latitude aproximada (arredondada a 0,01 grau ~1,1 km por Zero-PII).",
    )
    longitude: float | None = Field(
        default=None,
        ge=-74.5,
        le=-34.0,
        description="Longitude aproximada (arredondada a 0,01 grau ~1,1 km por Zero-PII).",
    )
    raio_km: float = Field(
        default=10.0,
        gt=0.0,
        le=100.0,
        description="Raio de busca em quilômetros quando latitude/longitude são informadas.",
    )
    categoria: CnesCategoria = Field(
        default="todas",
        description="Filtro por categoria assistencial SUS (ubs, upa, caps, farmacia_sus, etc.).",
    )
    limite: int = Field(
        default=10,
        ge=1,
        le=30,
        description="Quantidade máxima de unidades retornadas.",
    )

    @field_validator("uf", mode="before")
    @classmethod
    def _normalize_uf(cls, value: object) -> str | None:
        if value is None:
            return None
        cleaned = str(value).strip().upper()
        if not cleaned:
            return None
        if cleaned not in VALID_UFS:
            raise ValueError(f"UF inválida: '{value}'. Use uma sigla brasileira válida (ex.: SP).")
        return cleaned

    @model_validator(mode="after")
    def _validate_location_pair_and_quantize(self) -> CnesUnidadesInput:
        has_lat = self.latitude is not None
        has_lon = self.longitude is not None
        if has_lat != has_lon:
            raise ValueError("Informe `latitude` e `longitude` juntas, ou omita ambas.")
        if self.uf is None and self.codigo_ibge is None and not has_lat:
            raise ValueError(
                "Informe ao menos `uf`, `codigo_ibge` ou o par aproximado "
                "(`latitude`, `longitude`)."
            )
        if self.latitude is not None and self.longitude is not None:
            self.latitude = round(self.latitude, 2)
            self.longitude = round(self.longitude, 2)
        return self


class CnesUnidadeItem(BaseModel):
    """Estabelecimento público/SUS ativo extraído do CNES."""

    model_config = ConfigDict(extra="forbid")

    co_cnes: str
    nome_fantasia: str
    categoria: str
    descricao_tipo: str
    tp_unidade: str
    uf: str
    codigo_ibge: str
    municipio: str
    bairro: str
    logradouro: str
    numero: str
    cep_unidade: str
    telefone_unidade: str
    latitude: float | None = None
    longitude: float | None = None
    distancia_km: Decimal | None = None


class CnesUnidadesResult(BaseModel):
    """Resultado da busca de unidades públicas SUS no catálogo offline CNES."""

    model_config = ConfigDict(extra="forbid")

    unidades: list[CnesUnidadeItem]
    total_encontradas: int
    categoria_filtrada: CnesCategoria
    uf_filtrada: str | None = None
    codigo_ibge_filtrado: str | None = None
    precisao_coordenadas: str | None = None
    snapshot_tag: str | None = None
    resumo: str
    citacoes: list[LegalCitation]
    aviso_legal: str = AVISO_LEGAL_SAUDE


__all__ = [
    "VALID_UFS",
    "AnvisaGenericosInput",
    "AnvisaGenericosResult",
    "AnvisaMedicamentoItem",
    "CnesCategoria",
    "CnesUnidadeItem",
    "CnesUnidadesInput",
    "CnesUnidadesResult",
    "SaudeCatalogStatus",
    "SaudeSyncResult",
]
