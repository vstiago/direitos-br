"""Modelos Pydantic v2 estritos do catálogo offline `bcb-credito-v1`."""

from __future__ import annotations

import re
import unicodedata
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Final, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ALLOWED_JSON_FILENAME: Final[Literal["bcb-credito.v1.json"]] = "bcb-credito.v1.json"
ALLOWED_ARCHIVE_FILENAME: Final[Literal["bcb-credito.v1.json.gz"]] = "bcb-credito.v1.json.gz"

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_CNPJ8_RE = re.compile(r"^[0-9]{8}$")
_YM_RE = re.compile(r"^([0-9]{4})-(0[1-9]|1[0-2])$")
_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_SPACE_RE = re.compile(r"\s+")

REQUIRED_MODALIDADES: tuple[str, ...] = (
    "veiculos_pf",
    "outros_bens_pf",
    "pessoal_nao_consignado",
    "composicao_dividas",
    "consignado_inss",
    "consignado_publico",
    "consignado_privado",
    "cheque_especial",
    "cartao_rotativo",
    "cartao_parcelado",
)


def normalize_search_text(raw: str) -> str:
    """Normaliza texto para busca ASCII sem acentos em maiúsculas."""
    nfd = unicodedata.normalize("NFD", raw or "")
    stripped = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    return _SPACE_RE.sub(" ", stripped.upper()).strip()


def ym_to_offset(ym: str, start_ym: str) -> int:
    """Offset mensal 0-based entre `start_ym` e `ym`."""
    m1 = _YM_RE.match(ym)
    m2 = _YM_RE.match(start_ym)
    if not m1 or not m2:
        raise ValueError(f"Ano-mês inválido: {ym!r} / {start_ym!r}.")
    return (int(m1.group(1)) - int(m2.group(1))) * 12 + (int(m1.group(2)) - int(m2.group(2)))


def bps_to_pct(bps: int) -> Decimal:
    """Converte inteiro em centésimos de p.p. (`197`) para `Decimal('1.97')`."""
    return (Decimal(bps) / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class BcbCreditoManifest(BaseModel):
    """Manifesto verificado do snapshot compacto `bcb-credito.v1.json.gz`."""

    # `extra="allow"` preserva compatibilidade direta quando futuros snapshots adicionarem
    # metadados informativos no manifesto (o payload interno segue `extra="forbid"`).
    model_config = ConfigDict(extra="allow")

    schema_version: Literal[1] = 1
    dataset: Literal["bcb-credito"] = "bcb-credito"
    snapshot_tag: str
    as_of: str
    generated_at: str | None = None
    built_at_utc: str | None = None
    json_filename: Literal["bcb-credito.v1.json"] = ALLOWED_JSON_FILENAME
    archive_filename: Literal["bcb-credito.v1.json.gz"] = ALLOWED_ARCHIVE_FILENAME
    json_bytes: int = Field(gt=0)
    archive_bytes: int = Field(gt=0)
    json_sha256: str
    archive_sha256: str
    semantic_sha256: str
    scale_rate_bps: Literal[100] = 100
    scale_index_x100: Literal[100] = 100
    license: str = "ODbL"
    sgs_start_ym: str
    sgs_end_ym: str
    sgs_months_count: int = Field(gt=0)
    total_modalidades: int = Field(gt=0)
    rdr_trimestres: list[str]
    rdr_ultimo_trimestre: str
    total_instituicoes_rdr: int = Field(gt=0)
    total_empresas_consumidor_gov: int = Field(default=0, ge=0)
    sources: dict[str, Any] = Field(default_factory=dict)

    @field_validator("json_sha256", "archive_sha256", "semantic_sha256")
    @classmethod
    def _validate_sha256(cls, value: str) -> str:
        low = value.strip().lower()
        if not _SHA256_RE.match(low):
            raise ValueError(f"SHA-256 inválido no manifest BCB: {value!r}.")
        return low

    @field_validator("as_of")
    @classmethod
    def _validate_as_of(cls, value: str) -> str:
        if not _DATE_RE.match(value):
            raise ValueError(f"as_of inválido no manifest BCB: {value!r}.")
        return value

    @field_validator("sgs_start_ym", "sgs_end_ym")
    @classmethod
    def _validate_ym(cls, value: str) -> str:
        if not _YM_RE.match(value):
            raise ValueError(f"Competência inválida no manifest BCB: {value!r}.")
        return value


class BcbSgsSeriesRecord(BaseModel):
    """Série histórica mensal/anual compacta de uma modalidade PF no BCB SGS."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    sgs_am: int = Field(gt=0)
    sgs_aa: int = Field(gt=0)
    label: str
    tipo_amortizacao: Literal["price_prefixado", "rotativo"]
    am_bps: list[int | None]
    aa_bps: list[int | None]


class BcbSgsBlock(BaseModel):
    """Bloco SGS completo do snapshot `bcb-credito-v1`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    start_ym: str
    end_ym: str
    months_count: int = Field(gt=0)
    series: dict[str, BcbSgsSeriesRecord]


class BcbRdrInstituicao(BaseModel):
    """Registro consolidado de uma instituição ou conglomerado no BCB RDR."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    cnpj8: str | None = None
    nome: str
    aliases: list[str] = Field(default_factory=list)
    tipo: Literal["conglomerado", "banco_financeira"]
    porte: Literal["top15", "demais"]
    ultimo_trimestre: str
    clientes_ccs_scr: int = Field(ge=0)
    indice_x100: int | None = None
    reg_procedentes: int = Field(ge=0)
    reg_outras: int = Field(ge=0)
    nao_reguladas: int = Field(ge=0)
    total_reclamacoes: int = Field(ge=0)
    hist_indice_x100: list[int | None] = Field(default_factory=list)

    @field_validator("cnpj8")
    @classmethod
    def _validate_cnpj8(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not _CNPJ8_RE.match(value):
            raise ValueError(f"cnpj8 inválido: {value!r}.")
        return value

    @property
    def indice_decimal(self) -> Decimal | None:
        if self.indice_x100 is None:
            return None
        return (Decimal(self.indice_x100) / Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    @property
    def historico_decimal(self) -> list[Decimal | None]:
        out: list[Decimal | None] = []
        for item in self.hist_indice_x100:
            if item is None:
                out.append(None)
            else:
                out.append(
                    (Decimal(item) / Decimal("100")).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    )
                )
        return out


class BcbRdrBlock(BaseModel):
    """Bloco trimestral BCB RDR do snapshot `bcb-credito-v1`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    trimestres: list[str]
    instituicoes: list[BcbRdrInstituicao]


class ConsumidorGovEmpresa(BaseModel):
    """Indicadores públicos agregados de uma empresa no Consumidor.gov.br (Senacon/MJSP)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    nome_fantasia: str
    razao_social: str
    aliases: list[str] = Field(default_factory=list)
    segmento: Literal["bancos_financeiras_cartoes", "pagamentos_eletronicos"]
    solucao_bps: int | None = None
    satisfacao_x100: int | None = None
    prazo_dias_x100: int | None = None
    respondidas_bps: int | None = None

    @staticmethod
    def _scaled_to_dec(value: int | None) -> Decimal | None:
        if value is None:
            return None
        return (Decimal(value) / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @property
    def solucao_decimal(self) -> Decimal | None:
        return self._scaled_to_dec(self.solucao_bps)

    @property
    def satisfacao_decimal(self) -> Decimal | None:
        return self._scaled_to_dec(self.satisfacao_x100)

    @property
    def prazo_dias_decimal(self) -> Decimal | None:
        return self._scaled_to_dec(self.prazo_dias_x100)

    @property
    def respondidas_decimal(self) -> Decimal | None:
        return self._scaled_to_dec(self.respondidas_bps)


class ConsumidorGovBlock(BaseModel):
    """Bloco opcional Consumidor.gov.br no snapshot `bcb-credito-v1` (Fase 2)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    fonte: str
    periodo_dias: int = Field(gt=0)
    coleta_em: str
    segmentos: list[str]
    empresas: list[ConsumidorGovEmpresa]


class BcbCreditoPayload(BaseModel):
    """Snapshot completo decodificado de `bcb-credito.v1.json`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal[1] = 1
    dataset: Literal["bcb-credito"] = "bcb-credito"
    as_of: str
    license: str = "ODbL"
    scale_rate_bps: Literal[100] = 100
    scale_index_x100: Literal[100] = 100
    sgs: BcbSgsBlock
    rdr: BcbRdrBlock
    consumidor_gov_opcional: ConsumidorGovBlock | None = None

    @classmethod
    def from_compact_payload(cls, raw: Any) -> BcbCreditoPayload:
        parsed = cls.model_validate(raw)
        missing = [slug for slug in REQUIRED_MODALIDADES if slug not in parsed.sgs.series]
        if missing:
            raise ValueError(f"Modalidades SGS obrigatórias ausentes no payload: {missing}.")
        for slug, rec in parsed.sgs.series.items():
            if len(rec.am_bps) != parsed.sgs.months_count:
                raise ValueError(
                    f"Série mensal {slug} com tamanho divergente: "
                    f"{len(rec.am_bps)} != {parsed.sgs.months_count}."
                )
            if len(rec.aa_bps) != parsed.sgs.months_count:
                raise ValueError(
                    f"Série anual {slug} com tamanho divergente: "
                    f"{len(rec.aa_bps)} != {parsed.sgs.months_count}."
                )
        return parsed


class BcbSgsLookupResult(BaseModel):
    """Resultado de consulta pontual à série SGS para uma modalidade e competência."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    modalidade: str
    label: str
    sgs_am: int
    sgs_aa: int
    tipo_amortizacao: Literal["price_prefixado", "rotativo"]
    mes_solicitado: str
    mes_referencia_usado: str
    fallback_ultimo_mes: bool
    taxa_am_pct: Decimal | None
    taxa_aa_pct: Decimal | None


class BcbCatalogStatus(BaseModel):
    """Status e integridade do catálogo offline `bcb-credito-v1`."""

    model_config = ConfigDict(extra="forbid")

    disponivel: bool
    data_dir: str
    snapshot_tag: str | None = None
    as_of: str | None = None
    license: str | None = None
    sgs_start_ym: str | None = None
    sgs_end_ym: str | None = None
    sgs_months_count: int = 0
    total_modalidades: int = 0
    rdr_ultimo_trimestre: str | None = None
    total_instituicoes_rdr: int = 0
    consumidor_gov_disponivel: bool = False
    total_empresas_consumidor_gov: int = 0
    archive_bytes: int = 0
    archive_sha256: str | None = None
    semantic_sha256: str | None = None
    erro_integridade: str | None = None
    instrucao_sync: str


class BcbSyncResult(BaseModel):
    """Resultado de instalação/sincronização verificada do snapshot `bcb-credito-v1`."""

    model_config = ConfigDict(extra="forbid")

    atualizado: bool
    snapshot_tag: str
    as_of: str
    archive_path: str
    manifest_path: str
    archive_bytes: int
    archive_sha256: str
    semantic_sha256: str
    total_modalidades: int
    sgs_start_ym: str
    sgs_end_ym: str
    total_instituicoes_rdr: int
    rdr_ultimo_trimestre: str
    total_empresas_consumidor_gov: int = 0


__all__ = [
    "ALLOWED_ARCHIVE_FILENAME",
    "ALLOWED_JSON_FILENAME",
    "REQUIRED_MODALIDADES",
    "BcbCatalogStatus",
    "BcbCreditoManifest",
    "BcbCreditoPayload",
    "BcbRdrBlock",
    "BcbRdrInstituicao",
    "BcbSgsBlock",
    "BcbSgsLookupResult",
    "BcbSgsSeriesRecord",
    "BcbSyncResult",
    "ConsumidorGovBlock",
    "ConsumidorGovEmpresa",
    "bps_to_pct",
    "normalize_search_text",
    "ym_to_offset",
]
