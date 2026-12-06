"""Parser streaming do CSV aberto de medicamentos da ANVISA (`DADOS_ABERTOS_MEDICAMENTOS`)."""

from __future__ import annotations

import csv
import io
import sys
from collections.abc import Iterator
from pathlib import Path

from etl.saude.schema import normalize_text

csv.field_size_limit(min(sys.maxsize, 10_000_000))


def _detect_encoding_and_delimiter(path: Path) -> tuple[str, str]:
    raw_head = path.read_bytes()[:32_768]
    selected_encoding = "latin-1"
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            raw_head.decode(encoding)
            selected_encoding = encoding
            break
        except UnicodeDecodeError:
            continue

    first_line = raw_head.decode(selected_encoding, errors="replace").splitlines()[0:1]
    header = first_line[0] if first_line else ""
    delimiter = ";" if header.count(";") >= header.count(",") else ","
    return selected_encoding, delimiter


def _resolve_column(fieldmap: dict[str, str], *candidates: str) -> str | None:
    for cand in candidates:
        if cand in fieldmap:
            return fieldmap[cand]
    return None


def _get_val(row: dict[str, str], col: str | None) -> str:
    if col is None:
        return ""
    raw = row.get(col)
    return raw.strip() if raw is not None else ""


def parse_anvisa_csv(
    path: Path,
    *,
    include_inactive: bool = False,
) -> Iterator[tuple[str, ...]]:
    """Lê CSV oficial da ANVISA produzindo tuplas normalizadas prontas para SQLite."""
    encoding, delimiter = _detect_encoding_and_delimiter(path)
    with path.open("r", encoding=encoding, newline="", errors="replace") as fh:
        wrapper: io.TextIOBase = fh
        reader = csv.DictReader(wrapper, delimiter=delimiter)
        if reader.fieldnames is None:
            return

        fieldmap = {normalize_text(name).replace(" ", "_"): name for name in reader.fieldnames}
        col_nome = _resolve_column(fieldmap, "NOME_PRODUTO", "PRODUTO", "MEDICAMENTO")
        col_pa = _resolve_column(fieldmap, "PRINCIPIO_ATIVO", "PRINCIPIO", "SUBSTANCIA")
        col_cat = _resolve_column(
            fieldmap,
            "CATEGORIA_REGULATORIA",
            "CATEGORIA",
            "TIPO_MEDICAMENTO",
        )
        col_reg = _resolve_column(
            fieldmap,
            "NUMERO_REGISTRO_PRODUTO",
            "NUMERO_REGISTRO",
            "REGISTRO",
        )
        col_sit = _resolve_column(fieldmap, "SITUACAO_REGISTRO", "SITUACAO")
        col_classe = _resolve_column(fieldmap, "CLASSE_TERAPEUTICA", "CLASSE")
        col_emp = _resolve_column(
            fieldmap,
            "EMPRESA_DETENTORA_REGISTRO",
            "DETENTOR_REGISTRO",
            "EMPRESA",
        )
        col_venc = _resolve_column(
            fieldmap,
            "DATA_VENCIMENTO_REGISTRO",
            "VENCIMENTO_REGISTRO",
            "DATA_VENCIMENTO",
        )

        for row in reader:
            nome_produto = _get_val(row, col_nome)
            principio_ativo = _get_val(row, col_pa)
            if not nome_produto and not principio_ativo:
                continue

            situacao = _get_val(row, col_sit)
            situacao_norm = normalize_text(situacao)
            if (
                not include_inactive
                and situacao_norm
                and not (situacao_norm.startswith("VALID") or situacao_norm.startswith("ATIV"))
            ):
                continue

            categoria = _get_val(row, col_cat)
            numero_registro = _get_val(row, col_reg)
            classe_terapeutica = _get_val(row, col_classe)
            empresa_detentora = _get_val(row, col_emp)
            data_vencimento = _get_val(row, col_venc)

            yield (
                nome_produto,
                normalize_text(nome_produto),
                principio_ativo,
                normalize_text(principio_ativo),
                categoria,
                normalize_text(categoria),
                numero_registro,
                situacao,
                classe_terapeutica,
                empresa_detentora,
                data_vencimento,
            )


__all__ = ["parse_anvisa_csv"]
