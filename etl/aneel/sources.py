"""Ingestão segura (CKAN / streaming CSV / Parquet híbrido) para o ETL ANEEL."""

from __future__ import annotations

import csv
import hashlib
import importlib
import importlib.util
import io
import json
import os
import re
import sys
import tempfile
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from urllib.parse import quote, urljoin, urlparse

import httpx
from ecobr_core.snapshots import assert_safe_https_url

from etl.aneel.schema import (
    ANEEL_ALLOWED_HOSTS,
    ANEEL_CKAN_BASE_URL,
    VALID_UFS,
    classify_unit,
    is_cpf_like,
    normalize_cnpj_with_recovery,
    normalize_compact,
    normalize_text,
    parse_decimal_br_or_en,
    parse_iso_or_br_date,
)

_PACKAGE_ID_RE = re.compile(r"^[a-zA-Z0-9-]+$")
_MAX_CKAN_JSON_BYTES = 10 * 1024 * 1024  # 10 MiB
_PLACEHOLDER_SIGLAS: frozenset[str] = frozenset({"NAO INFORMADO", "NAO SE APLICA", "NA", "N A"})
_PLACEHOLDER_CNPJS: frozenset[str] = frozenset(
    {"-", "N/A", "NA", "N A", "NULL", "NAO INFORMADO", "NAO SE APLICA"}
)


def _is_empty_cnpj_placeholder(raw_cnpj: str) -> bool:
    stripped = raw_cnpj.strip()
    if not stripped:
        return True
    if stripped == "-":
        return True
    return normalize_text(stripped) in _PLACEHOLDER_CNPJS


@dataclass
class ParseStats:
    """Contadores auditáveis de qualidade/descarte na ingestão."""

    dropped_invalid_value_count: int = 0
    dropped_unknown_unit_count: int = 0
    dropped_pii_count: int = 0
    cnpj_leading_zero_recovered_count: int = 0
    componentes_has_acessante_col: bool | None = None


csv.field_size_limit(min(sys.maxsize, 10_000_000))

_REDIRECT_STATUSES: frozenset[int] = frozenset({301, 302, 303, 307, 308})
_MAX_REDIRECTS = 5
_MAX_DOWNLOAD_BYTES = 2 * 1024 * 1024 * 1024  # 2 GiB (CSV anual ~811 MiB)
_MAX_INSPECT_VALUES = 200

# Aliases de colunas (de-para entre tarifas-distribuidoras e componentes-tarifarias)
TARIFA_COL_ALIASES: dict[str, tuple[str, ...]] = {
    "geracao": ("DATGERACAOCONJUNTODADOS",),
    "reh": ("DSCRESOLUCAOHOMOLOGATORIA", "DSCREH", "NUMREH"),
    "sigla": ("SIGAGENTE", "SIGNOMEAGENTE", "SIGDISTRIBUIDORA", "NOMAGENTE"),
    "cnpj": ("NUMCNPJDISTRIBUIDORA", "NUMCPFCNPJ", "NUMCNPJ"),
    "inicio": ("DATINICIOVIGENCIA", "DATINICIO"),
    "fim": ("DATFIMVIGENCIA", "DATFIM"),
    "base": ("DSCBASETARIFARIA", "BASETARIFARIA"),
    "subgrupo": ("DSCSUBGRUPO", "DSCSUBGRUPOTARIFARIO", "SUBGRUPO"),
    "modalidade": ("DSCMODALIDADETARIFARIA", "MODALIDADETARIFARIA"),
    "classe": ("DSCCLASSE", "DSCCLASSECONSUMIDOR"),
    "subclasse": ("DSCSUBCLASSE", "DSCSUBCLASSECONSUMIDOR"),
    "detalhe": ("DSCDETALHE", "DSCDETALHECONSUMIDOR", "DSCDETALHETARIFARIO"),
    "posto": ("NOMPOSTOTARIFARIO", "DSCPOSTOTARIFARIO", "POSTOTARIFARIO"),
    "unidade": ("DSCUNIDADETERCIARIA", "DSCUNIDADE", "DSCUNIDADEMEDIDA"),
    "acessante": ("SIGAGENTEACESSANTE", "SIGNOMEAGENTEACESSANTE"),
    "tusd": ("VLRTUSD",),
    "te": ("VLRTE",),
    "componente": ("DSCCOMPONENTETARIFARIO", "DSCCOMPONENTE"),
    "valor_componente": ("VLRCOMPONENTETARIFARIO", "VLRCOMPONENTE"),
}

INDQUAL_COL_ALIASES: dict[str, tuple[str, ...]] = {
    "cnpj": ("NUMCNPJDISTRIBUIDORA", "NUMCPFCNPJ", "NUMCNPJ"),
    "sigla": ("SIGAGENTE", "SIGNOMEAGENTE", "SIGDISTRIBUIDORA", "NOMAGENTE"),
    "uf": ("SIGUF", "SG_UF", "UF", "DSCUF", "SIGLAUF"),
}

# Allowlist explícita e auditável para Fio B e CDE (comparação após `normalize_compact`).
FIO_B_EXACT_TOKENS: frozenset[str] = frozenset({"TUSDFIOB"})
CDE_EXACT_TOKENS: dict[str, str] = {
    "TUSDCDE": "TUSD",
    "TECDE": "TE",
}
CDE_VARIANT_TOKENS: dict[str, str] = {
    "TUSDCDEGD": "TUSD",
    "TUSDCDEENERGIA": "TUSD",
    "TUSDCDEENERGIAEXCEDENTE": "TUSD",
    "TUSDCDEBAIXARENDA": "TUSD",
    "TUSDCDECOVID": "TUSD",
    "TUSDCDEESCASSEZ": "TUSD",
    "TUSDCDEESCASSEZHIDRICA": "TUSD",
    "TUSDCDESC": "TUSD",
    "TUSDCDETRANSPORTES": "TUSD",
    "TECDECOVID": "TE",
    "TECDEELET": "TE",
    "TECDEESCASSEZ": "TE",
    "TECDEESCASSEZHIDRICA": "TE",
    "TECDEBAIXARENDA": "TE",
    "TECDEGD": "TE",
}


@dataclass(frozen=True)
class CkanResource:
    """Metadados relevantes de um recurso retornado por CKAN `package_show`."""

    resource_id: str
    name: str
    format: str
    url: str
    last_modified: datetime | None
    size: int | None


@dataclass(frozen=True)
class TarifaRow:
    """Linha normalizada e filtrada de `tarifas-distribuidoras-energia-eletrica`."""

    cnpj: str | None
    sigla: str
    reh: str
    inicio: date
    fim: date | None
    subgrupo: str
    modalidade: str
    classe: str
    subclasse: str
    detalhe: str
    posto: str
    unidade: str
    tusd: Decimal
    te: Decimal


@dataclass(frozen=True)
class ComponenteRow:
    """Linha normalizada de `componentes-tarifarias` relevante para Fio B ou CDE."""

    cnpj: str | None
    sigla: str
    reh: str
    inicio: date
    fim: date | None
    subgrupo: str
    modalidade: str
    classe: str
    subclasse: str
    detalhe: str
    posto: str
    unidade: str
    componente_raw: str
    valor: Decimal


@dataclass
class SchemaInspector:
    """Coletor diagnóstico de cabeçalhos e valores distintos (`--inspect-schema`)."""

    headers: dict[str, list[str]] = field(default_factory=dict)
    distinct: dict[str, set[str]] = field(default_factory=dict)
    truncated: set[str] = field(default_factory=set)

    def record_headers(self, source_name: str, fieldnames: Sequence[str]) -> None:
        self.headers[source_name] = list(fieldnames)

    def record_value(self, field_key: str, value: str | None) -> None:
        if value is None:
            return
        cleaned = value.strip()
        if not cleaned:
            return
        bucket = self.distinct.setdefault(field_key, set())
        if len(bucket) < _MAX_INSPECT_VALUES:
            bucket.add(cleaned)
        elif cleaned not in bucket:
            self.truncated.add(field_key)

    def to_dict(self) -> dict[str, Any]:
        return {
            "headers": self.headers,
            "distinct_values": {k: sorted(v) for k, v in sorted(self.distinct.items())},
            "truncated_fields": sorted(self.truncated),
        }


def is_pyarrow_available() -> bool:
    """Indica se `pyarrow.parquet` está disponível no ambiente atual."""
    return importlib.util.find_spec("pyarrow.parquet") is not None


def _parse_ckan_timestamp(raw: Any) -> datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    text = raw.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        parsed_date = parse_iso_or_br_date(text)
        if parsed_date is None:
            return None
        return datetime(parsed_date.year, parsed_date.month, parsed_date.day, tzinfo=UTC)
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def should_use_parquet(
    *,
    year: int,
    as_of: date,
    parquet_last_modified: datetime | None,
    csv_last_modified: datetime | None,
    pyarrow_available: bool,
    max_lag_days: int = 7,
) -> bool:
    """Decide se Parquet pode ser usado em `componentes-tarifarias` sem defasagem excessiva."""
    if not pyarrow_available:
        return False
    if year < as_of.year:
        return True
    if parquet_last_modified is None or csv_last_modified is None:
        return False
    lag_seconds = (csv_last_modified - parquet_last_modified).total_seconds()
    return lag_seconds <= max_lag_days * 86_400


def fetch_ckan_resources(
    package_id: str,
    *,
    client: httpx.Client | None = None,
    allowed_hosts: tuple[str, ...] = ANEEL_ALLOWED_HOSTS,
    timeout: float = 30.0,
) -> list[CkanResource]:
    """Consulta `package_show` na API CKAN da ANEEL com validação estrita de URL HTTPS."""
    if not _PACKAGE_ID_RE.match(package_id):
        raise ValueError(f"package_id CKAN inválido: {package_id!r}")
    url = assert_safe_https_url(
        f"{ANEEL_CKAN_BASE_URL}?id={quote(package_id, safe='')}",
        allowed_hosts=allowed_hosts,
    )
    own_client = client is None
    active_client = httpx.Client(timeout=timeout, follow_redirects=False) if own_client else client
    assert active_client is not None
    current_url = url
    try:
        payload: Any = None
        for hop in range(_MAX_REDIRECTS + 1):
            with active_client.stream(
                "GET",
                current_url,
                follow_redirects=False,
                headers={"User-Agent": "direitos-br-etl-aneel/1.0"},
            ) as resp:
                if resp.status_code in _REDIRECT_STATUSES:
                    if hop >= _MAX_REDIRECTS:
                        raise ValueError(
                            f"Limite de redirects ({_MAX_REDIRECTS}) excedido para {current_url}."
                        )
                    location = resp.headers.get("location")
                    if not location:
                        raise ValueError(
                            f"Redirect HTTP {resp.status_code} sem Location em {current_url}."
                        )
                    current_url = assert_safe_https_url(
                        urljoin(current_url, location),
                        allowed_hosts=allowed_hosts,
                    )
                    continue
                resp.raise_for_status()
                chunks: list[bytes] = []
                total = 0
                for chunk in resp.iter_bytes(chunk_size=65_536):
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > _MAX_CKAN_JSON_BYTES:
                        raise ValueError(
                            f"Resposta CKAN excedeu limite de {_MAX_CKAN_JSON_BYTES} bytes."
                        )
                    chunks.append(chunk)
                payload = json.loads(b"".join(chunks).decode("utf-8"))
                break
    finally:
        if own_client:
            active_client.close()

    if not isinstance(payload, dict) or not payload.get("success"):
        raise RuntimeError(f"Resposta CKAN inválida para package '{package_id}'.")
    result = payload.get("result")
    if not isinstance(result, dict):
        raise RuntimeError(f"Campo 'result' ausente no CKAN para package '{package_id}'.")
    raw_resources = result.get("resources")
    if not isinstance(raw_resources, list):
        raise RuntimeError(f"Campo 'resources' ausente no CKAN para package '{package_id}'.")

    resources: list[CkanResource] = []
    for item in raw_resources:
        if not isinstance(item, dict):
            continue
        raw_url = str(item.get("url", "")).strip()
        if not raw_url:
            continue
        raw_size = item.get("size")
        size = (
            int(raw_size) if isinstance(raw_size, int) and not isinstance(raw_size, bool) else None
        )
        resources.append(
            CkanResource(
                resource_id=str(item.get("id", "")).strip(),
                name=str(item.get("name", "")).strip(),
                format=str(item.get("format", "")).strip().upper(),
                url=raw_url,
                last_modified=_parse_ckan_timestamp(
                    item.get("last_modified") or item.get("created")
                ),
                size=size,
            )
        )
    return resources


def download_file_safe(
    url: str,
    dest: Path,
    *,
    client: httpx.Client | None = None,
    allowed_hosts: tuple[str, ...] = ANEEL_ALLOWED_HOSTS,
    max_bytes: int = _MAX_DOWNLOAD_BYTES,
    max_redirects: int = _MAX_REDIRECTS,
    timeout: float = 180.0,
) -> str:
    """Baixa arquivo via streaming validando HTTPS/host em cada redirect e retorna SHA-256."""
    current_url = assert_safe_https_url(url, allowed_hosts=allowed_hosts)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=dest.parent,
        prefix=f"{dest.name}.",
        suffix=".part",
        delete=False,
    ) as tmp_fh:
        tmp_path = Path(tmp_fh.name)

    own_client = client is None
    active_client = httpx.Client(timeout=timeout, follow_redirects=False) if own_client else client
    assert active_client is not None
    try:
        for hop in range(max_redirects + 1):
            with active_client.stream(
                "GET",
                current_url,
                follow_redirects=False,
                headers={"User-Agent": "direitos-br-etl-aneel/1.0"},
            ) as resp:
                if resp.status_code in _REDIRECT_STATUSES:
                    if hop >= max_redirects:
                        raise ValueError(
                            f"Limite de redirects ({max_redirects}) excedido para {current_url}."
                        )
                    location = resp.headers.get("location")
                    if not location:
                        raise ValueError(
                            f"Redirect HTTP {resp.status_code} sem Location em {current_url}."
                        )
                    current_url = assert_safe_https_url(
                        urljoin(current_url, location),
                        allowed_hosts=allowed_hosts,
                    )
                    continue

                resp.raise_for_status()
                digest = hashlib.sha256()
                total = 0
                with tmp_path.open("wb") as out_fh:
                    for chunk in resp.iter_bytes(chunk_size=1_048_576):
                        if not chunk:
                            continue
                        total += len(chunk)
                        if total > max_bytes:
                            raise ValueError(
                                f"Download excedeu limite de {max_bytes} bytes em {current_url}."
                            )
                        out_fh.write(chunk)
                        digest.update(chunk)
                os.replace(tmp_path, dest)
                return digest.hexdigest()
        raise ValueError(f"Limite de redirects ({max_redirects}) excedido para {url}.")
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    finally:
        if own_client:
            active_client.close()


def detect_encoding_and_delimiter(path: Path) -> tuple[str, str]:
    """Detecta encoding (`utf-8-sig`/`utf-8`/`cp1252`/`latin-1`) e delimitador (`;` ou `,`)."""
    with path.open("rb") as fh:
        raw_head = fh.read(32_768)
    selected_encoding = "latin-1"
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            raw_head.decode(encoding)
            selected_encoding = encoding
            break
        except UnicodeDecodeError:
            continue
    first_lines = raw_head.decode(selected_encoding, errors="replace").splitlines()[:1]
    header = first_lines[0] if first_lines else ""
    delimiter = ";" if header.count(";") >= header.count(",") else ","
    return selected_encoding, delimiter


def _build_fieldmap(fieldnames: Sequence[str]) -> dict[str, str]:
    return {normalize_compact(name): name for name in fieldnames}


def _resolve_col(fieldmap: dict[str, str], aliases: Sequence[str]) -> str | None:
    for alias in aliases:
        compact = normalize_compact(alias)
        if compact in fieldmap:
            return fieldmap[compact]
    return None


def _get_cell(row: dict[str, Any], col: str | None) -> str:
    if col is None:
        return ""
    val = row.get(col)
    if val is None:
        return ""
    return str(val).strip()


def _iter_csv_dicts(path: Path) -> tuple[list[str], Iterator[dict[str, str]]]:
    encoding, delimiter = detect_encoding_and_delimiter(path)
    fh = path.open("r", encoding=encoding, newline="", errors="replace")
    try:
        wrapper: io.TextIOBase = fh
        reader = csv.DictReader(wrapper, delimiter=delimiter)
        fieldnames = list(reader.fieldnames or [])
    except Exception:
        fh.close()
        raise

    def _gen() -> Iterator[dict[str, str]]:
        try:
            yield from reader
        finally:
            fh.close()

    return fieldnames, _gen()


def _iter_parquet_dicts(
    path: Path,
    wanted_aliases: Iterable[str],
) -> tuple[list[str], Iterator[dict[str, Any]]]:
    pq = importlib.import_module("pyarrow.parquet")

    pf = pq.ParquetFile(path)
    try:
        all_columns: list[str] = list(pf.schema.names)
        fieldmap = _build_fieldmap(all_columns)
        wanted_compact = {normalize_compact(a) for a in wanted_aliases}
        selected_cols = [col for compact, col in fieldmap.items() if compact in wanted_compact]
        read_cols = selected_cols if selected_cols else None
    except Exception:
        close_fn = getattr(pf, "close", None)
        if callable(close_fn):
            close_fn()
        raise

    def _gen() -> Iterator[dict[str, Any]]:
        try:
            for batch in pf.iter_batches(batch_size=50_000, columns=read_cols):
                batch_dict: dict[str, list[Any]] = batch.to_pydict()
                col_names = list(batch_dict.keys())
                if not col_names:
                    continue
                num_rows = len(batch_dict[col_names[0]])
                for idx in range(num_rows):
                    yield {name: batch_dict[name][idx] for name in col_names}
        finally:
            close_fn = getattr(pf, "close", None)
            if callable(close_fn):
                close_fn()

    return all_columns, _gen()


def classify_component(raw_name: str) -> tuple[str | None, str | None, bool]:
    """Classifica rótulo `DscComponenteTarifario`.

    Retorna `(familia, grupo_exato_ou_variante, eh_exato)`:
    - `familia`: `"FIO_B"`, `"CDE_TUSD"`, `"CDE_TE"` ou `None`.
    - `eh_exato`: `True` para `TUSD_CDE` / `TE_CDE` (evita dupla contagem com subcomponentes).
    """
    token = normalize_compact(raw_name)
    if not token or "SUBTOTAL" in token or token == "TOTAL":
        return None, None, False
    if token in FIO_B_EXACT_TOKENS:
        return "FIO_B", token, True
    if token in CDE_EXACT_TOKENS:
        side = CDE_EXACT_TOKENS[token]
        return f"CDE_{side}", token, True
    if token in CDE_VARIANT_TOKENS:
        side = CDE_VARIANT_TOKENS[token]
        return f"CDE_{side}", token, False
    return None, None, False


def _require_columns(
    source_label: str,
    cols: dict[str, str | None],
    required_keys: Sequence[str],
    *,
    require_agent_id: bool = True,
) -> None:
    missing = [key for key in required_keys if cols.get(key) is None]
    if require_agent_id and cols.get("sigla") is None and cols.get("cnpj") is None:
        missing.append("sigla|cnpj")
    if missing:
        raise ValueError(f"Colunas obrigatórias ausentes em {source_label}: {', '.join(missing)}.")


def _is_tarifa_aplicacao(raw_base: str) -> bool:
    return normalize_text(raw_base) == "TARIFA DE APLICACAO"


def _is_acessante_na(raw_acessante: str) -> bool:
    norm = normalize_text(raw_acessante)
    # Em tarifas-distribuidoras ANEEL, célula vazia ou "Não se aplica" significa sem acessante;
    # qualquer nome de cooperativa/acessante é estritamente rejeitado.
    return norm in {"", "NAO SE APLICA", "NA", "N A"}


def parse_tarifas_file(
    path: Path,
    *,
    inspector: SchemaInspector | None = None,
    stats: ParseStats | None = None,
) -> Iterator[TarifaRow]:
    """Lê `tarifas-distribuidoras` em streaming filtrando `B1`/`B2`/`A4` e Tarifa de Aplicação."""
    if path.suffix.lower() == ".parquet":
        all_aliases = [a for vals in TARIFA_COL_ALIASES.values() for a in vals]
        fieldnames, row_iter = _iter_parquet_dicts(path, all_aliases)
    else:
        fieldnames, row_iter = _iter_csv_dicts(path)

    source_key = f"tarifas:{path.name}"
    if inspector is not None:
        inspector.record_headers(source_key, fieldnames)

    fieldmap = _build_fieldmap(fieldnames)
    cols = {key: _resolve_col(fieldmap, aliases) for key, aliases in TARIFA_COL_ALIASES.items()}
    try:
        _require_columns(
            source_key,
            cols,
            ("base", "subgrupo", "inicio", "unidade", "tusd", "te", "acessante"),
        )
    except Exception:
        close_fn = getattr(row_iter, "close", None)
        if callable(close_fn):
            close_fn()
        raise

    for row in row_iter:
        raw_base = _get_cell(row, cols["base"])
        raw_subgrupo = _get_cell(row, cols["subgrupo"])
        raw_mod = _get_cell(row, cols["modalidade"])
        raw_classe = _get_cell(row, cols["classe"])
        raw_unidade = _get_cell(row, cols["unidade"])
        raw_acessante = _get_cell(row, cols["acessante"])

        if inspector is not None:
            inspector.record_value("tarifas.DscBaseTarifaria", raw_base)
            inspector.record_value("tarifas.DscSubGrupo", raw_subgrupo)
            inspector.record_value("tarifas.DscModalidadeTarifaria", raw_mod)
            inspector.record_value("tarifas.DscClasse", raw_classe)
            inspector.record_value("tarifas.DscUnidadeTerciaria", raw_unidade)

        if not _is_tarifa_aplicacao(raw_base):
            continue
        if not _is_acessante_na(raw_acessante):
            continue
        subgrupo = normalize_compact(raw_subgrupo)
        if subgrupo not in {"B1", "B2", "A4"}:
            continue

        sigla = _get_cell(row, cols["sigla"])
        raw_cnpj = _get_cell(row, cols["cnpj"])
        if _is_empty_cnpj_placeholder(raw_cnpj):
            raw_cnpj = ""
        if normalize_text(sigla) in _PLACEHOLDER_SIGLAS:
            continue
        if is_cpf_like(sigla) or (raw_cnpj and is_cpf_like(raw_cnpj)):
            if stats is not None:
                stats.dropped_pii_count += 1
            continue
        cnpj, recovered = normalize_cnpj_with_recovery(raw_cnpj)
        if raw_cnpj and cnpj is None:
            if stats is not None:
                stats.dropped_pii_count += 1
            continue
        if recovered and stats is not None:
            stats.cnpj_leading_zero_recovered_count += 1
        if not sigla and cnpj is None:
            continue

        if classify_unit(raw_unidade) is None:
            if stats is not None:
                stats.dropped_unknown_unit_count += 1
            continue

        inicio = parse_iso_or_br_date(_get_cell(row, cols["inicio"]))
        if inicio is None:
            continue
        fim = parse_iso_or_br_date(_get_cell(row, cols["fim"]))

        tusd = parse_decimal_br_or_en(_get_cell(row, cols["tusd"]))
        te = parse_decimal_br_or_en(_get_cell(row, cols["te"]))
        if tusd is None or te is None:
            if stats is not None:
                stats.dropped_invalid_value_count += 1
            continue

        yield TarifaRow(
            cnpj=cnpj,
            sigla=sigla or (cnpj or ""),
            reh=_get_cell(row, cols["reh"]),
            inicio=inicio,
            fim=fim,
            subgrupo=subgrupo,
            modalidade=normalize_text(raw_mod),
            classe=normalize_text(raw_classe),
            subclasse=normalize_text(_get_cell(row, cols["subclasse"])),
            detalhe=normalize_text(_get_cell(row, cols["detalhe"])),
            posto=normalize_text(_get_cell(row, cols["posto"])),
            unidade=raw_unidade,
            tusd=tusd,
            te=te,
        )


def parse_componentes_file(
    path: Path,
    *,
    inspector: SchemaInspector | None = None,
    stats: ParseStats | None = None,
) -> Iterator[ComponenteRow]:
    """Lê `componentes-tarifarias` (Parquet em batches ou CSV streaming) para Fio B e CDE."""
    if path.suffix.lower() == ".parquet":
        all_aliases = [a for vals in TARIFA_COL_ALIASES.values() for a in vals]
        fieldnames, row_iter = _iter_parquet_dicts(path, all_aliases)
    else:
        fieldnames, row_iter = _iter_csv_dicts(path)

    source_key = f"componentes:{path.name}"
    if inspector is not None:
        inspector.record_headers(source_key, fieldnames)

    fieldmap = _build_fieldmap(fieldnames)
    cols = {key: _resolve_col(fieldmap, aliases) for key, aliases in TARIFA_COL_ALIASES.items()}
    try:
        _require_columns(
            source_key,
            cols,
            ("base", "subgrupo", "inicio", "unidade", "componente", "valor_componente"),
        )
    except Exception:
        close_fn = getattr(row_iter, "close", None)
        if callable(close_fn):
            close_fn()
        raise
    has_acessante = cols["acessante"] is not None
    if stats is not None:
        stats.componentes_has_acessante_col = (
            has_acessante
            if stats.componentes_has_acessante_col is None
            else (stats.componentes_has_acessante_col and has_acessante)
        )

    for row in row_iter:
        raw_base = _get_cell(row, cols["base"])
        raw_subgrupo = _get_cell(row, cols["subgrupo"])
        raw_mod = _get_cell(row, cols["modalidade"])
        raw_classe = _get_cell(row, cols["classe"])
        raw_unidade = _get_cell(row, cols["unidade"])
        raw_comp = _get_cell(row, cols["componente"])
        raw_acessante = _get_cell(row, cols["acessante"]) if has_acessante else ""

        if inspector is not None:
            inspector.record_value("componentes.DscComponenteTarifario", raw_comp)
            inspector.record_value("componentes.DscSubGrupoTarifario", raw_subgrupo)
            inspector.record_value("componentes.DscUnidade", raw_unidade)
            inspector.record_value("componentes.DscModalidadeTarifaria", raw_mod)
            inspector.record_value("componentes.DscClasseConsumidor", raw_classe)

        if not _is_tarifa_aplicacao(raw_base):
            continue
        if has_acessante and not _is_acessante_na(raw_acessante):
            continue
        subgrupo = normalize_compact(raw_subgrupo)
        if subgrupo not in {"B1", "B2", "A4"}:
            continue

        family, _, _ = classify_component(raw_comp)
        if family is None:
            continue

        sigla = _get_cell(row, cols["sigla"])
        raw_cnpj = _get_cell(row, cols["cnpj"])
        if _is_empty_cnpj_placeholder(raw_cnpj):
            raw_cnpj = ""
        if normalize_text(sigla) in _PLACEHOLDER_SIGLAS:
            continue
        if is_cpf_like(sigla) or (raw_cnpj and is_cpf_like(raw_cnpj)):
            if stats is not None:
                stats.dropped_pii_count += 1
            continue
        cnpj, recovered = normalize_cnpj_with_recovery(raw_cnpj)
        if raw_cnpj and cnpj is None:
            if stats is not None:
                stats.dropped_pii_count += 1
            continue
        if recovered and stats is not None:
            stats.cnpj_leading_zero_recovered_count += 1
        if not sigla and cnpj is None:
            continue

        if classify_unit(raw_unidade) is None:
            if stats is not None:
                stats.dropped_unknown_unit_count += 1
            continue

        inicio = parse_iso_or_br_date(_get_cell(row, cols["inicio"]))
        if inicio is None:
            continue
        fim = parse_iso_or_br_date(_get_cell(row, cols["fim"]))
        valor = parse_decimal_br_or_en(_get_cell(row, cols["valor_componente"]))
        if valor is None:
            if stats is not None:
                stats.dropped_invalid_value_count += 1
            continue

        yield ComponenteRow(
            cnpj=cnpj,
            sigla=sigla or (cnpj or ""),
            reh=_get_cell(row, cols["reh"]),
            inicio=inicio,
            fim=fim,
            subgrupo=subgrupo,
            modalidade=normalize_text(raw_mod),
            classe=normalize_text(raw_classe),
            subclasse=normalize_text(_get_cell(row, cols["subclasse"])),
            detalhe=normalize_text(_get_cell(row, cols["detalhe"])),
            posto=normalize_text(_get_cell(row, cols["posto"])),
            unidade=raw_unidade,
            componente_raw=raw_comp,
            valor=valor,
        )


def parse_indqual_ufs(
    path: Path,
    *,
    inspector: SchemaInspector | None = None,
    source_label: str = "pdd",
    stats: ParseStats | None = None,
) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """Extrai mapa de UFs por CNPJ e sigla normalizada (PDD ou fonte tabular compatível)."""
    if path.suffix.lower() == ".parquet":
        all_aliases = [a for vals in INDQUAL_COL_ALIASES.values() for a in vals]
        fieldnames, row_iter = _iter_parquet_dicts(path, all_aliases)
    else:
        fieldnames, row_iter = _iter_csv_dicts(path)

    close_fn = getattr(row_iter, "close", None)
    try:
        if inspector is not None:
            inspector.record_headers(f"{source_label}:{path.name}", fieldnames)

        fieldmap = _build_fieldmap(fieldnames)
        col_cnpj = _resolve_col(fieldmap, INDQUAL_COL_ALIASES["cnpj"])
        col_sigla = _resolve_col(fieldmap, INDQUAL_COL_ALIASES["sigla"])
        col_uf = _resolve_col(fieldmap, INDQUAL_COL_ALIASES["uf"])
        if col_uf is None or (col_cnpj is None and col_sigla is None):
            return {}, {}

        by_cnpj: dict[str, set[str]] = {}
        by_sigla: dict[str, set[str]] = {}
        for row in row_iter:
            uf = normalize_compact(_get_cell(row, col_uf))
            if uf not in VALID_UFS:
                continue
            raw_cnpj = _get_cell(row, col_cnpj)
            if _is_empty_cnpj_placeholder(raw_cnpj):
                raw_cnpj = ""
            raw_sigla = _get_cell(row, col_sigla)
            sigla = normalize_text(raw_sigla)
            if sigla in _PLACEHOLDER_SIGLAS:
                continue
            if is_cpf_like(raw_sigla) or (raw_cnpj and is_cpf_like(raw_cnpj)):
                if stats is not None:
                    stats.dropped_pii_count += 1
                continue
            cnpj, _ = normalize_cnpj_with_recovery(raw_cnpj)
            if raw_cnpj and cnpj is None:
                if stats is not None:
                    stats.dropped_pii_count += 1
                continue
            if cnpj:
                by_cnpj.setdefault(cnpj, set()).add(uf)
            if sigla:
                by_sigla.setdefault(sigla, set()).add(uf)
        return by_cnpj, by_sigla
    finally:
        if callable(close_fn):
            close_fn()


def parse_pdd_ufs(
    path: Path,
    *,
    inspector: SchemaInspector | None = None,
    stats: ParseStats | None = None,
) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """Extrai mapa de UFs por CNPJ e sigla a partir de `pdd-distribuicao-aneel.csv`."""
    return parse_indqual_ufs(path, inspector=inspector, source_label="pdd", stats=stats)


def select_tarifas_resource(resources: Sequence[CkanResource]) -> CkanResource:
    """Seleciona CSV preferencial em `tarifas-distribuidoras` (Parquet oficial costuma defasar)."""
    csv_res = [r for r in resources if r.format == "CSV"]
    if csv_res:
        csv_res.sort(
            key=lambda r: (r.last_modified or datetime.min.replace(tzinfo=UTC), r.name),
            reverse=True,
        )
        return csv_res[0]
    parquet_res = [r for r in resources if r.format == "PARQUET"]
    if parquet_res and is_pyarrow_available():
        parquet_res.sort(
            key=lambda r: (r.last_modified or datetime.min.replace(tzinfo=UTC), r.name),
            reverse=True,
        )
        return parquet_res[0]
    raise RuntimeError(
        "Nenhum recurso CSV/Parquet utilizável encontrado em tarifas-distribuidoras."
    )


def _resource_matches_year(res: CkanResource, year_token: str) -> bool:
    basename = Path(urlparse(res.url).path).name
    return year_token in res.name or year_token in basename


def _resource_sort_key(res: CkanResource) -> tuple[datetime, str]:
    return (res.last_modified or datetime.min.replace(tzinfo=UTC), res.name)


def select_componentes_resources(
    resources: Sequence[CkanResource],
    *,
    as_of: date,
    pyarrow_available: bool | None = None,
) -> list[tuple[int, CkanResource]]:
    """Seleciona recursos dos anos `as_of.year - 1` e `as_of.year` (híbrido Parquet/CSV)."""
    has_pa = is_pyarrow_available() if pyarrow_available is None else pyarrow_available
    selected: list[tuple[int, CkanResource]] = []
    for year in (as_of.year - 1, as_of.year):
        year_token = str(year)
        matching = [r for r in resources if _resource_matches_year(r, year_token)]
        csv_candidates = sorted(
            (r for r in matching if r.format == "CSV"),
            key=_resource_sort_key,
            reverse=True,
        )
        pq_candidates = sorted(
            (r for r in matching if r.format == "PARQUET"),
            key=_resource_sort_key,
            reverse=True,
        )
        csv_res = csv_candidates[0] if csv_candidates else None
        pq_res = pq_candidates[0] if pq_candidates else None

        if pq_res is not None and should_use_parquet(
            year=year,
            as_of=as_of,
            parquet_last_modified=pq_res.last_modified,
            csv_last_modified=csv_res.last_modified if csv_res else None,
            pyarrow_available=has_pa,
        ):
            selected.append((year, pq_res))
        elif csv_res is not None:
            selected.append((year, csv_res))
        elif pq_res is not None and has_pa:
            selected.append((year, pq_res))
    if not selected:
        raise RuntimeError(
            "Nenhum recurso de componentes-tarifarias encontrado para "
            f"{as_of.year - 1}/{as_of.year}."
        )
    return selected


def select_indqual_resource(resources: Sequence[CkanResource]) -> CkanResource | None:
    """Seleciona recurso CSV mais recente de UF/agente (PDD ou fonte compatível)."""
    csv_res = [r for r in resources if r.format == "CSV"]
    if csv_res:
        csv_res.sort(key=_resource_sort_key, reverse=True)
        return csv_res[0]
    pq_res = [r for r in resources if r.format == "PARQUET"]
    if pq_res and is_pyarrow_available():
        pq_res.sort(key=_resource_sort_key, reverse=True)
        return pq_res[0]
    return None


def select_pdd_resource(resources: Sequence[CkanResource]) -> CkanResource | None:
    """Seleciona recurso CSV do PDD priorizando arquivos cujo nome/URL contenha `pdd`."""
    csv_pdd = [
        r
        for r in resources
        if r.format == "CSV"
        and ("pdd" in r.name.lower() or "pdd" in Path(urlparse(r.url).path).name.lower())
    ]
    if csv_pdd:
        csv_pdd.sort(key=_resource_sort_key, reverse=True)
        return csv_pdd[0]
    return select_indqual_resource(resources)


__all__ = [
    "CDE_EXACT_TOKENS",
    "CDE_VARIANT_TOKENS",
    "FIO_B_EXACT_TOKENS",
    "INDQUAL_COL_ALIASES",
    "TARIFA_COL_ALIASES",
    "CkanResource",
    "ComponenteRow",
    "ParseStats",
    "SchemaInspector",
    "TarifaRow",
    "classify_component",
    "detect_encoding_and_delimiter",
    "download_file_safe",
    "fetch_ckan_resources",
    "is_pyarrow_available",
    "parse_componentes_file",
    "parse_indqual_ufs",
    "parse_pdd_ufs",
    "parse_tarifas_file",
    "select_componentes_resources",
    "select_indqual_resource",
    "select_pdd_resource",
    "select_tarifas_resource",
    "should_use_parquet",
]
