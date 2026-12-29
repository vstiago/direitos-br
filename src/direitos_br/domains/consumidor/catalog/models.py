"""Modelos Pydantic v2 Zero-PII e conversão lossless `Decimal` para o catálogo ANEEL v1."""

from __future__ import annotations

import re
import unicodedata
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator

SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")
ALLOWED_ARCHIVE_FILENAME = "aneel-tarifas.v1.json.gz"
ALLOWED_JSON_FILENAME = "aneel-tarifas.v1.json"
_HHMM_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
VALID_PONTA_STATUSES: frozenset[str] = frozenset(
    {
        "verificado_oficial",
        "verificado_secundario",
        "divergencia_a_confirmar",
        "pendente_reh",
    }
)
_NON_ALNUM_RE = re.compile(r"[^A-Z0-9]+")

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


def normalize_sigla(value: str) -> str:
    """Normaliza sigla/nome de distribuidora (ASCII maiúsculo, sem acentos ou pontuação)."""
    decomposed = unicodedata.normalize("NFKD", value)
    ascii_only = decomposed.encode("ascii", "ignore").decode("ascii")
    return " ".join(_NON_ALNUM_RE.sub(" ", ascii_only.upper()).split())


def normalize_cnpj_strict(value: str) -> str:
    """Normaliza CNPJ com exatamente 14 dígitos (Zero-PII: rejeita CPF e inválidos)."""
    digits = "".join(ch for ch in value if ch.isdigit())
    if len(digits) == 11:
        raise ValueError("CPF de 11 dígitos rejeitado pela política Zero-PII; informe CNPJ.")
    if len(digits) != 14 or digits == "0" * 14:
        raise ValueError(f"CNPJ inválido (esperados 14 dígitos numéricos): {value!r}.")
    return digits


def _as_strict_int(raw: Any, label: str) -> int:
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise ValueError(f"Valor inteiro esperado para '{label}', recebido {type(raw).__name__}.")
    return raw


def decode_energy_int(raw: int, scale_energy: int) -> Decimal:
    """Converte inteiro escalado (`scale_energy`) para `Decimal` exato em `R$/kWh`."""
    if scale_energy <= 0:
        raise ValueError("scale_energy deve ser estritamente positivo.")
    if raw < 0:
        raise ValueError(f"Valor inteiro negativo não permitido em energia: {raw}.")
    return Decimal(raw) / Decimal(scale_energy)


def decode_demand_int(raw: int, scale_demand: int) -> Decimal:
    """Converte inteiro escalado (`scale_demand`) para `Decimal` exato em `R$/kW`."""
    if scale_demand <= 0:
        raise ValueError("scale_demand deve ser estritamente positivo.")
    if raw < 0:
        raise ValueError(f"Valor inteiro negativo não permitido em demanda: {raw}.")
    return Decimal(raw) / Decimal(scale_demand)


class AneelTarifasManifest(BaseModel):
    """Manifesto verificado do snapshot compacto `aneel-tarifas.v1.json.gz`."""

    model_config = ConfigDict(extra="ignore")

    schema_version: int
    dataset: str = "aneel-tarifas"
    snapshot_tag: str
    as_of: str | None = None
    generated_at: str | None = None
    built_at_utc: str | None = None
    json_filename: str = "aneel-tarifas.v1.json"
    archive_filename: str = "aneel-tarifas.v1.json.gz"
    json_bytes: int = Field(gt=0)
    archive_bytes: int = Field(gt=0)
    json_sha256: str
    archive_sha256: str
    semantic_sha256: str
    total_distribuidoras: int = Field(ge=0)
    scale_energy: int = Field(gt=0)
    scale_demand: int = Field(gt=0)
    license: str = "ODbL"
    counts: dict[str, int] = Field(default_factory=dict)
    sources: dict[str, Any] = Field(default_factory=dict)

    @field_validator("schema_version")
    @classmethod
    def _check_schema_v1(cls, value: int) -> int:
        if value != 1:
            raise ValueError(f"Versão de schema incompatível no manifest ANEEL: {value!r}.")
        return value

    @field_validator("archive_filename")
    @classmethod
    def _check_archive_filename(cls, value: str) -> str:
        if value != ALLOWED_ARCHIVE_FILENAME or ".." in value or "/" in value or "\\" in value:
            raise ValueError(
                f"archive_filename não permitido no manifest ANEEL v1: {value!r} "
                f"(esperado '{ALLOWED_ARCHIVE_FILENAME}')."
            )
        return value

    @field_validator("json_filename")
    @classmethod
    def _check_json_filename(cls, value: str) -> str:
        if value != ALLOWED_JSON_FILENAME or ".." in value or "/" in value or "\\" in value:
            raise ValueError(
                f"json_filename não permitido no manifest ANEEL v1: {value!r} "
                f"(esperado '{ALLOWED_JSON_FILENAME}')."
            )
        return value

    @field_validator("json_sha256", "archive_sha256", "semantic_sha256")
    @classmethod
    def _check_sha256(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not SHA256_HEX_RE.match(normalized):
            raise ValueError(f"SHA-256 inválido no manifest ANEEL (esperado 64 hex): {value!r}.")
        return normalized


class AneelParEnergia(BaseModel):
    """Par tarifário `TUSD` + `TE` exato em `R$/kWh` (`Decimal`)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    tusd_kwh: Decimal
    te_kwh: Decimal
    total_kwh: Decimal

    @classmethod
    def from_compact(cls, raw: dict[str, Any] | None, scale_energy: int) -> AneelParEnergia | None:
        if raw is None:
            return None
        tusd = decode_energy_int(_as_strict_int(raw["tusd"], "tusd"), scale_energy)
        te = decode_energy_int(_as_strict_int(raw["te"], "te"), scale_energy)
        return cls(tusd_kwh=tusd, te_kwh=te, total_kwh=tusd + te)


class AneelBrancaTarifa(BaseModel):
    """Postos horários da modalidade Branca (`R$/kWh`)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    p: AneelParEnergia | None = None
    i: AneelParEnergia | None = None
    fp: AneelParEnergia | None = None

    @classmethod
    def from_compact(
        cls, raw: dict[str, Any] | None, scale_energy: int
    ) -> AneelBrancaTarifa | None:
        if raw is None:
            return None
        return cls(
            p=AneelParEnergia.from_compact(raw.get("p"), scale_energy),
            i=AneelParEnergia.from_compact(raw.get("i"), scale_energy),
            fp=AneelParEnergia.from_compact(raw.get("fp"), scale_energy),
        )


class AneelBtTarifa(BaseModel):
    """Tarifas de Baixa Tensão (`B1` ou `B2`) decodificadas em `R$/kWh`."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    conv: AneelParEnergia | None = None
    branca: AneelBrancaTarifa | None = None
    fio_b_kwh: Decimal | None = None
    cde_kwh: Decimal | None = None

    @classmethod
    def from_compact(cls, raw: dict[str, Any] | None, scale_energy: int) -> AneelBtTarifa | None:
        if raw is None:
            return None
        fio_b_raw = raw.get("fio_b")
        cde_raw = raw.get("cde")
        return cls(
            conv=AneelParEnergia.from_compact(raw.get("conv"), scale_energy),
            branca=AneelBrancaTarifa.from_compact(raw.get("branca"), scale_energy),
            fio_b_kwh=(
                decode_energy_int(_as_strict_int(fio_b_raw, "fio_b"), scale_energy)
                if fio_b_raw is not None
                else None
            ),
            cde_kwh=(
                decode_energy_int(_as_strict_int(cde_raw, "cde"), scale_energy)
                if cde_raw is not None
                else None
            ),
        )


class AneelA4VerdeTarifa(BaseModel):
    """Modalidade `A4 Verde` (`dem` em `R$/kW`, energia e `fio_b`/`cde` em `R$/kWh`)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    dem_kw: Decimal | None = None
    p: AneelParEnergia | None = None
    fp: AneelParEnergia | None = None
    fio_b_kwh: Decimal | None = None
    cde_kwh: Decimal | None = None

    @classmethod
    def from_compact(
        cls,
        raw: dict[str, Any] | None,
        scale_energy: int,
        scale_demand: int,
    ) -> AneelA4VerdeTarifa | None:
        if raw is None:
            return None
        dem_raw = raw.get("dem")
        fio_b_raw = raw.get("fio_b")
        cde_raw = raw.get("cde")
        return cls(
            dem_kw=(
                decode_demand_int(_as_strict_int(dem_raw, "dem"), scale_demand)
                if dem_raw is not None
                else None
            ),
            p=AneelParEnergia.from_compact(raw.get("p"), scale_energy),
            fp=AneelParEnergia.from_compact(raw.get("fp"), scale_energy),
            fio_b_kwh=(
                decode_energy_int(_as_strict_int(fio_b_raw, "fio_b"), scale_energy)
                if fio_b_raw is not None
                else None
            ),
            cde_kwh=(
                decode_energy_int(_as_strict_int(cde_raw, "cde"), scale_energy)
                if cde_raw is not None
                else None
            ),
        )


class AneelA4AzulTarifa(BaseModel):
    """Modalidade `A4 Azul` (`dem_p`/`dem_fp` em `R$/kW`, energia em `R$/kWh`)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    dem_p_kw: Decimal | None = None
    dem_fp_kw: Decimal | None = None
    p: AneelParEnergia | None = None
    fp: AneelParEnergia | None = None
    fio_b_kwh: Decimal | None = None
    cde_kwh: Decimal | None = None

    @classmethod
    def from_compact(
        cls,
        raw: dict[str, Any] | None,
        scale_energy: int,
        scale_demand: int,
    ) -> AneelA4AzulTarifa | None:
        if raw is None:
            return None
        dem_p_raw = raw.get("dem_p")
        dem_fp_raw = raw.get("dem_fp")
        fio_b_raw = raw.get("fio_b")
        cde_raw = raw.get("cde")
        return cls(
            dem_p_kw=(
                decode_demand_int(_as_strict_int(dem_p_raw, "dem_p"), scale_demand)
                if dem_p_raw is not None
                else None
            ),
            dem_fp_kw=(
                decode_demand_int(_as_strict_int(dem_fp_raw, "dem_fp"), scale_demand)
                if dem_fp_raw is not None
                else None
            ),
            p=AneelParEnergia.from_compact(raw.get("p"), scale_energy),
            fp=AneelParEnergia.from_compact(raw.get("fp"), scale_energy),
            fio_b_kwh=(
                decode_energy_int(_as_strict_int(fio_b_raw, "fio_b"), scale_energy)
                if fio_b_raw is not None
                else None
            ),
            cde_kwh=(
                decode_energy_int(_as_strict_int(cde_raw, "cde"), scale_energy)
                if cde_raw is not None
                else None
            ),
        )


class AneelA4Tarifa(BaseModel):
    """Subgrupo `A4` (`verde` e `azul`)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    verde: AneelA4VerdeTarifa | None = None
    azul: AneelA4AzulTarifa | None = None

    @classmethod
    def from_compact(
        cls,
        raw: dict[str, Any] | None,
        scale_energy: int,
        scale_demand: int,
    ) -> AneelA4Tarifa | None:
        if raw is None:
            return None
        return cls(
            verde=AneelA4VerdeTarifa.from_compact(raw.get("verde"), scale_energy, scale_demand),
            azul=AneelA4AzulTarifa.from_compact(raw.get("azul"), scale_energy, scale_demand),
        )


class AneelPostoPonta(BaseModel):
    """Janela semiaberta canônica `[ini, fim)` de posto de ponta e intermediários."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    ini: str
    fim: str
    inter_antes_min: StrictInt | None = None
    inter_depois_min: StrictInt | None = None
    status: str

    @field_validator("status")
    @classmethod
    def _check_status(cls, value: str) -> str:
        if value not in VALID_PONTA_STATUSES:
            raise ValueError(f"Status de ponta inválido: {value!r}.")
        return value

    @field_validator("inter_antes_min", "inter_depois_min")
    @classmethod
    def _check_inter_min(cls, value: int | None) -> int | None:
        if value is not None and value < 0:
            raise ValueError("Duração intermediária não pode ser negativa.")
        return value

    @model_validator(mode="after")
    def _check_window_180m(self) -> AneelPostoPonta:
        m_ini = _HHMM_RE.match(self.ini)
        m_fim = _HHMM_RE.match(self.fim)
        if not m_ini or not m_fim:
            raise ValueError(
                f"Horário de ponta inválido (esperado HH:MM): {self.ini!r}-{self.fim!r}."
            )
        ini_min = int(m_ini.group(1)) * 60 + int(m_ini.group(2))
        fim_min = int(m_fim.group(1)) * 60 + int(m_fim.group(2))
        if (fim_min - ini_min) % 1440 != 180:
            raise ValueError(
                f"Janela de ponta deve ter exatamente 180 minutos: {self.ini}-{self.fim}."
            )
        return self


class AneelDistribuidoraTarifa(BaseModel):
    """Registro tarifário decodificado de uma distribuidora (lossless `Decimal`)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    sigla: str
    cnpj: str | None = None
    ufs: tuple[str, ...] = ()
    reh: str | None = None
    vigencia_ini: str
    vigencia_fim: str | None = None
    prorrogada: bool = False
    b1: AneelBtTarifa | None = None
    b2: AneelBtTarifa | None = None
    a4: AneelA4Tarifa | None = None
    ponta: AneelPostoPonta | None = None

    @classmethod
    def from_compact_dict(
        cls,
        raw: dict[str, Any],
        *,
        scale_energy: int,
        scale_demand: int,
    ) -> AneelDistribuidoraTarifa:
        raw_cnpj = raw.get("cnpj")
        cnpj = normalize_cnpj_strict(str(raw_cnpj)) if raw_cnpj is not None else None
        raw_ponta = raw.get("ponta")
        ponta = AneelPostoPonta.model_validate(raw_ponta) if isinstance(raw_ponta, dict) else None
        return cls(
            id=str(raw["id"]),
            sigla=str(raw["sigla"]),
            cnpj=cnpj,
            ufs=tuple(str(uf).upper() for uf in raw.get("ufs", ())),
            reh=str(raw["reh"]) if raw.get("reh") is not None else None,
            vigencia_ini=str(raw["vigencia_ini"]),
            vigencia_fim=str(raw["vigencia_fim"]) if raw.get("vigencia_fim") is not None else None,
            prorrogada=bool(raw.get("prorrogada", False)),
            b1=AneelBtTarifa.from_compact(raw.get("b1"), scale_energy),
            b2=AneelBtTarifa.from_compact(raw.get("b2"), scale_energy),
            a4=AneelA4Tarifa.from_compact(raw.get("a4"), scale_energy, scale_demand),
            ponta=ponta,
        )


class AneelTarifasPayload(BaseModel):
    """Snapshot completo decodificado de `aneel-tarifas.v1.json`."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: int
    snapshot_tag: str
    as_of: str | None = None
    generated_at: str | None = None
    scale_energy: int
    scale_demand: int
    bandeiras_ref_kwh: dict[str, Decimal]
    irrigacao_descontos_art186: dict[str, Any] = Field(default_factory=dict)
    resumo_nacional: dict[str, Decimal | None] = Field(default_factory=dict)
    distribuidoras: tuple[AneelDistribuidoraTarifa, ...]

    @classmethod
    def from_compact_payload(cls, raw: dict[str, Any]) -> AneelTarifasPayload:
        schema_version = _as_strict_int(raw.get("schema_version"), "schema_version")
        if schema_version != 1:
            raise ValueError(f"schema_version incompatível no payload ANEEL: {schema_version!r}.")
        scale_energy = _as_strict_int(raw.get("scale_energy"), "scale_energy")
        scale_demand = _as_strict_int(raw.get("scale_demand"), "scale_demand")
        raw_bandeiras = raw.get("bandeiras_ref")
        if raw_bandeiras is None:
            raw_bandeiras = {}
        elif not isinstance(raw_bandeiras, dict):
            raise ValueError("Campo 'bandeiras_ref' inválido no payload ANEEL.")
        bandeiras = {
            str(k): decode_energy_int(_as_strict_int(v, f"bandeiras_ref.{k}"), scale_energy)
            for k, v in raw_bandeiras.items()
        }
        raw_resumo = raw.get("resumo_nacional")
        if raw_resumo is None:
            raw_resumo = {}
        elif not isinstance(raw_resumo, dict):
            raise ValueError("Campo 'resumo_nacional' inválido no payload ANEEL.")
        resumo = {
            str(k): (
                decode_energy_int(_as_strict_int(v, f"resumo_nacional.{k}"), scale_energy)
                if v is not None
                else None
            )
            for k, v in raw_resumo.items()
        }
        raw_irr = raw.get("irrigacao_descontos_art186")
        if raw_irr is not None:
            if not isinstance(raw_irr, dict):
                raise ValueError("Campo 'irrigacao_descontos_art186' inválido no payload ANEEL.")
            regioes = raw_irr.get("regioes")
            if isinstance(regioes, dict):
                for reg_name, reg_val in regioes.items():
                    if not isinstance(reg_val, dict):
                        raise ValueError(f"Região '{reg_name}' inválida em irrigacao_descontos.")
                    for legacy_key in ("irrigacao_pct", "aquicultura_pct"):
                        if legacy_key in reg_val:
                            raise ValueError(
                                f"Chave legada '{legacy_key}' rejeitada em regioes.{reg_name}."
                            )
                    if "grupo_b_pct" in reg_val:
                        _as_strict_int(reg_val["grupo_b_pct"], f"regioes.{reg_name}.grupo_b_pct")
                    if "grupo_a_pct" in reg_val:
                        _as_strict_int(reg_val["grupo_a_pct"], f"regioes.{reg_name}.grupo_a_pct")
        raw_dists = raw.get("distribuidoras")
        if not isinstance(raw_dists, list):
            raise ValueError("Campo 'distribuidoras' inválido no payload ANEEL.")
        for idx, item in enumerate(raw_dists):
            if not isinstance(item, dict):
                raise ValueError(f"Entrada distribuidoras[{idx}] inválida (esperado dict).")
        distribuidoras = tuple(
            AneelDistribuidoraTarifa.from_compact_dict(
                item,
                scale_energy=scale_energy,
                scale_demand=scale_demand,
            )
            for item in raw_dists
        )
        return cls(
            schema_version=schema_version,
            snapshot_tag=str(raw.get("snapshot_tag", "")),
            as_of=str(raw["as_of"]) if raw.get("as_of") is not None else None,
            generated_at=str(raw["generated_at"]) if raw.get("generated_at") is not None else None,
            scale_energy=scale_energy,
            scale_demand=scale_demand,
            bandeiras_ref_kwh=bandeiras,
            irrigacao_descontos_art186=dict(raw.get("irrigacao_descontos_art186") or {}),
            resumo_nacional=resumo,
            distribuidoras=distribuidoras,
        )


class AneelCatalogStatus(BaseModel):
    """Status e integridade do catálogo offline local de tarifas ANEEL."""

    model_config = ConfigDict(extra="forbid")

    disponivel: bool
    data_dir: str
    snapshot_tag: str | None = None
    as_of: str | None = None
    generated_at: str | None = None
    schema_version: int | None = None
    total_distribuidoras: int = 0
    archive_sha256: str | None = None
    json_sha256: str | None = None
    semantic_sha256: str | None = None
    license: str | None = None
    erro_integridade: str | None = None
    instrucao_sync: str


class AneelSyncResult(BaseModel):
    """Resultado da sincronização verificada (`direitos-br data sync aneel`)."""

    model_config = ConfigDict(extra="forbid")

    snapshot_tag: str
    atualizado: bool
    archive_path: str
    manifest_path: str
    archive_sha256: str
    json_sha256: str
    semantic_sha256: str
    total_distribuidoras: int
    origem: str


__all__ = [
    "SHA256_HEX_RE",
    "VALID_UFS",
    "AneelA4AzulTarifa",
    "AneelA4Tarifa",
    "AneelA4VerdeTarifa",
    "AneelBrancaTarifa",
    "AneelBtTarifa",
    "AneelCatalogStatus",
    "AneelDistribuidoraTarifa",
    "AneelParEnergia",
    "AneelPostoPonta",
    "AneelSyncResult",
    "AneelTarifasManifest",
    "AneelTarifasPayload",
    "decode_demand_int",
    "decode_energy_int",
    "normalize_cnpj_strict",
    "normalize_sigla",
]
