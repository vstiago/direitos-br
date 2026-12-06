"""Orquestrador ETL `etl.saude.build`: baixa/lê ANVISA + CNES e gera `saude.sqlite.gz`."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from etl.saude.anvisa import parse_anvisa_csv
from etl.saude.cnes import parse_cnes_input
from etl.saude.schema import (
    ANVISA_DEFAULT_URL,
    CNES_DEFAULT_URL,
    CNES_UBS_FALLBACK_URL,
    SCHEMA_VERSION,
    init_saude_schema,
)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1_048_576), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_file(
    url: str,
    dest: Path,
    *,
    timeout: float = 180.0,
    client: httpx.Client | None = None,
) -> str:
    """Baixa um arquivo grande via streaming gravando em disco e retorna SHA-256."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_name(f"{dest.name}.part")
    digest = hashlib.sha256()

    own_client = client is None
    active_client = (
        httpx.Client(timeout=timeout, follow_redirects=True) if client is None else client
    )
    try:
        with active_client.stream("GET", url) as resp:
            resp.raise_for_status()
            with tmp_path.open("wb") as out_fh:
                for chunk in resp.iter_bytes(chunk_size=1_048_576):
                    if chunk:
                        out_fh.write(chunk)
                        digest.update(chunk)
        os.replace(tmp_path, dest)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    finally:
        if own_client:
            active_client.close()

    return digest.hexdigest()


def _chunked(rows: Iterable[tuple[Any, ...]], size: int = 5000) -> Iterable[list[tuple[Any, ...]]]:
    batch: list[tuple[Any, ...]] = []
    for row in rows:
        batch.append(row)
        if len(batch) >= size:
            yield batch
            batch = []
    if batch:
        yield batch


def build_saude_snapshot(
    *,
    output_dir: Path,
    snapshot_tag: str,
    anvisa_csv: Path | None = None,
    cnes_input: Path | None = None,
    anvisa_url: str = ANVISA_DEFAULT_URL,
    cnes_url: str = CNES_DEFAULT_URL,
    cnes_fallback_url: str = CNES_UBS_FALLBACK_URL,
    include_inactive: bool = False,
    min_anvisa_rows: int = 0,
    min_cnes_rows: int = 0,
) -> dict[str, Any]:
    """Compila o catálogo `saude.sqlite`, `saude.sqlite.gz` e `manifest.json`."""
    output_dir.mkdir(parents=True, exist_ok=True)
    built_at_utc = datetime.now(tz=UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    with tempfile.TemporaryDirectory(prefix="direitos-br-etl-saude-") as tmp_str:
        tmp_dir = Path(tmp_str)

        if anvisa_csv is not None:
            resolved_anvisa = anvisa_csv
            anvisa_sha256 = _sha256_file(resolved_anvisa)
            anvisa_origin = anvisa_url
        else:
            resolved_anvisa = tmp_dir / "DADOS_ABERTOS_MEDICAMENTOS.csv"
            anvisa_sha256 = download_file(anvisa_url, resolved_anvisa)
            anvisa_origin = anvisa_url

        if cnes_input is not None:
            resolved_cnes = cnes_input
            cnes_sha256 = _sha256_file(resolved_cnes)
            cnes_origin = cnes_url
        else:
            resolved_cnes = tmp_dir / "cnes_estabelecimentos.zip"
            try:
                cnes_sha256 = download_file(cnes_url, resolved_cnes)
                cnes_origin = cnes_url
            except (httpx.HTTPError, OSError):
                resolved_cnes = tmp_dir / "Unidades_Basicas_Saude-UBS_csv.zip"
                cnes_sha256 = download_file(cnes_fallback_url, resolved_cnes)
                cnes_origin = cnes_fallback_url

        tmp_db = tmp_dir / "saude.sqlite.tmp"
        conn = sqlite3.connect(str(tmp_db))
        try:
            init_saude_schema(conn)

            anvisa_count = 0
            anvisa_sql = (
                "INSERT INTO anvisa_medicamentos ("
                "nome_produto, nome_produto_norm, principio_ativo, principio_ativo_norm, "
                "categoria_regulatoria, categoria_norm, numero_registro, situacao_registro, "
                "classe_terapeutica, empresa_detentora, data_vencimento"
                ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
            )
            with conn:
                for batch in _chunked(
                    parse_anvisa_csv(resolved_anvisa, include_inactive=include_inactive)
                ):
                    conn.executemany(anvisa_sql, batch)
                    anvisa_count += len(batch)

            cnes_count = 0
            cnes_sql = (
                "INSERT OR REPLACE INTO cnes_estabelecimentos ("
                "co_cnes, nome_fantasia, nome_norm, tp_unidade, categoria, descricao_tipo, "
                "uf, codigo_ibge, municipio, bairro, logradouro, numero, cep_unidade, "
                "telefone_unidade, atende_sus, latitude, longitude"
                ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
            )
            with conn:
                for batch in _chunked(parse_cnes_input(resolved_cnes)):
                    conn.executemany(cnes_sql, batch)
                    cnes_count += len(batch)

            if anvisa_count < min_anvisa_rows:
                raise RuntimeError(
                    f"Contagem ANVISA abaixo do mínimo ({anvisa_count} < {min_anvisa_rows})."
                )
            if cnes_count < min_cnes_rows:
                raise RuntimeError(
                    f"Contagem CNES abaixo do mínimo ({cnes_count} < {min_cnes_rows})."
                )

            meta_rows = [
                ("schema_version", str(SCHEMA_VERSION)),
                ("dataset", "saude"),
                ("snapshot_tag", snapshot_tag),
                ("built_at_utc", built_at_utc),
                ("anvisa_url", anvisa_origin),
                ("cnes_url", cnes_origin),
                ("anvisa_source_sha256", anvisa_sha256),
                ("cnes_source_sha256", cnes_sha256),
                ("total_medicamentos_anvisa", str(anvisa_count)),
                ("total_unidades_cnes", str(cnes_count)),
            ]
            with conn:
                conn.executemany("INSERT INTO meta (key, value) VALUES (?, ?)", meta_rows)

            conn.execute("ANALYZE")
            conn.execute("VACUUM")
        finally:
            conn.close()

        sqlite_path = output_dir / "saude.sqlite"
        shutil.copyfile(tmp_db, sqlite_path)
        sqlite_sha256 = _sha256_file(sqlite_path)
        sqlite_bytes = sqlite_path.stat().st_size

        archive_path = output_dir / "saude.sqlite.gz"
        tmp_gz = tmp_dir / "saude.sqlite.gz.tmp"
        with (
            sqlite_path.open("rb") as src_fh,
            tmp_gz.open("wb") as raw_gz,
            gzip.GzipFile(
                filename="saude.sqlite",
                mode="wb",
                fileobj=raw_gz,
                compresslevel=9,
                mtime=0,
            ) as gz_fh,
        ):
            shutil.copyfileobj(src_fh, gz_fh, length=1_048_576)

        os.replace(tmp_gz, archive_path)
        archive_sha256 = _sha256_file(archive_path)
        archive_bytes = archive_path.stat().st_size

        manifest: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "dataset": "saude",
            "snapshot_tag": snapshot_tag,
            "built_at_utc": built_at_utc,
            "sqlite_filename": "saude.sqlite",
            "archive_filename": "saude.sqlite.gz",
            "sqlite_bytes": sqlite_bytes,
            "archive_bytes": archive_bytes,
            "sqlite_sha256": sqlite_sha256,
            "archive_sha256": archive_sha256,
            "counts": {
                "anvisa_medicamentos": anvisa_count,
                "cnes_estabelecimentos": cnes_count,
            },
            "sources": {
                "anvisa": anvisa_origin,
                "cnes": cnes_origin,
                "anvisa_sha256": anvisa_sha256,
                "cnes_sha256": cnes_sha256,
            },
        }
        manifest_path = output_dir / "manifest.json"
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return manifest


def main(argv: Sequence[str] | None = None) -> int:
    """Ponto de entrada CLI `python -m etl.saude.build`."""
    parser = argparse.ArgumentParser(
        prog="python -m etl.saude.build",
        description="Compila catálogo SQLite offline ANVISA + CNES em snapshot versionado.",
    )
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--snapshot-tag",
        default=f"data-saude-{datetime.now(tz=UTC).strftime('%Y-%m')}",
    )
    parser.add_argument("--anvisa-csv", type=Path, default=None)
    parser.add_argument("--cnes-input", type=Path, default=None)
    parser.add_argument("--anvisa-url", default=ANVISA_DEFAULT_URL)
    parser.add_argument("--cnes-url", default=CNES_DEFAULT_URL)
    parser.add_argument("--include-inactive", action="store_true")
    parser.add_argument("--min-anvisa-rows", type=int, default=0)
    parser.add_argument("--min-cnes-rows", type=int, default=0)
    args = parser.parse_args(list(argv) if argv is not None else None)

    manifest = build_saude_snapshot(
        output_dir=args.output_dir,
        snapshot_tag=args.snapshot_tag,
        anvisa_csv=args.anvisa_csv,
        cnes_input=args.cnes_input,
        anvisa_url=args.anvisa_url,
        cnes_url=args.cnes_url,
        include_inactive=args.include_inactive,
        min_anvisa_rows=args.min_anvisa_rows,
        min_cnes_rows=args.min_cnes_rows,
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
