"""Sincronização verificada por SHA-256 dos snapshots mensais (`data-saude-*`)."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urljoin

from ecobr_core.snapshots import (
    GITHUB_RELEASE_ALLOWED_HOSTS,
    assert_safe_https_url,
    extract_gzip_file_bounded,
)
from ecobr_core.snapshots import (
    compute_file_sha256 as _sha256_file,
)

from direitos_br.domains.saude._deprecation import warn_saude_domain_deprecated
from direitos_br.domains.saude.catalog.models import SaudeSyncResult
from direitos_br.domains.saude.catalog.store import get_saude_data_dir

if TYPE_CHECKING:
    import httpx


def _require_httpx() -> Any:
    try:
        import httpx as _httpx
    except ImportError as exc:
        raise ImportError(
            "Sincronização de catálogo de saúde requer o extra opcional 'saude-dados'. "
            "Instale com: pip install 'direitos-br[saude-dados]'"
        ) from exc
    return _httpx


DEFAULT_GITHUB_REPO = "vstiago/direitos-br"
_DATA_TAG_PREFIX = "data-saude-"
_MAX_DOWNLOAD_BYTES = 512 * 1024 * 1024
_MAX_DECOMPRESSED_SQLITE_BYTES = 1024 * 1024 * 1024
_MAX_REDIRECTS = 5
_REDIRECT_STATUSES: frozenset[int] = frozenset({301, 302, 303, 307, 308})


def _validate_manifest(manifest: dict[str, Any]) -> None:
    if manifest.get("schema_version") != 1:
        raise ValueError(
            f"Versão de schema incompatível no manifest.json: {manifest.get('schema_version')!r}."
        )
    for req_key in ("snapshot_tag", "sqlite_sha256", "archive_sha256", "archive_filename"):
        if not manifest.get(req_key):
            raise ValueError(f"Campo obrigatório ausente em manifest.json: '{req_key}'.")


def _select_github_release_assets(
    client: httpx.Client,
    repo: str,
    tag: str | None,
) -> tuple[str, str, str]:
    if tag:
        url = f"https://api.github.com/repos/{repo}/releases/tags/{tag}"
        resp = client.get(url)
        resp.raise_for_status()
        releases = [resp.json()]
    else:
        url = f"https://api.github.com/repos/{repo}/releases?per_page=30"
        resp = client.get(url)
        resp.raise_for_status()
        releases = [
            rel
            for rel in resp.json()
            if isinstance(rel, dict)
            and not rel.get("draft")
            and not rel.get("prerelease")
            and str(rel.get("tag_name", "")).startswith(_DATA_TAG_PREFIX)
        ]

    for rel in releases:
        assets = {
            str(asset.get("name", "")): str(asset.get("browser_download_url", ""))
            for asset in rel.get("assets", [])
            if isinstance(asset, dict)
        }
        manifest_url = assets.get("manifest.json", "")
        archive_url = assets.get("saude.sqlite.gz", "")
        if manifest_url and archive_url:
            return str(rel.get("tag_name", "")), manifest_url, archive_url

    target_desc = f"tag '{tag}'" if tag else f"prefixo '{_DATA_TAG_PREFIX}*'"
    raise RuntimeError(
        f"Nenhum release de dados encontrado em '{repo}' ({target_desc}) contendo "
        "`manifest.json` e `saude.sqlite.gz`."
    )


def _download_streaming(
    client: httpx.Client,
    url: str,
    dest: Path,
    *,
    max_bytes: int = _MAX_DOWNLOAD_BYTES,
    allowed_hosts: tuple[str, ...] = GITHUB_RELEASE_ALLOWED_HOSTS,
    max_redirects: int = _MAX_REDIRECTS,
) -> str:
    current_url = assert_safe_https_url(url, allowed_hosts=allowed_hosts)
    for hop in range(max_redirects + 1):
        with client.stream("GET", current_url, follow_redirects=False) as resp:
            if resp.status_code in _REDIRECT_STATUSES:
                if hop >= max_redirects:
                    raise ValueError(
                        f"Limite máximo de redirects ({max_redirects}) excedido para {current_url}."
                    )
                location = resp.headers.get("location")
                if not location:
                    raise ValueError(
                        f"Redirect HTTP {resp.status_code} sem cabeçalho Location em {current_url}."
                    )
                current_url = assert_safe_https_url(
                    urljoin(current_url, location), allowed_hosts=allowed_hosts
                )
                continue

            resp.raise_for_status()
            content_length = resp.headers.get("content-length")
            if content_length is not None:
                parsed_length: int | None = None
                try:
                    parsed_length = int(content_length)
                except ValueError:
                    parsed_length = None
                if parsed_length is not None and parsed_length > max_bytes:
                    raise ValueError(
                        f"Download excedeu limite máximo de {max_bytes} bytes para {current_url}."
                    )

            digest = hashlib.sha256()
            total_bytes = 0
            with dest.open("wb") as fh:
                for chunk in resp.iter_bytes(chunk_size=1_048_576):
                    if not chunk:
                        continue
                    total_bytes += len(chunk)
                    if total_bytes > max_bytes:
                        raise ValueError(
                            f"Download excedeu limite máximo de {max_bytes} bytes "
                            f"para {current_url}."
                        )
                    fh.write(chunk)
                    digest.update(chunk)
            return digest.hexdigest()

    raise ValueError(f"Limite máximo de redirects ({max_redirects}) excedido para {url}.")


def _decompress_and_hash(gz_path: Path, sqlite_tmp: Path) -> str:
    extract_gzip_file_bounded(gz_path, sqlite_tmp, max_bytes=_MAX_DECOMPRESSED_SQLITE_BYTES)
    return _sha256_file(sqlite_tmp)


def _inspect_sqlite_counts(sqlite_path: Path) -> tuple[int, int]:
    uri = f"file:{sqlite_path.resolve()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        schema_row = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
        if schema_row is None or str(schema_row[0]) != "1":
            raise ValueError("Banco `saude.sqlite` inválido ou incompatível (schema_version != 1).")
        anvisa_row = conn.execute("SELECT COUNT(*) FROM anvisa_medicamentos").fetchone()
        cnes_row = conn.execute("SELECT COUNT(*) FROM cnes_estabelecimentos").fetchone()
        return (
            int(anvisa_row[0]) if anvisa_row is not None else 0,
            int(cnes_row[0]) if cnes_row is not None else 0,
        )
    finally:
        conn.close()


def sync_saude_catalog(
    *,
    repo: str | None = None,
    tag: str | None = None,
    manifest_url: str | None = None,
    archive_url: str | None = None,
    local_dir: Path | None = None,
    target_dir: Path | None = None,
    force: bool = False,
    client: httpx.Client | None = None,
) -> SaudeSyncResult:
    """Sincroniza `saude.sqlite.gz` e `manifest.json` verificando SHA-256 atomicamente."""
    warn_saude_domain_deprecated("sync_saude_catalog")
    dest_dir = get_saude_data_dir(target_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_sqlite = dest_dir / "saude.sqlite"
    dest_manifest = dest_dir / "manifest.json"

    own_client = False
    active_client: httpx.Client | None = client

    tmp_gz = dest_dir / "saude.sqlite.gz.tmp"
    tmp_sqlite = dest_dir / "saude.sqlite.tmp"
    tmp_manifest = dest_dir / "manifest.json.tmp"

    try:
        origin_desc: str
        manifest_data: dict[str, Any]
        local_archive_path: Path | None = None

        if local_dir is not None:
            src_manifest_path = local_dir / "manifest.json"
            if not src_manifest_path.is_file():
                raise FileNotFoundError(f"Arquivo manifest.json não encontrado em '{local_dir}'.")
            manifest_data = json.loads(src_manifest_path.read_text(encoding="utf-8"))
            _validate_manifest(manifest_data)
            archive_name = str(manifest_data["archive_filename"])
            local_archive_path = local_dir / archive_name
            if not local_archive_path.is_file():
                raise FileNotFoundError(
                    f"Arquivo '{archive_name}' não encontrado em '{local_dir}'."
                )
            origin_desc = str(local_dir)
        else:
            if active_client is None:
                httpx_mod = _require_httpx()
                active_client = httpx_mod.Client(
                    timeout=180.0,
                    follow_redirects=False,
                    headers={"Accept": "application/vnd.github+json", "User-Agent": "direitos-br"},
                )
                own_client = True
            if manifest_url is not None:
                resolved_manifest_url = manifest_url
                origin_desc = resolved_manifest_url
            else:
                target_repo = repo or os.environ.get("DIREITOS_BR_DATA_REPO") or DEFAULT_GITHUB_REPO
                _, resolved_manifest_url, resolved_release_archive = _select_github_release_assets(
                    active_client, target_repo, tag
                )
                if archive_url is None:
                    archive_url = resolved_release_archive
                origin_desc = f"github:{target_repo}"

            _download_streaming(
                active_client,
                resolved_manifest_url,
                tmp_manifest,
                max_bytes=10 * 1024 * 1024,
            )
            manifest_data = json.loads(tmp_manifest.read_text(encoding="utf-8"))
            _validate_manifest(manifest_data)
            archive_name = str(manifest_data["archive_filename"])
            if archive_url is None:
                archive_url = urljoin(resolved_manifest_url, archive_name)

        expected_sqlite_sha = str(manifest_data["sqlite_sha256"]).lower()
        expected_archive_sha = str(manifest_data["archive_sha256"]).lower()
        snapshot_tag = str(manifest_data["snapshot_tag"])

        if not force and dest_sqlite.is_file() and dest_manifest.is_file():
            existing_sha = _sha256_file(dest_sqlite).lower()
            if existing_sha == expected_sqlite_sha:
                total_anvisa, total_cnes = _inspect_sqlite_counts(dest_sqlite)
                return SaudeSyncResult(
                    snapshot_tag=snapshot_tag,
                    atualizado=False,
                    sqlite_path=str(dest_sqlite),
                    manifest_path=str(dest_manifest),
                    sqlite_sha256=expected_sqlite_sha,
                    archive_sha256=expected_archive_sha,
                    total_medicamentos_anvisa=total_anvisa,
                    total_unidades_cnes=total_cnes,
                    origem=origin_desc,
                )

        if local_archive_path is not None:
            actual_archive_sha = _sha256_file(local_archive_path).lower()
            gz_source = local_archive_path
        else:
            assert archive_url is not None
            assert active_client is not None
            actual_archive_sha = _download_streaming(active_client, archive_url, tmp_gz).lower()
            gz_source = tmp_gz

        if actual_archive_sha != expected_archive_sha:
            raise ValueError(
                "Falha de integridade SHA-256 em `saude.sqlite.gz` "
                f"(esperado {expected_archive_sha}, obtido {actual_archive_sha})."
            )

        actual_sqlite_sha = _decompress_and_hash(gz_source, tmp_sqlite).lower()
        if actual_sqlite_sha != expected_sqlite_sha:
            raise ValueError(
                "Falha de integridade SHA-256 após descompactar `saude.sqlite` "
                f"(esperado {expected_sqlite_sha}, obtido {actual_sqlite_sha})."
            )

        total_anvisa, total_cnes = _inspect_sqlite_counts(tmp_sqlite)
        tmp_manifest.write_text(
            json.dumps(manifest_data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp_sqlite, dest_sqlite)
        os.replace(tmp_manifest, dest_manifest)

        return SaudeSyncResult(
            snapshot_tag=snapshot_tag,
            atualizado=True,
            sqlite_path=str(dest_sqlite),
            manifest_path=str(dest_manifest),
            sqlite_sha256=expected_sqlite_sha,
            archive_sha256=expected_archive_sha,
            total_medicamentos_anvisa=total_anvisa,
            total_unidades_cnes=total_cnes,
            origem=origin_desc,
        )
    finally:
        tmp_gz.unlink(missing_ok=True)
        tmp_sqlite.unlink(missing_ok=True)
        tmp_manifest.unlink(missing_ok=True)
        if own_client and active_client is not None:
            active_client.close()


__all__ = ["DEFAULT_GITHUB_REPO", "sync_saude_catalog"]
