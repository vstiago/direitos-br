"""Sincronização verificada por SHA-256 dos snapshots ANEEL (`data-aneel-*`)."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import quote, urljoin

from ecobr_core.snapshots import (
    GITHUB_RELEASE_ALLOWED_HOSTS,
    assert_safe_https_url,
    compute_file_sha256,
    extract_gzip_file_bounded,
)

from direitos_br.domains.consumidor.catalog.models import (
    AneelSyncResult,
    AneelTarifasManifest,
    AneelTarifasPayload,
)
from direitos_br.domains.consumidor.catalog.store import (
    MAX_ANEEL_ARCHIVE_BYTES,
    MAX_ANEEL_JSON_BYTES,
    clear_aneel_catalog_cache,
    get_aneel_data_dir,
)

if TYPE_CHECKING:
    import httpx

DEFAULT_GITHUB_REPO = "vstiago/direitos-br"
_DATA_TAG_PREFIX = "data-aneel-"
_MAX_MANIFEST_BYTES = 2 * 1024 * 1024
_MAX_API_JSON_BYTES = 5 * 1024 * 1024
_MAX_REDIRECTS = 5
_REDIRECT_STATUSES: frozenset[int] = frozenset({301, 302, 303, 307, 308})
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_TAG_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def _require_httpx() -> Any:
    try:
        import httpx as _httpx
    except ImportError as exc:
        raise ImportError(
            "Sincronização remota de tarifas ANEEL requer `httpx`. "
            "Instale com: pip install 'direitos-br[http]' ou use `--from-dir`."
        ) from exc
    return _httpx


def _fetch_api_json_bounded(
    client: httpx.Client,
    url: str,
    *,
    max_bytes: int = _MAX_API_JSON_BYTES,
) -> Any:
    current_url = assert_safe_https_url(url, allowed_hosts=("api.github.com",))
    for hop in range(_MAX_REDIRECTS + 1):
        with client.stream("GET", current_url, follow_redirects=False) as resp:
            if resp.status_code in _REDIRECT_STATUSES:
                if hop >= _MAX_REDIRECTS:
                    raise ValueError(f"Limite de redirects excedido para {current_url}.")
                location = resp.headers.get("location")
                if not location:
                    raise ValueError(
                        f"Redirect HTTP {resp.status_code} sem cabeçalho Location em {current_url}."
                    )
                current_url = assert_safe_https_url(
                    urljoin(current_url, location),
                    allowed_hosts=("api.github.com",),
                )
                continue
            resp.raise_for_status()
            chunks: list[bytes] = []
            total = 0
            for chunk in resp.iter_bytes(chunk_size=65_536):
                if not chunk:
                    continue
                total += len(chunk)
                if total > max_bytes:
                    raise ValueError(f"Resposta da API GitHub excedeu limite de {max_bytes} bytes.")
                chunks.append(chunk)
            return json.loads(b"".join(chunks).decode("utf-8"))
    raise ValueError(f"Limite de redirects excedido para {url}.")


def _select_github_release_assets(
    client: httpx.Client,
    repo: str,
    tag: str | None,
) -> tuple[str, str, str]:
    if not _REPO_RE.match(repo) or ".." in repo:
        raise ValueError(f"Repositório GitHub inválido: {repo!r}.")
    if tag:
        if not _TAG_RE.match(tag) or ".." in tag:
            raise ValueError(f"Tag de release inválida: {tag!r}.")
        url = f"https://api.github.com/repos/{repo}/releases/tags/{quote(tag, safe='')}"
        payload = _fetch_api_json_bounded(client, url)
        releases = [payload] if isinstance(payload, dict) else []
    else:
        url = f"https://api.github.com/repos/{repo}/releases?per_page=30"
        payload = _fetch_api_json_bounded(client, url)
        if not isinstance(payload, list):
            raise RuntimeError(f"Resposta inválida da API GitHub ao listar releases de '{repo}'.")
        releases = [
            rel
            for rel in payload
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
        archive_url = assets.get("aneel-tarifas.v1.json.gz", "")
        if manifest_url and archive_url:
            return str(rel.get("tag_name", "")), manifest_url, archive_url

    target_desc = f"tag '{tag}'" if tag else f"prefixo '{_DATA_TAG_PREFIX}*'"
    raise RuntimeError(
        f"Nenhum release de dados encontrado em '{repo}' ({target_desc}) contendo "
        "`manifest.json` e `aneel-tarifas.v1.json.gz`."
    )


def _download_streaming_safe(
    client: httpx.Client,
    url: str,
    dest: Path,
    *,
    max_bytes: int,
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
                    urljoin(current_url, location),
                    allowed_hosts=allowed_hosts,
                )
                continue

            resp.raise_for_status()
            content_length = resp.headers.get("content-length")
            if content_length is not None:
                try:
                    parsed_length: int | None = int(content_length)
                except ValueError:
                    parsed_length = None
                if parsed_length is not None and parsed_length > max_bytes:
                    raise ValueError(
                        f"Download excedeu limite máximo de {max_bytes} bytes para {current_url}."
                    )

            total_bytes = 0
            with dest.open("wb") as fh:
                for chunk in resp.iter_bytes(chunk_size=65_536):
                    if not chunk:
                        continue
                    total_bytes += len(chunk)
                    if total_bytes > max_bytes:
                        raise ValueError(
                            f"Download excedeu limite máximo de {max_bytes} bytes "
                            f"para {current_url}."
                        )
                    fh.write(chunk)
            return compute_file_sha256(dest).lower()

    raise ValueError(f"Limite máximo de redirects ({max_redirects}) excedido para {url}.")


def _make_temp_path(dest_dir: Path, prefix: str, suffix: str) -> Path:
    with tempfile.NamedTemporaryFile(
        dir=dest_dir,
        prefix=prefix,
        suffix=suffix,
        delete=False,
    ) as fh:
        return Path(fh.name)


def sync_aneel_catalog(
    *,
    repo: str | None = None,
    tag: str | None = None,
    manifest_url: str | None = None,
    archive_url: str | None = None,
    local_dir: Path | None = None,
    target_dir: Path | None = None,
    force: bool = False,
    client: httpx.Client | None = None,
    allowed_hosts: tuple[str, ...] = GITHUB_RELEASE_ALLOWED_HOSTS,
    max_archive_bytes: int = MAX_ANEEL_ARCHIVE_BYTES,
    max_json_bytes: int = MAX_ANEEL_JSON_BYTES,
) -> AneelSyncResult:
    """Baixa/instala snapshot ANEEL validando tamanho, `archive_sha256` e `json_sha256`."""
    dest_dir = get_aneel_data_dir(target_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_manifest = dest_dir / "manifest.json"

    own_client = False
    active_client: httpx.Client | None = client
    tmp_manifest = _make_temp_path(dest_dir, ".aneel-manifest-", ".tmp")
    tmp_gz = _make_temp_path(dest_dir, ".aneel-archive-", ".tmp")
    tmp_json = _make_temp_path(dest_dir, ".aneel-json-", ".tmp")

    try:
        origin_desc: str
        manifest_raw: dict[str, Any]
        local_archive_path: Path | None = None

        if local_dir is not None:
            src_manifest_path = local_dir / "manifest.json"
            if src_manifest_path.is_symlink() or not src_manifest_path.resolve().is_relative_to(
                local_dir.resolve()
            ):
                raise ValueError(
                    "manifest.json local não pode ser symlink ou escapar do diretório."
                )
            if not src_manifest_path.is_file():
                raise FileNotFoundError(f"Arquivo manifest.json não encontrado em '{local_dir}'.")
            if src_manifest_path.stat().st_size > _MAX_MANIFEST_BYTES:
                raise ValueError("manifest.json excede limite máximo seguro.")
            manifest_raw = json.loads(src_manifest_path.read_text(encoding="utf-8"))
            manifest = AneelTarifasManifest.model_validate(manifest_raw)
            local_archive_path = local_dir / manifest.archive_filename
            if local_archive_path.is_symlink() or not local_archive_path.resolve().is_relative_to(
                local_dir.resolve()
            ):
                raise ValueError(
                    f"Arquivo '{manifest.archive_filename}' não pode ser symlink ou escapar do dir."
                )
            if not local_archive_path.is_file():
                raise FileNotFoundError(
                    f"Arquivo '{manifest.archive_filename}' não encontrado em '{local_dir}'."
                )
            origin_desc = local_dir.name or "local"
        else:
            if active_client is None:
                httpx_mod = _require_httpx()
                active_client = httpx_mod.Client(
                    timeout=60.0,
                    follow_redirects=False,
                    headers={"Accept": "application/vnd.github+json", "User-Agent": "direitos-br"},
                )
                own_client = True

            if manifest_url is not None:
                resolved_manifest_url = manifest_url
                origin_desc = resolved_manifest_url
            else:
                target_repo = repo or os.environ.get("DIREITOS_BR_DATA_REPO") or DEFAULT_GITHUB_REPO
                _, resolved_manifest_url, release_archive = _select_github_release_assets(
                    active_client, target_repo, tag
                )
                if archive_url is None:
                    archive_url = release_archive
                origin_desc = f"github:{target_repo}"

            _download_streaming_safe(
                active_client,
                resolved_manifest_url,
                tmp_manifest,
                max_bytes=_MAX_MANIFEST_BYTES,
                allowed_hosts=allowed_hosts,
            )
            manifest_raw = json.loads(tmp_manifest.read_text(encoding="utf-8"))
            manifest = AneelTarifasManifest.model_validate(manifest_raw)
            if archive_url is None:
                archive_url = urljoin(resolved_manifest_url, manifest.archive_filename)

        if manifest.archive_bytes > max_archive_bytes:
            raise ValueError(
                f"archive_bytes ({manifest.archive_bytes}) excede limite ({max_archive_bytes})."
            )
        if manifest.json_bytes > max_json_bytes:
            raise ValueError(
                f"json_bytes ({manifest.json_bytes}) excede limite ({max_json_bytes})."
            )

        dest_archive = dest_dir / manifest.archive_filename
        if (
            dest_archive.is_symlink()
            or not dest_archive.resolve().is_relative_to(dest_dir.resolve())
            or dest_manifest.is_symlink()
        ):
            raise ValueError("Destino de instalação contém symlink inválido.")

        if not force and dest_archive.is_file() and dest_manifest.is_file():
            existing_manifest_ok = False
            try:
                existing_m = AneelTarifasManifest.model_validate(
                    json.loads(dest_manifest.read_text(encoding="utf-8"))
                )
                existing_manifest_ok = (
                    existing_m.archive_sha256 == manifest.archive_sha256
                    and existing_m.json_sha256 == manifest.json_sha256
                    and existing_m.semantic_sha256 == manifest.semantic_sha256
                )
            except Exception:
                existing_manifest_ok = False
            if existing_manifest_ok:
                existing_sha = compute_file_sha256(dest_archive).lower()
                if (
                    existing_sha == manifest.archive_sha256
                    and dest_archive.stat().st_size == manifest.archive_bytes
                ):
                    return AneelSyncResult(
                        snapshot_tag=manifest.snapshot_tag,
                        atualizado=False,
                        archive_path=str(dest_archive),
                        manifest_path=str(dest_manifest),
                        archive_sha256=manifest.archive_sha256,
                        json_sha256=manifest.json_sha256,
                        semantic_sha256=manifest.semantic_sha256,
                        total_distribuidoras=manifest.total_distribuidoras,
                        origem=origin_desc,
                    )

        if local_archive_path is not None:
            actual_size = local_archive_path.stat().st_size
            if actual_size > max_archive_bytes or actual_size != manifest.archive_bytes:
                raise ValueError(
                    f"Tamanho divergente em '{manifest.archive_filename}': esperado "
                    f"{manifest.archive_bytes} bytes, obtido {actual_size} bytes."
                )
            tmp_gz.write_bytes(local_archive_path.read_bytes())
            actual_archive_sha = compute_file_sha256(tmp_gz).lower()
        else:
            assert archive_url is not None
            assert active_client is not None
            actual_archive_sha = _download_streaming_safe(
                active_client,
                archive_url,
                tmp_gz,
                max_bytes=min(max_archive_bytes, manifest.archive_bytes),
                allowed_hosts=allowed_hosts,
            )
            actual_size = tmp_gz.stat().st_size
            if actual_size != manifest.archive_bytes:
                raise ValueError(
                    f"Tamanho divergente em '{manifest.archive_filename}': esperado "
                    f"{manifest.archive_bytes} bytes, obtido {actual_size} bytes."
                )

        if actual_archive_sha != manifest.archive_sha256:
            raise ValueError(
                f"Falha de integridade archive_sha256 em '{manifest.archive_filename}' "
                f"(esperado {manifest.archive_sha256}, obtido {actual_archive_sha})."
            )

        extract_gzip_file_bounded(
            tmp_gz,
            tmp_json,
            max_bytes=min(max_json_bytes, manifest.json_bytes),
        )
        actual_json_size = tmp_json.stat().st_size
        if actual_json_size != manifest.json_bytes:
            raise ValueError(
                f"Tamanho JSON divergente após gunzip: esperado {manifest.json_bytes} bytes, "
                f"obtido {actual_json_size} bytes."
            )
        actual_json_sha = compute_file_sha256(tmp_json).lower()
        if actual_json_sha != manifest.json_sha256:
            raise ValueError(
                f"Falha de integridade json_sha256 após gunzip "
                f"(esperado {manifest.json_sha256}, obtido {actual_json_sha})."
            )

        # Valida schema completo antes de promover arquivos atomicamente
        decoded = AneelTarifasPayload.from_compact_payload(
            json.loads(tmp_json.read_text(encoding="utf-8"))
        )

        tmp_manifest.write_text(
            json.dumps(manifest_raw, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp_gz, dest_archive)
        os.replace(tmp_manifest, dest_manifest)
        clear_aneel_catalog_cache()

        return AneelSyncResult(
            snapshot_tag=manifest.snapshot_tag,
            atualizado=True,
            archive_path=str(dest_archive),
            manifest_path=str(dest_manifest),
            archive_sha256=manifest.archive_sha256,
            json_sha256=manifest.json_sha256,
            semantic_sha256=manifest.semantic_sha256,
            total_distribuidoras=len(decoded.distribuidoras),
            origem=origin_desc,
        )
    finally:
        tmp_gz.unlink(missing_ok=True)
        tmp_json.unlink(missing_ok=True)
        tmp_manifest.unlink(missing_ok=True)
        if own_client and active_client is not None:
            active_client.close()


__all__ = ["DEFAULT_GITHUB_REPO", "sync_aneel_catalog"]
