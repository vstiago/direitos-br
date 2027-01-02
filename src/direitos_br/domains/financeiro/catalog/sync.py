"""Sincronização verificada por SHA-256 dos snapshots BCB Crédito PF (`data-bcb-*`)."""

from __future__ import annotations

import hashlib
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

from direitos_br.domains.financeiro.catalog.models import (
    ALLOWED_ARCHIVE_FILENAME,
    BcbCreditoManifest,
    BcbCreditoPayload,
    BcbSyncResult,
)
from direitos_br.domains.financeiro.catalog.store import (
    MAX_BCB_ARCHIVE_BYTES,
    MAX_BCB_JSON_BYTES,
    clear_bcb_catalog_cache,
    get_bcb_data_dir,
)

if TYPE_CHECKING:
    import httpx

DEFAULT_GITHUB_REPO = "vstiago/direitos-br"
_DATA_TAG_PREFIX = "data-bcb-"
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
            "Sincronização remota BCB requer `httpx`. "
            "Instale com: pip install 'direitos-br[http]' ou use `--from-dir`."
        ) from exc
    return _httpx


def _fetch_bytes_bounded(
    client: httpx.Client,
    url: str,
    *,
    allowed_hosts: tuple[str, ...],
    max_bytes: int,
) -> bytes:
    current_url = assert_safe_https_url(url, allowed_hosts=allowed_hosts)
    for hop in range(_MAX_REDIRECTS + 1):
        with client.stream("GET", current_url, follow_redirects=False) as resp:
            if resp.status_code in _REDIRECT_STATUSES:
                if hop >= _MAX_REDIRECTS:
                    raise ValueError(f"Limite de redirects excedido para {current_url}.")
                location = resp.headers.get("location")
                if not location:
                    raise ValueError(f"Redirect HTTP {resp.status_code} sem Location.")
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
                if total > max_bytes:
                    raise ValueError(f"Resposta excedeu limite seguro de {max_bytes} bytes.")
                chunks.append(chunk)
            return b"".join(chunks)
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
            raise ValueError(f"Tag inválida: {tag!r}.")
        api_url = f"https://api.github.com/repos/{repo}/releases/tags/{quote(tag, safe='')}"
        raw = _fetch_bytes_bounded(
            client, api_url, allowed_hosts=("api.github.com",), max_bytes=_MAX_API_JSON_BYTES
        )
        releases = [json.loads(raw.decode("utf-8"))]
    else:
        api_url = f"https://api.github.com/repos/{repo}/releases?per_page=30"
        raw = _fetch_bytes_bounded(
            client, api_url, allowed_hosts=("api.github.com",), max_bytes=_MAX_API_JSON_BYTES
        )
        releases = json.loads(raw.decode("utf-8"))

    for rel in releases:
        if not isinstance(rel, dict):
            continue
        rel_tag = str(rel.get("tag_name", ""))
        if not rel_tag.startswith(_DATA_TAG_PREFIX):
            continue
        assets = {
            str(a.get("name", "")): str(a.get("browser_download_url", ""))
            for a in rel.get("assets", []) or []
            if isinstance(a, dict)
        }
        m_url = assets.get("manifest.json", "")
        a_url = assets.get(ALLOWED_ARCHIVE_FILENAME, "")
        if m_url and a_url:
            return rel_tag, m_url, a_url
    raise ValueError(
        f"Nenhuma Release '{_DATA_TAG_PREFIX}*' com `manifest.json` e "
        f"`{ALLOWED_ARCHIVE_FILENAME}` encontrada em {repo}."
    )


def _install_verified_pair(
    manifest_bytes: bytes,
    archive_bytes: bytes,
    *,
    dest_dir: Path,
    force: bool,
) -> BcbSyncResult:
    if len(manifest_bytes) > _MAX_MANIFEST_BYTES:
        raise ValueError("manifest.json BCB excede limite seguro.")
    if len(archive_bytes) > MAX_BCB_ARCHIVE_BYTES:
        raise ValueError(f"{ALLOWED_ARCHIVE_FILENAME} excede limite seguro.")

    manifest = BcbCreditoManifest.model_validate(json.loads(manifest_bytes.decode("utf-8")))
    if len(archive_bytes) != manifest.archive_bytes:
        raise ValueError(
            f"Tamanho divergente em {ALLOWED_ARCHIVE_FILENAME}: "
            f"esperado {manifest.archive_bytes}, recebido {len(archive_bytes)}."
        )

    dest_dir.mkdir(parents=True, exist_ok=True)
    final_manifest = dest_dir / "manifest.json"
    final_archive = dest_dir / ALLOWED_ARCHIVE_FILENAME

    with tempfile.TemporaryDirectory(prefix="direitos-br-bcb-sync-", dir=dest_dir) as tmp_str:
        tmp_dir = Path(tmp_str)
        tmp_archive = tmp_dir / ALLOWED_ARCHIVE_FILENAME
        tmp_json = tmp_dir / "bcb-credito.v1.json"
        tmp_manifest = tmp_dir / "manifest.json"

        tmp_archive.write_bytes(archive_bytes)
        actual_archive_sha = compute_file_sha256(tmp_archive).lower()
        if actual_archive_sha != manifest.archive_sha256:
            raise ValueError(
                f"SHA-256 divergente em {ALLOWED_ARCHIVE_FILENAME}: "
                f"esperado {manifest.archive_sha256}, obtido {actual_archive_sha}."
            )

        extract_gzip_file_bounded(
            tmp_archive,
            tmp_json,
            max_bytes=min(MAX_BCB_JSON_BYTES, manifest.json_bytes),
        )
        if tmp_json.stat().st_size != manifest.json_bytes:
            raise ValueError("Tamanho JSON descomprimido diverge do manifest BCB.")
        actual_json_sha = compute_file_sha256(tmp_json).lower()
        if actual_json_sha != manifest.json_sha256:
            raise ValueError("SHA-256 do JSON descomprimido diverge do manifest BCB.")
        BcbCreditoPayload.from_compact_payload(json.loads(tmp_json.read_text(encoding="utf-8")))

        expected_manifest_sha = hashlib.sha256(manifest_bytes).hexdigest().lower()
        already_synced = (
            not force
            and not final_archive.is_symlink()
            and not final_manifest.is_symlink()
            and final_archive.is_file()
            and final_manifest.is_file()
            and compute_file_sha256(final_archive).lower() == manifest.archive_sha256
            and compute_file_sha256(final_manifest).lower() == expected_manifest_sha
        )
        if not already_synced:
            tmp_manifest.write_bytes(manifest_bytes)
            os.replace(tmp_archive, final_archive)
            os.replace(tmp_manifest, final_manifest)
            clear_bcb_catalog_cache()

    return BcbSyncResult(
        atualizado=not already_synced,
        snapshot_tag=manifest.snapshot_tag,
        as_of=manifest.as_of,
        archive_path=str(final_archive),
        manifest_path=str(final_manifest),
        archive_bytes=manifest.archive_bytes,
        archive_sha256=manifest.archive_sha256,
        semantic_sha256=manifest.semantic_sha256,
        total_modalidades=manifest.total_modalidades,
        sgs_start_ym=manifest.sgs_start_ym,
        sgs_end_ym=manifest.sgs_end_ym,
        total_instituicoes_rdr=manifest.total_instituicoes_rdr,
        rdr_ultimo_trimestre=manifest.rdr_ultimo_trimestre,
        total_empresas_consumidor_gov=manifest.total_empresas_consumidor_gov,
    )


def sync_bcb_catalog(
    *,
    repo: str | None = None,
    tag: str | None = None,
    manifest_url: str | None = None,
    archive_url: str | None = None,
    local_dir: Path | None = None,
    target_dir: Path | None = None,
    force: bool = False,
) -> BcbSyncResult:
    """Instala/atualiza `bcb-credito.v1.json.gz` + `manifest.json` com verificação SHA-256."""
    dest_dir = get_bcb_data_dir(target_dir)
    if local_dir is not None:
        m_path = local_dir / "manifest.json"
        a_path = local_dir / ALLOWED_ARCHIVE_FILENAME
        if m_path.is_symlink() or a_path.is_symlink():
            raise ValueError(f"Symlink rejeitado por segurança em '{local_dir}'.")
        if not m_path.is_file() or not a_path.is_file():
            raise FileNotFoundError(
                f"Diretório local '{local_dir}' deve conter `manifest.json` e "
                f"`{ALLOWED_ARCHIVE_FILENAME}`."
            )
        if m_path.stat().st_size > _MAX_MANIFEST_BYTES:
            raise ValueError(
                f"manifest.json em '{local_dir}' excede limite seguro ({_MAX_MANIFEST_BYTES} B)."
            )
        if a_path.stat().st_size > MAX_BCB_ARCHIVE_BYTES:
            raise ValueError(
                f"{ALLOWED_ARCHIVE_FILENAME} em '{local_dir}' excede limite seguro "
                f"({MAX_BCB_ARCHIVE_BYTES} B)."
            )
        return _install_verified_pair(
            m_path.read_bytes(),
            a_path.read_bytes(),
            dest_dir=dest_dir,
            force=force,
        )

    httpx_mod = _require_httpx()
    with httpx_mod.Client(
        timeout=httpx_mod.Timeout(30.0),
        headers={"User-Agent": "direitos-br-sync-bcb/1.0"},
    ) as client:
        if manifest_url and archive_url:
            m_url, a_url = manifest_url, archive_url
        elif manifest_url or archive_url:
            raise ValueError("Informe ambas `--manifest-url` e `--archive-url` ou nenhuma.")
        else:
            _, m_url, a_url = _select_github_release_assets(
                client, repo or DEFAULT_GITHUB_REPO, tag
            )
        m_bytes = _fetch_bytes_bounded(
            client,
            m_url,
            allowed_hosts=GITHUB_RELEASE_ALLOWED_HOSTS,
            max_bytes=_MAX_MANIFEST_BYTES,
        )
        a_bytes = _fetch_bytes_bounded(
            client,
            a_url,
            allowed_hosts=GITHUB_RELEASE_ALLOWED_HOSTS,
            max_bytes=MAX_BCB_ARCHIVE_BYTES,
        )

    return _install_verified_pair(m_bytes, a_bytes, dest_dir=dest_dir, force=force)


__all__ = ["DEFAULT_GITHUB_REPO", "sync_bcb_catalog"]
