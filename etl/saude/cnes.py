"""Parser streaming do CNES (Estabelecimentos e UBS) para SQLite geolocalizado Zero-PII."""

from __future__ import annotations

import csv
import io
import sys
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import IO, Any

from etl.saude.schema import CNES_TARGET_TYPES, IBGE_UF_BY_PREFIX, VALID_UFS, normalize_text

csv.field_size_limit(min(sys.maxsize, 10_000_000))


def _resolve_col(fieldmap: dict[str, str], *candidates: str) -> str | None:
    for cand in candidates:
        if cand in fieldmap:
            return fieldmap[cand]
    return None


def _get_str(row: dict[str, str], col: str | None) -> str:
    if col is None:
        return ""
    raw = row.get(col)
    return raw.strip() if raw is not None else ""


def _parse_brazil_coord(raw_lat: str, raw_lon: str) -> tuple[float | None, float | None]:
    if not raw_lat or not raw_lon:
        return None, None
    try:
        lat = float(raw_lat.replace(",", "."))
        lon = float(raw_lon.replace(",", "."))
    except ValueError:
        return None, None
    if -34.5 <= lat <= 6.0 and -74.5 <= lon <= -34.0:
        return round(lat, 6), round(lon, 6)
    return None, None


def _pick_zip_member(zf: zipfile.ZipFile) -> str:
    csv_names = [
        name for name in zf.namelist() if name.lower().endswith(".csv") and not name.endswith("/")
    ]
    if not csv_names:
        raise ValueError("Arquivo ZIP do CNES não contém nenhum CSV.")
    for preferred in ("estabelecimento", "ubs"):
        for name in csv_names:
            if preferred in name.lower():
                return name
    return csv_names[0]


@contextmanager
def _open_cnes_binary_stream(path: Path) -> Iterator[IO[bytes]]:
    if path.suffix.lower() == ".zip" or zipfile.is_zipfile(path):
        with zipfile.ZipFile(path, "r") as zf:
            member = _pick_zip_member(zf)
            with zf.open(member, "r") as member_stream:
                yield member_stream
    else:
        with path.open("rb") as raw_fh:
            yield raw_fh


def parse_cnes_input(
    path: Path,
    *,
    sus_only: bool = True,
) -> Iterator[tuple[Any, ...]]:
    """Lê CSV ou ZIP oficial do CNES produzindo registros ativos de UBS/UPA/CAPS/Farmácia SUS."""
    # Detectar encoding/delimitador no cabeçalho sem carregar o arquivo inteiro
    with _open_cnes_binary_stream(path) as sample_stream:
        sample = sample_stream.read(32_768)

    selected_encoding = "latin-1"
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            sample.decode(encoding)
            selected_encoding = encoding
            break
        except UnicodeDecodeError:
            continue

    first_line = sample.decode(selected_encoding, errors="replace").splitlines()[0:1]
    header_line = first_line[0] if first_line else ""
    delimiter = ";" if header_line.count(";") >= header_line.count(",") else ","

    seen_cnes: set[str] = set()

    with _open_cnes_binary_stream(path) as bin_stream:
        text_stream = io.TextIOWrapper(
            bin_stream, encoding=selected_encoding, newline="", errors="replace"
        )
        reader = csv.DictReader(text_stream, delimiter=delimiter)
        if reader.fieldnames is None:
            return

        fieldmap = {normalize_text(name).replace(" ", "_"): name for name in reader.fieldnames}
        col_cnes = _resolve_col(fieldmap, "CO_CNES", "CNES", "CO_UNIDADE")
        col_nome = _resolve_col(fieldmap, "NO_FANTASIA", "NOME_FANTASIA", "NOME", "NO_RAZAO_SOCIAL")
        col_razao = _resolve_col(fieldmap, "NO_RAZAO_SOCIAL", "RAZAO_SOCIAL")
        col_tipo = _resolve_col(fieldmap, "TP_UNIDADE", "CO_TIPO_UNIDADE")
        col_uf = _resolve_col(fieldmap, "SG_UF", "UF", "NO_UF")
        col_estado_num = _resolve_col(fieldmap, "CO_ESTADO_GESTOR", "CO_UF")
        col_ibge = _resolve_col(fieldmap, "CO_MUNICIPIO_GESTOR", "CO_IBGE", "IBGE", "CO_MUNICIPIO")
        col_mun = _resolve_col(fieldmap, "NO_MUNICIPIO", "MUNICIPIO")
        col_bairro = _resolve_col(fieldmap, "NO_BAIRRO", "BAIRRO")
        col_logr = _resolve_col(fieldmap, "NO_LOGRADOURO", "LOGRADOURO")
        col_num = _resolve_col(fieldmap, "NU_ENDERECO", "NUMERO")
        col_cep = _resolve_col(fieldmap, "CO_CEP", "CEP")
        col_tel = _resolve_col(fieldmap, "NU_TELEFONE", "TELEFONE")
        col_lat = _resolve_col(fieldmap, "NU_LATITUDE", "LATITUDE")
        col_lon = _resolve_col(fieldmap, "NU_LONGITUDE", "LONGITUDE")
        col_sus = _resolve_col(fieldmap, "ST_ATENDIMENTO_SUS", "IN_ATEND_SUS", "ATENDE_SUS")
        col_desab = _resolve_col(fieldmap, "CO_MOTIVO_DESAB")

        is_ubs_dataset = col_tipo is None and "UBS" in path.name.upper()

        for row in reader:
            if _get_str(row, col_desab):
                continue

            sus_flag_raw = normalize_text(_get_str(row, col_sus))
            atende_sus = 0 if sus_flag_raw in {"N", "0", "NAO", "FALSE"} else 1
            if sus_only and not atende_sus:
                continue

            raw_tipo = _get_str(row, col_tipo)
            if not raw_tipo and is_ubs_dataset:
                raw_tipo = "02"
            tp_unidade = raw_tipo.zfill(2) if raw_tipo.isdigit() else raw_tipo
            if tp_unidade not in CNES_TARGET_TYPES:
                continue
            categoria, descricao_tipo = CNES_TARGET_TYPES[tp_unidade]

            co_cnes = _get_str(row, col_cnes)
            if not co_cnes or co_cnes in seen_cnes:
                continue

            nome_fantasia = _get_str(row, col_nome) or _get_str(row, col_razao)
            if not nome_fantasia:
                continue

            ibge_digits = "".join(ch for ch in _get_str(row, col_ibge) if ch.isdigit())
            codigo_ibge = ibge_digits[:6] if len(ibge_digits) >= 6 else ""

            uf = normalize_text(_get_str(row, col_uf))
            if uf not in VALID_UFS:
                uf_digits = "".join(ch for ch in _get_str(row, col_estado_num) if ch.isdigit())
                if len(uf_digits) >= 2 and uf_digits[:2] in IBGE_UF_BY_PREFIX:
                    uf = IBGE_UF_BY_PREFIX[uf_digits[:2]]
                elif len(codigo_ibge) >= 2 and codigo_ibge[:2] in IBGE_UF_BY_PREFIX:
                    uf = IBGE_UF_BY_PREFIX[codigo_ibge[:2]]
                else:
                    uf = ""

            if uf not in VALID_UFS and not codigo_ibge:
                continue

            lat, lon = _parse_brazil_coord(_get_str(row, col_lat), _get_str(row, col_lon))
            seen_cnes.add(co_cnes)

            yield (
                co_cnes,
                nome_fantasia,
                normalize_text(nome_fantasia),
                tp_unidade,
                categoria,
                descricao_tipo,
                uf,
                codigo_ibge,
                _get_str(row, col_mun),
                _get_str(row, col_bairro),
                _get_str(row, col_logr),
                _get_str(row, col_num),
                _get_str(row, col_cep),
                _get_str(row, col_tel),
                atende_sus,
                lat,
                lon,
            )


__all__ = ["parse_cnes_input"]
