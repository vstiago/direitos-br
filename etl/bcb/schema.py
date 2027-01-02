"""Schema `bcb-credito-v1`, constantes SGS/RDR e codificação inteira sem float."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, Literal

SCHEMA_VERSION = 1
DATASET_NAME = "bcb-credito"
JSON_FILENAME = "bcb-credito.v1.json"
ARCHIVE_FILENAME = "bcb-credito.v1.json.gz"

SCALE_RATE_BPS = 100  # 10^-2 p.p. (ex.: 1,97% -> 197)
SCALE_INDEX_X100 = 100  # índice RDR x 100 (ex.: 5,98 -> 598)

DEFAULT_MAX_ARCHIVE_BYTES = 150_000
DEFAULT_MIN_MONTHS = 180
DEFAULT_MIN_RDR_INSTITUICOES = 50
DEFAULT_MAX_MISSING_RECENT_RATIO = Decimal("0.05")
DEFAULT_MAX_RATE_AM_BPS = 3500  # 35,00% a.m.
START_YM = "2011-03"
RDR_QUARTERS_KEEP = 4

BCB_ALLOWED_HOSTS: tuple[str, ...] = ("api.bcb.gov.br", "www3.bcb.gov.br")
SGS_BASE_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados"
RDR_LIST_URL = "https://www3.bcb.gov.br/rdrweb/rest/ext/ranking"
RDR_FILE_URL = "https://www3.bcb.gov.br/rdrweb/rest/ext/ranking/arquivo"

TipoAmortizacao = Literal["price_prefixado", "rotativo"]


@dataclass(frozen=True)
class SgsModalidadeSpec:
    slug: str
    label: str
    sgs_am: int
    sgs_aa: int
    tipo_amortizacao: TipoAmortizacao


SGS_MODALIDADES: tuple[SgsModalidadeSpec, ...] = (
    SgsModalidadeSpec(
        slug="veiculos_pf",
        label="Aquisição de veículos (PF)",
        sgs_am=25471,
        sgs_aa=20749,
        tipo_amortizacao="price_prefixado",
    ),
    SgsModalidadeSpec(
        slug="outros_bens_pf",
        label="Aquisição de outros bens / crediário (PF)",
        sgs_am=25472,
        sgs_aa=20750,
        tipo_amortizacao="price_prefixado",
    ),
    SgsModalidadeSpec(
        slug="pessoal_nao_consignado",
        label="Crédito pessoal não consignado (PF)",
        sgs_am=25464,
        sgs_aa=20742,
        tipo_amortizacao="price_prefixado",
    ),
    SgsModalidadeSpec(
        slug="composicao_dividas",
        label="Crédito pessoal — composição de dívidas (PF)",
        sgs_am=25465,
        sgs_aa=20743,
        tipo_amortizacao="price_prefixado",
    ),
    SgsModalidadeSpec(
        slug="consignado_inss",
        label="Crédito consignado — INSS (aposentados e pensionistas)",
        sgs_am=25468,
        sgs_aa=20746,
        tipo_amortizacao="price_prefixado",
    ),
    SgsModalidadeSpec(
        slug="consignado_publico",
        label="Crédito consignado — setor público",
        sgs_am=25467,
        sgs_aa=20745,
        tipo_amortizacao="price_prefixado",
    ),
    SgsModalidadeSpec(
        slug="consignado_privado",
        label="Crédito consignado — setor privado (CLT)",
        sgs_am=25466,
        sgs_aa=20744,
        tipo_amortizacao="price_prefixado",
    ),
    SgsModalidadeSpec(
        slug="cheque_especial",
        label="Cheque especial (PF)",
        sgs_am=25463,
        sgs_aa=20741,
        tipo_amortizacao="rotativo",
    ),
    SgsModalidadeSpec(
        slug="cartao_rotativo",
        label="Cartão de crédito rotativo (PF)",
        sgs_am=25477,
        sgs_aa=22022,
        tipo_amortizacao="rotativo",
    ),
    SgsModalidadeSpec(
        slug="cartao_parcelado",
        label="Cartão de crédito parcelado (PF)",
        sgs_am=25478,
        sgs_aa=22023,
        tipo_amortizacao="price_prefixado",
    ),
)

SGS_MODALIDADES_BY_SLUG: dict[str, SgsModalidadeSpec] = {m.slug: m for m in SGS_MODALIDADES}

CONSUMIDOR_GOV_ALLOWED_HOSTS: tuple[str, ...] = ("www.consumidor.gov.br",)
CONSUMIDOR_GOV_RANKING_URL = "https://www.consumidor.gov.br/pages/indicador/ranking/listar.json"
CONSUMIDOR_GOV_PERIODO_DIAS = 365
CONSUMIDOR_GOV_SEGMENTOS: tuple[tuple[str, str], ...] = (
    ("5", "bancos_financeiras_cartoes"),
    ("10", "pagamentos_eletronicos"),
)
CONSUMIDOR_GOV_METRICAS: tuple[str, ...] = ("solucao", "satisfacao", "prazo", "respondidas")
DEFAULT_MIN_CONSUMIDOR_GOV_EMPRESAS = 150

# Aliases curados para melhorar busca por nome comercial/apelido no BCB RDR e Consumidor.gov.br.
CURATED_BANK_ALIASES: dict[str, tuple[str, ...]] = {
    "ITAU": ("ITAU UNIBANCO", "ITAUCARD", "CREDICARD", "HIPERCARD", "ITAU CONSIGNADO"),
    "BB": ("BANCO DO BRASIL", "BB", "OUROCARD"),
    "BANCO DO BRASIL": ("BB", "OUROCARD"),
    "CAIXA ECONOMICA FEDERAL": ("CAIXA", "CEF", "CAIXA TEM"),
    "BRADESCO": ("BRADESCO", "BRADESCARD", "NEXT", "BANCO BRADESCO"),
    "SANTANDER": ("SANTANDER", "GETNET", "AYMORE"),
    "NU": ("NUBANK", "NU PAGAMENTOS", "NU FINANCEIRA"),
    "NUBANK": ("NU", "NU FINANCEIRA", "NU PAGAMENTOS"),
    "INTER": ("BANCO INTER", "INTER"),
    "C6": ("C6 BANK", "BANCO C6"),
    "C6 BANK": ("C6", "BANCO C6"),
    "BTG PACTUAL": ("BTG", "BANCO PAN", "BTG PACTUAL"),
    "PAN": ("BANCO PAN",),
    "BMG": ("BANCO BMG", "BMG"),
    "SAFRA": ("BANCO SAFRA", "SAFRA"),
    "PICPAY": ("PICPAY", "BANCO ORIGINAL"),
    "MERCADO PAGO": ("MERCADO PAGO", "MERCADOLIVRE"),
    "PAGBANK": ("PAGBANK", "PAGSEGURO"),
    "PAGSEGURO": ("PAGBANK",),
    "SICOOB": ("SICOOB", "BANCOOB"),
    "SICREDI": ("SICREDI",),
    "BV": ("BV FINANCEIRA", "BANCO BV", "VOTORANTIM"),
    "XP": ("XP INVESTIMENTOS", "BANCO XP"),
    "NEON": ("NEON", "NEON PAGAMENTOS"),
}

REQUIRED_RETAIL_BANKS: tuple[str, ...] = ("ITAU", "BRADESCO", "SANTANDER", "CAIXA", "BB")
REQUIRED_CONSUMIDOR_GOV_BANKS: tuple[str, ...] = (
    "ITAU",
    "BRADESCO",
    "SANTANDER",
    "CAIXA",
    "BANCO DO BRASIL",
    "NUBANK",
)

_YM_RE = re.compile(r"^([0-9]{4})-(0[1-9]|1[0-2])$")
_CONGLOM_SUFFIX_RE = re.compile(r"\s*\(CONGLOMERADO\)\s*$", re.IGNORECASE)
_SPACE_RE = re.compile(r"\s+")
_CNPJ8_RE = re.compile(r"^[0-9]{8}$")


def normalize_text(raw: str) -> str:
    """Remove acentos, colapsa espaços e converte para maiúsculas ASCII."""
    nfd = unicodedata.normalize("NFD", raw or "")
    stripped = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    return _SPACE_RE.sub(" ", stripped.upper()).strip()


def normalize_institution_key(nome: str) -> str:
    """Normaliza nome de instituição/conglomerado para chave de agregação entre trimestres."""
    cleaned = _CONGLOM_SUFFIX_RE.sub("", normalize_text(nome))
    return _SPACE_RE.sub(" ", cleaned).strip()


def normalize_cnpj8(raw: str | None) -> str | None:
    """Extrai os 8 primeiros dígitos do CNPJ IF ou retorna None quando ausente/em branco."""
    if not raw:
        return None
    digits = "".join(ch for ch in raw if ch.isdigit())
    if not digits:
        return None
    if len(digits) <= 8:
        padded = digits.zfill(8)
        return padded if _CNPJ8_RE.match(padded) else None
    prefix = digits[:8]
    return prefix if _CNPJ8_RE.match(prefix) else None


_ALIAS_SEGMENT_RE = re.compile(r"[/,;()\-]+")


def resolve_curated_aliases(nome: str) -> list[str]:
    """Retorna aliases curados correspondentes ao nome normalizado (suporta `/` e pontuação)."""
    key = normalize_institution_key(nome)
    segments = [seg.strip() for seg in _ALIAS_SEGMENT_RE.split(key) if seg.strip()]
    padded_segments = [f" {seg} " for seg in segments]
    aliases: list[str] = []
    for match_key, extra in CURATED_BANK_ALIASES.items():
        matched = any(
            seg == match_key or f" {match_key} " in padded
            for seg, padded in zip(segments, padded_segments, strict=True)
        )
        if matched:
            for item in extra:
                norm_item = normalize_text(item)
                if norm_item and norm_item != key and norm_item not in aliases:
                    aliases.append(norm_item)
    return aliases


def parse_ym(ym: str) -> tuple[int, int]:
    """Converte 'YYYY-MM' em (ano, mês) validando formato."""
    m = _YM_RE.match(ym.strip())
    if not m:
        raise ValueError(f"Ano-mês inválido: {ym!r} (esperado YYYY-MM).")
    return int(m.group(1)), int(m.group(2))


def ym_to_index(ym: str, start_ym: str = START_YM) -> int:
    """Offset mensal 0-based em relação a `start_ym`."""
    y, m = parse_ym(ym)
    sy, sm = parse_ym(start_ym)
    return (y - sy) * 12 + (m - sm)


def index_to_ym(idx: int, start_ym: str = START_YM) -> str:
    """Converte offset mensal 0-based em 'YYYY-MM'."""
    sy, sm = parse_ym(start_ym)
    total = sy * 12 + (sm - 1) + idx
    y, m0 = divmod(total, 12)
    return f"{y:04d}-{m0 + 1:02d}"


def decimal_to_scaled_int(raw: str | Decimal, scale: int) -> int:
    """Converte string numérica (ponto ou vírgula decimal) em inteiro de ponto fixo."""
    if isinstance(raw, Decimal):
        val = raw
    else:
        txt = raw.strip()
        if not txt:
            raise ValueError("Valor numérico vazio.")
        if "," in txt and "." in txt:
            txt = txt.replace(".", "").replace(",", ".")
        elif "," in txt:
            txt = txt.replace(",", ".")
        try:
            val = Decimal(txt)
        except InvalidOperation as exc:
            raise ValueError(f"Valor numérico inválido: {raw!r}.") from exc
    if not val.is_finite():
        raise ValueError(f"Valor numérico não finito: {raw!r}.")
    scaled = (val * Decimal(scale)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(scaled)


def parse_optional_scaled_int(raw: str | None, scale: int) -> int | None:
    """Converte string opcional em inteiro escalado (retorna None se vazia/traço)."""
    if raw is None:
        return None
    txt = raw.strip()
    if not txt or txt in {"-", "\u2013", "—", "N/A", "null"}:
        return None
    return decimal_to_scaled_int(txt, scale)


def parse_nonneg_int(raw: str | None) -> int:
    """Converte contador inteiro não-negativo (removendo separadores de milhar)."""
    if raw is None:
        return 0
    txt = raw.strip().replace(".", "").replace(" ", "")
    if not txt or txt in {"-", "\u2013", "—"}:
        return 0
    if "," in txt:
        val = decimal_to_scaled_int(txt, 1)
        if val < 0:
            raise ValueError(f"Inteiro negativo não permitido: {raw!r}.")
        return val
    if not txt.isdigit():
        raise ValueError(f"Inteiro inválido: {raw!r}.")
    return int(txt)


def compute_semantic_sha256(payload: dict[str, Any]) -> str:
    """SHA-256 determinístico do conteúdo semântico (ignorando campos de data/build)."""
    cg_raw = payload.get("consumidor_gov_opcional")
    if isinstance(cg_raw, dict):
        cg_semantic: dict[str, Any] | None = {k: v for k, v in cg_raw.items() if k != "coleta_em"}
    else:
        cg_semantic = None
    semantic = {
        "schema_version": payload["schema_version"],
        "dataset": payload["dataset"],
        "license": payload["license"],
        "scale_rate_bps": payload["scale_rate_bps"],
        "scale_index_x100": payload["scale_index_x100"],
        "sgs": payload["sgs"],
        "rdr": payload["rdr"],
        "consumidor_gov_opcional": cg_semantic,
    }
    raw = json.dumps(semantic, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return hashlib.sha256(raw).hexdigest()


__all__ = [
    "ARCHIVE_FILENAME",
    "BCB_ALLOWED_HOSTS",
    "CONSUMIDOR_GOV_ALLOWED_HOSTS",
    "CONSUMIDOR_GOV_METRICAS",
    "CONSUMIDOR_GOV_PERIODO_DIAS",
    "CONSUMIDOR_GOV_RANKING_URL",
    "CONSUMIDOR_GOV_SEGMENTOS",
    "CURATED_BANK_ALIASES",
    "DATASET_NAME",
    "DEFAULT_MAX_ARCHIVE_BYTES",
    "DEFAULT_MAX_MISSING_RECENT_RATIO",
    "DEFAULT_MAX_RATE_AM_BPS",
    "DEFAULT_MIN_CONSUMIDOR_GOV_EMPRESAS",
    "DEFAULT_MIN_MONTHS",
    "DEFAULT_MIN_RDR_INSTITUICOES",
    "JSON_FILENAME",
    "RDR_FILE_URL",
    "RDR_LIST_URL",
    "RDR_QUARTERS_KEEP",
    "REQUIRED_CONSUMIDOR_GOV_BANKS",
    "REQUIRED_RETAIL_BANKS",
    "SCALE_INDEX_X100",
    "SCALE_RATE_BPS",
    "SCHEMA_VERSION",
    "SGS_BASE_URL",
    "SGS_MODALIDADES",
    "SGS_MODALIDADES_BY_SLUG",
    "START_YM",
    "SgsModalidadeSpec",
    "TipoAmortizacao",
    "compute_semantic_sha256",
    "decimal_to_scaled_int",
    "index_to_ym",
    "normalize_cnpj8",
    "normalize_institution_key",
    "normalize_text",
    "parse_nonneg_int",
    "parse_optional_scaled_int",
    "parse_ym",
    "resolve_curated_aliases",
    "ym_to_index",
]
