"""Schema `aneel-tarifas-v1`, constantes regulatórias e codificação inteira sem float."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
DATASET_NAME = "aneel-tarifas"
JSON_FILENAME = "aneel-tarifas.v1.json"
ARCHIVE_FILENAME = "aneel-tarifas.v1.json.gz"

SCALE_ENERGY = 100_000  # 10^-5 R$/kWh (= 0,01 R$/MWh)
SCALE_DEMAND = 100  # centavos/kW (= 0,01 R$/kW)

DEFAULT_MIN_DISTRIBUIDORAS = 90
DEFAULT_MAX_ARCHIVE_BYTES = 60_000
DEFAULT_MAX_MISSING_B1_RATIO = Decimal("0.05")
DEFAULT_FIO_B_TUSD_NUM = 101  # tolerância de 1%: fio_b * 100 <= tusd * 101
DEFAULT_FIO_B_TUSD_DEN = 100

TARIFAS_PACKAGE_ID = "5a583f3e-1646-4f67-bf0f-69db4203e89e"
COMPONENTES_PACKAGE_ID = "613e6b74-1a4b-4c48-a231-096815e96bd5"
PDD_PACKAGE_ID = "6838f13d-7ea5-4482-a2b9-1515fa56ef42"
INDQUAL_PACKAGE_ID = "indqual-municipio"

ANEEL_CKAN_BASE_URL = "https://dadosabertos.aneel.gov.br/api/3/action/package_show"
ANEEL_ALLOWED_HOSTS: tuple[str, ...] = ("dadosabertos.aneel.gov.br",)

# Bandeiras tarifárias de referência (R$/MWh x 100 -> 10^-5 R$/kWh, scale_energy=100000)
# Verde: R$ 0,00/100 kWh; Amarela: R$ 1,885/100 kWh; V1: R$ 4,463; V2: R$ 7,877.
BANDEIRAS_REF: dict[str, int] = {
    "verde": 0,
    "amarela": 1885,
    "vermelha_p1": 4463,
    "vermelha_p2": 7877,
}

# REN ANEEL nº 1.000/2021, art. 186 + Portaria Normativa MME nº 137/2026
IRRIGACAO_DESCONTOS_ART186: dict[str, Any] = {
    "base_legal": "REN ANEEL nº 1.000/2021, art. 186; Portaria Normativa MME nº 137/2026",
    "duracao_diaria_horas": "8.5",
    "max_intervalos": 3,
    "multiplo_min": 30,
    "fuso": "horario_local",
    "janela_bloqueada": "17:00-21:30 (horario local)",
    "regioes": {
        "ne_mg_seca_jequitinhonha": {"grupo_b_pct": 73, "grupo_a_pct": 90},
        "n_co_demais_mg": {"grupo_b_pct": 67, "grupo_a_pct": 80},
        "demais_regioes": {"grupo_b_pct": 60, "grupo_a_pct": 70},
    },
}

DEFAULT_MEDIAN_B1_TOTAL_MIN = 10_000  # R$ 0,10/kWh (scale_energy=100000)
DEFAULT_MEDIAN_B1_TOTAL_MAX = 300_000  # R$ 3,00/kWh (scale_energy=100000)

# Grupos das 20 maiores concessionárias brasileiras (qualquer alias casa o grupo).
TOP_20_CONCESSIONARIAS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("ENEL_SP", ("ENEL SP", "ELETROPAULO", "ENEL DISTRIBUICAO SAO PAULO")),
    ("CEMIG", ("CEMIG D", "CEMIG")),
    ("CPFL_PAULISTA", ("CPFL PAULISTA", "CPFL")),
    ("LIGHT", ("LIGHT", "LIGHT SESA")),
    ("COPEL", ("COPEL DIS", "COPEL")),
    ("NEOENERGIA_COELBA", ("COELBA", "NEOENERGIA COELBA")),
    ("ENEL_RJ", ("ENEL RJ", "AMPLA", "ENEL DISTRIBUICAO RIO")),
    ("CELESC", ("CELESC DIS", "CELESC")),
    ("NEOENERGIA_PE", ("CELPE", "NEOENERGIA PERNAMBUCO", "NEOENERGIA PE")),
    ("ENEL_CE", ("ENEL CE", "COELCE", "ENEL DISTRIBUICAO CEARA")),
    ("EQUATORIAL_GO", ("EQUATORIAL GO", "CELG D", "CELG")),
    ("RGE", ("RGE", "RGE SUL")),
    ("EQUATORIAL_PA", ("EQUATORIAL PA", "CELPA")),
    ("NEOENERGIA_ELEKTRO", ("ELEKTRO", "NEOENERGIA ELEKTRO")),
    ("EQUATORIAL_MA", ("EQUATORIAL MA", "CEMAR")),
    ("ENERGISA_MT", ("EMT", "ENERGISA MT", "ENERGISA MATO GROSSO")),
    ("CPFL_PIRATININGA", ("CPFL PIRATININGA", "CPFL PIRATINING")),
    ("EDP_SP", ("EDP SP", "BANDEIRANTE", "EDP SAO PAULO")),
    ("CEEE_EQUATORIAL", ("CEEE D", "CEEE EQUATORIAL", "CEEE")),
    ("EDP_ES", ("EDP ES", "ESCELSA", "EDP ESPIRITO SANTO")),
)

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

VALID_PONTA_STATUSES: frozenset[str] = frozenset(
    {
        "verificado_oficial",
        "verificado_secundario",
        "divergencia_a_confirmar",
        "pendente_reh",
    }
)

_HHMM_RE = re.compile(r"^(\d{2}):(\d{2})$")
_ISO_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")
_BR_DATE_RE = re.compile(r"^(\d{2})/(\d{2})/(\d{4})")
_NON_ALNUM_RE = re.compile(r"[^A-Z0-9]+")


@dataclass(frozen=True)
class PostoPontaEntry:
    """Registro curado de posto horário de ponta/intermediário de uma distribuidora."""

    slug: str
    aliases: tuple[str, ...]
    cnpj: str | None
    ponta_ini: str | None
    ponta_fim: str | None
    inter_antes_min: int | None
    inter_depois_min: int | None
    reh_ref: str | None
    fonte: str | None
    fonte_url: str | None
    status: str
    nota: str | None = None

    @property
    def has_valid_ponta(self) -> bool:
        if self.ponta_ini is None or self.ponta_fim is None:
            return False
        return is_valid_peak_window(self.ponta_ini, self.ponta_fim)


def normalize_text(value: str) -> str:
    """Remove acentos, pontuação e excesso de espaços, padronizando em ASCII maiúsculo."""
    decomposed = unicodedata.normalize("NFKD", value)
    ascii_only = decomposed.encode("ascii", "ignore").decode("ascii")
    return " ".join(_NON_ALNUM_RE.sub(" ", ascii_only.upper()).split())


def normalize_compact(value: str) -> str:
    """Normaliza texto removendo todos os separadores (para matching de rótulos técnicos)."""
    return normalize_text(value).replace(" ", "")


def _is_valid_cnpj_check_digits(cnpj14: str) -> bool:
    """Valida dígitos verificadores mod-11 de um CNPJ de 14 dígitos (sem dígitos iguais)."""
    if len(cnpj14) != 14 or not cnpj14.isdigit() or len(set(cnpj14)) == 1:
        return False
    weights_1 = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
    weights_2 = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
    s1 = sum(int(d) * w for d, w in zip(cnpj14[:12], weights_1, strict=True))
    r1 = s1 % 11
    d1 = 0 if r1 < 2 else 11 - r1
    if int(cnpj14[12]) != d1:
        return False
    s2 = sum(int(d) * w for d, w in zip(cnpj14[:13], weights_2, strict=True))
    r2 = s2 % 11
    d2 = 0 if r2 < 2 else 11 - r2
    return int(cnpj14[13]) == d2


def normalize_cnpj_with_recovery(value: str | None) -> tuple[str | None, bool]:
    """Extrai CNPJ (14 dígitos ou 12-13 com recovery mod-11; nunca zfill em <= 11 dígitos)."""
    if not value:
        return None, False
    digits = "".join(ch for ch in value if ch.isdigit())
    if len(digits) == 14 and digits != "0" * 14:
        return digits, False
    if len(digits) in {12, 13}:
        padded = digits.zfill(14)
        if _is_valid_cnpj_check_digits(padded):
            return padded, True
    return None, False


def normalize_cnpj(value: str | None) -> str | None:
    """Extrai CNPJ numérico com 14 dígitos (Zero-PII: rejeita CPF de 11 dígitos e inválidos)."""
    cnpj, _ = normalize_cnpj_with_recovery(value)
    return cnpj


def is_cpf_like(value: str | None) -> bool:
    """Retorna True se o campo contiver sequência numérica com 11 dígitos (possível CPF)."""
    if not value:
        return False
    digits = "".join(ch for ch in value if ch.isdigit())
    return len(digits) == 11


def parse_decimal_br_or_en(raw: str | None) -> Decimal | None:
    """Converte número PT-BR (`1.234,56`) ou EN (`1234.56`) em `Decimal` finito."""
    if raw is None:
        return None
    cleaned = raw.strip().replace(" ", "")
    if not cleaned or cleaned.upper() in {"NA", "N/A", "NULL", "NONE", "-"}:
        return None
    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            normalized = cleaned.replace(".", "").replace(",", ".")
        else:
            normalized = cleaned.replace(",", "")
    elif "," in cleaned:
        normalized = cleaned.replace(",", ".")
    else:
        normalized = cleaned

    try:
        dec = Decimal(normalized)
    except InvalidOperation:
        return None
    if not dec.is_finite():
        return None
    return dec


def parse_iso_or_br_date(raw: str | None) -> date | None:
    """Converte data `YYYY-MM-DD` (ou prefixo ISO) ou `DD/MM/YYYY` em `datetime.date`."""
    if not raw:
        return None
    text = raw.strip()
    iso_match = _ISO_DATE_RE.match(text)
    if iso_match:
        try:
            return date(int(iso_match.group(1)), int(iso_match.group(2)), int(iso_match.group(3)))
        except ValueError:
            return None
    br_match = _BR_DATE_RE.match(text)
    if br_match:
        try:
            return date(int(br_match.group(3)), int(br_match.group(2)), int(br_match.group(1)))
        except ValueError:
            return None
    return None


def classify_unit(unit: str | None) -> str | None:
    """Classifica unidade ANEEL pela allowlist explícita (`[R$/]MWh`, `kWh`, `kW`, `MW`)."""
    compact = normalize_compact(unit or "")
    if compact in {"RMWH", "MWH"}:
        return "energy_mwh"
    if compact in {"RKWH", "KWH"}:
        return "energy_kwh"
    if compact in {"RKW", "KW"}:
        return "demand_kw"
    if compact in {"RMW", "MW"}:
        return "demand_mw"
    return None


def _round_decimal_to_int_checked(value: Decimal) -> tuple[int, bool]:
    rounded = value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(rounded), rounded != value


def encode_energy_to_int_checked(value: Decimal, unit: str | None = None) -> tuple[int, bool]:
    """Converte energia (`R$/MWh` ou `R$/kWh`) para `scale_energy=100000` e sinaliza rounding."""
    kind = classify_unit(unit)
    if kind == "energy_kwh":
        scaled = value * Decimal(SCALE_ENERGY)
    elif kind == "energy_mwh":
        # Padrão ANEEL em tarifas homologadas: R$/MWh -> x 100 = 10^-5 R$/kWh
        scaled = value * Decimal(SCALE_ENERGY // 1000)
    else:
        raise ValueError(f"Unidade de energia desconhecida ou inválida: {unit!r}")
    return _round_decimal_to_int_checked(scaled)


def encode_demand_to_int_checked(value: Decimal, unit: str | None = None) -> tuple[int, bool]:
    """Converte demanda (`R$/kW` ou `R$/MW`) para `scale_demand=100` e sinaliza rounding."""
    kind = classify_unit(unit)
    if kind == "demand_mw":
        scaled = value * Decimal(SCALE_DEMAND) / Decimal(1000)
    elif kind == "demand_kw":
        scaled = value * Decimal(SCALE_DEMAND)
    else:
        raise ValueError(f"Unidade de demanda desconhecida ou inválida: {unit!r}")
    return _round_decimal_to_int_checked(scaled)


def encode_energy_to_int(value: Decimal, unit: str | None = None) -> int:
    """Converte tarifa de energia (`R$/MWh` ou `R$/kWh`) para inteiro `scale_energy = 100000`."""
    encoded, _ = encode_energy_to_int_checked(value, unit)
    return encoded


def encode_demand_to_int(value: Decimal, unit: str | None = None) -> int:
    """Converte tarifa de demanda (`R$/kW` ou `R$/MW`) para inteiro `scale_demand = 100`."""
    encoded, _ = encode_demand_to_int_checked(value, unit)
    return encoded


def compute_median_int(values: Sequence[int]) -> int | None:
    """Calcula mediana exata em inteiro (`Decimal` `ROUND_HALF_UP`), sem usar `float`."""
    if not values:
        return None
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2 == 1:
        return ordered[mid]
    avg = (Decimal(ordered[mid - 1]) + Decimal(ordered[mid])) / Decimal(2)
    rounded, _ = _round_decimal_to_int_checked(avg)
    return rounded


def parse_hhmm_minutes(hhmm: str) -> int:
    """Converte `HH:MM` válido (00:00..23:59) em minutos desde 00:00."""
    match = _HHMM_RE.match(hhmm.strip())
    if not match:
        raise ValueError(f"Horário inválido (esperado HH:MM): {hhmm!r}")
    hour = int(match.group(1))
    minute = int(match.group(2))
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"Horário fora da faixa 00:00..23:59: {hhmm!r}")
    return hour * 60 + minute


def is_valid_peak_window(ponta_ini: str, ponta_fim: str) -> bool:
    """Valida se o intervalo semiaberto `[ponta_ini, ponta_fim)` tem exatamente 180 minutos."""
    try:
        ini = parse_hhmm_minutes(ponta_ini)
        fim = parse_hhmm_minutes(ponta_fim)
    except ValueError:
        return False
    duration = (fim - ini) % (24 * 60)
    return duration == 180


def load_postos_ponta(path: Path) -> list[PostoPontaEntry]:
    """Carrega e valida `etl/aneel/postos_ponta.json`."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or raw.get("schema_version") != 1:
        raise ValueError(f"Schema inválido em {path}: esperado schema_version=1.")
    items = raw.get("distribuidoras")
    if not isinstance(items, list):
        raise ValueError(f"Campo 'distribuidoras' ausente ou inválido em {path}.")

    entries: list[PostoPontaEntry] = []
    seen_slugs: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            raise ValueError(f"Entrada inválida em {path}: esperado objeto JSON.")
        slug = str(item.get("slug", "")).strip()
        if not slug or slug in seen_slugs:
            raise ValueError(f"Slug ausente ou duplicado em {path}: {slug!r}")
        seen_slugs.add(slug)

        status = str(item.get("status", "")).strip()
        if status not in VALID_PONTA_STATUSES:
            raise ValueError(f"Status inválido para '{slug}' em {path}: {status!r}")

        raw_cnpj = item.get("cnpj")
        cnpj: str | None = None
        if raw_cnpj is not None:
            cnpj = normalize_cnpj(str(raw_cnpj))
            if cnpj is None:
                raise ValueError(f"CNPJ inválido para '{slug}' em {path}: {raw_cnpj!r}")

        ponta_ini = str(item["ponta_ini"]).strip() if item.get("ponta_ini") is not None else None
        ponta_fim = str(item["ponta_fim"]).strip() if item.get("ponta_fim") is not None else None
        if (ponta_ini is None) != (ponta_fim is None):
            raise ValueError(f"Par ponta_ini/ponta_fim incompleto para '{slug}' em {path}.")
        if (
            ponta_ini is not None
            and ponta_fim is not None
            and not is_valid_peak_window(ponta_ini, ponta_fim)
        ):
            raise ValueError(
                f"Janela de ponta inválida para '{slug}' em {path}: "
                f"[{ponta_ini}, {ponta_fim}) (esperado 180 min semiabertos)."
            )

        inter_antes = item.get("inter_antes_min")
        inter_depois = item.get("inter_depois_min")
        for label, val in (("inter_antes_min", inter_antes), ("inter_depois_min", inter_depois)):
            if val is not None and (isinstance(val, bool) or not isinstance(val, int) or val < 0):
                raise ValueError(f"Campo '{label}' inválido para '{slug}' em {path}: {val!r}")

        raw_fonte_url = item.get("fonte_url")
        fonte_url: str | None = None
        if raw_fonte_url is not None:
            fonte_url = str(raw_fonte_url).strip()
            if not fonte_url.startswith("https://"):
                raise ValueError(
                    f"Campo 'fonte_url' deve usar https:// para '{slug}' em {path}: {fonte_url!r}"
                )

        raw_aliases = item.get("aliases", [])
        if not isinstance(raw_aliases, list) or not all(isinstance(a, str) for a in raw_aliases):
            raise ValueError(f"Campo 'aliases' inválido para '{slug}' em {path}.")

        entries.append(
            PostoPontaEntry(
                slug=slug,
                aliases=tuple(raw_aliases),
                cnpj=cnpj,
                ponta_ini=ponta_ini,
                ponta_fim=ponta_fim,
                inter_antes_min=inter_antes,
                inter_depois_min=inter_depois,
                reh_ref=str(item["reh_ref"]) if item.get("reh_ref") is not None else None,
                fonte=str(item["fonte"]) if item.get("fonte") is not None else None,
                fonte_url=fonte_url,
                status=status,
                nota=str(item["nota"]) if item.get("nota") is not None else None,
            )
        )
    return entries


def canonical_json_bytes(payload: dict[str, Any]) -> bytes:
    """Serializa payload JSON de forma determinística e compacta."""
    return json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


SEMANTIC_PAYLOAD_KEYS: tuple[str, ...] = (
    "schema_version",
    "dataset",
    "scale_energy",
    "scale_demand",
    "bandeiras_ref",
    "irrigacao_descontos_art186",
    "resumo_nacional",
    "distribuidoras",
)


def compute_semantic_sha256(payload: dict[str, Any]) -> str:
    """Calcula SHA-256 canônico apenas sobre campos semânticos estáveis."""
    semantic = {k: payload[k] for k in SEMANTIC_PAYLOAD_KEYS if k in payload}
    return hashlib.sha256(canonical_json_bytes(semantic)).hexdigest()


__all__ = [
    "ANEEL_ALLOWED_HOSTS",
    "ANEEL_CKAN_BASE_URL",
    "ARCHIVE_FILENAME",
    "BANDEIRAS_REF",
    "COMPONENTES_PACKAGE_ID",
    "DATASET_NAME",
    "DEFAULT_FIO_B_TUSD_DEN",
    "DEFAULT_FIO_B_TUSD_NUM",
    "DEFAULT_MAX_ARCHIVE_BYTES",
    "DEFAULT_MAX_MISSING_B1_RATIO",
    "DEFAULT_MEDIAN_B1_TOTAL_MAX",
    "DEFAULT_MEDIAN_B1_TOTAL_MIN",
    "DEFAULT_MIN_DISTRIBUIDORAS",
    "INDQUAL_PACKAGE_ID",
    "IRRIGACAO_DESCONTOS_ART186",
    "JSON_FILENAME",
    "PDD_PACKAGE_ID",
    "SCALE_DEMAND",
    "SCALE_ENERGY",
    "SCHEMA_VERSION",
    "SEMANTIC_PAYLOAD_KEYS",
    "TARIFAS_PACKAGE_ID",
    "TOP_20_CONCESSIONARIAS",
    "VALID_PONTA_STATUSES",
    "VALID_UFS",
    "PostoPontaEntry",
    "canonical_json_bytes",
    "classify_unit",
    "compute_median_int",
    "compute_semantic_sha256",
    "encode_demand_to_int",
    "encode_demand_to_int_checked",
    "encode_energy_to_int",
    "encode_energy_to_int_checked",
    "is_cpf_like",
    "is_valid_peak_window",
    "load_postos_ponta",
    "normalize_cnpj",
    "normalize_cnpj_with_recovery",
    "normalize_compact",
    "normalize_text",
    "parse_decimal_br_or_en",
    "parse_hhmm_minutes",
    "parse_iso_or_br_date",
]
