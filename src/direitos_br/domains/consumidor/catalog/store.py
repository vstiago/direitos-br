"""Store offline cacheado em memória e consultas indexadas do catálogo ANEEL v1."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from ecobr_core.snapshots import compute_file_sha256, extract_gzip_file_bounded

from direitos_br.domains.consumidor.catalog.models import (
    VALID_UFS,
    AneelCatalogStatus,
    AneelDistribuidoraTarifa,
    AneelTarifasManifest,
    AneelTarifasPayload,
    normalize_cnpj_strict,
    normalize_sigla,
)

MAX_ANEEL_ARCHIVE_BYTES = 1 * 1024 * 1024  # 1 MiB (snapshot alvo < 60 KB)
MAX_ANEEL_JSON_BYTES = 8 * 1024 * 1024  # 8 MiB descomprimido

_SYNC_INSTRUCTION = (
    "Execute `direitos-br data sync aneel` para baixar o snapshot verificado de tarifas "
    "ANEEL (licença ODbL)."
)


class AneelCatalogUnavailableError(RuntimeError):
    """Erro emitido quando o catálogo offline ANEEL está ausente, corrompido ou inválido."""


def _assert_regular_child(base_dir: Path, filename: str) -> Path:
    if ".." in filename or "/" in filename or "\\" in filename:
        raise AneelCatalogUnavailableError(f"Nome de arquivo inválido: {filename!r}.")
    candidate = base_dir / filename
    if candidate.is_symlink():
        raise AneelCatalogUnavailableError(f"Symlink rejeitado por segurança em '{candidate}'.")
    resolved_base = base_dir.resolve()
    resolved_child = candidate.resolve()
    if not resolved_child.is_relative_to(resolved_base):
        raise AneelCatalogUnavailableError(
            f"Caminho fora do diretório do catálogo rejeitado: '{filename}'."
        )
    return candidate


@dataclass(frozen=True)
class _CacheEntry:
    fingerprint: tuple[str, int, int, int, int]
    manifest: AneelTarifasManifest
    payload: AneelTarifasPayload
    by_cnpj: dict[str, AneelDistribuidoraTarifa]
    by_sigla: dict[str, AneelDistribuidoraTarifa]
    by_uf: dict[str, tuple[AneelDistribuidoraTarifa, ...]]


_CACHE: dict[str, _CacheEntry] = {}


def clear_aneel_catalog_cache() -> None:
    """Limpa o cache em memória do catálogo ANEEL."""
    _CACHE.clear()


def _repo_web_fallback_dir() -> Path | None:
    candidate = Path(__file__).resolve().parents[5] / "web" / "data" / "aneel"
    if (candidate / "manifest.json").is_file():
        return candidate
    return None


def get_aneel_data_dir(override_dir: Path | None = None) -> Path:
    """Resolve diretório local de dados ANEEL (`override` / env / `platformdirs` / fallback dev)."""
    if override_dir is not None:
        return override_dir

    env_aneel = os.environ.get("DIREITOS_BR_ANEEL_DATA_DIR", "").strip()
    if env_aneel:
        return Path(env_aneel).expanduser()

    env_root = os.environ.get("DIREITOS_BR_DATA_DIR", "").strip()
    if env_root:
        return Path(env_root).expanduser() / "aneel"

    try:
        from platformdirs import user_data_dir

        base_dir = Path(user_data_dir("direitos-br", "direitos-br"))
    except ImportError:
        base_dir = Path.home() / ".local" / "share" / "direitos-br"

    return base_dir / "aneel"


def resolve_aneel_data_dir(data_dir: Path | None = None) -> Path:
    """Resolve diretório efetivo de leitura (com fallback `web/data/aneel` em dev)."""
    if data_dir is not None:
        return data_dir
    if os.environ.get("DIREITOS_BR_ANEEL_DATA_DIR", "").strip():
        return get_aneel_data_dir()
    if os.environ.get("DIREITOS_BR_DATA_DIR", "").strip():
        return get_aneel_data_dir()
    xdg_dir = get_aneel_data_dir()
    if (xdg_dir / "manifest.json").is_file():
        return xdg_dir
    fallback = _repo_web_fallback_dir()
    return fallback if fallback is not None else xdg_dir


def resolve_aneel_manifest_path(data_dir: Path | None = None) -> Path:
    """Retorna o caminho esperado de `manifest.json` do catálogo ANEEL."""
    return resolve_aneel_data_dir(data_dir) / "manifest.json"


def resolve_aneel_archive_path(data_dir: Path | None = None) -> Path:
    """Retorna o caminho esperado do arquivo compactado do catálogo ANEEL."""
    return resolve_aneel_data_dir(data_dir) / "aneel-tarifas.v1.json.gz"


def _load_verified_entry(data_dir: Path | None = None) -> _CacheEntry:
    effective_dir = resolve_aneel_data_dir(data_dir)
    manifest_path = _assert_regular_child(effective_dir, "manifest.json")
    if not manifest_path.is_file():
        raise AneelCatalogUnavailableError(
            f"Catálogo offline ANEEL não encontrado em '{effective_dir}'. {_SYNC_INSTRUCTION}"
        )

    manifest_stat = manifest_path.stat()
    if manifest_stat.st_size > 2 * 1024 * 1024:
        raise AneelCatalogUnavailableError(
            f"Manifest ANEEL excede limite seguro em '{manifest_path}'."
        )

    try:
        manifest_raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest = AneelTarifasManifest.model_validate(manifest_raw)
    except Exception as exc:
        raise AneelCatalogUnavailableError(
            f"Manifest ANEEL inválido em '{manifest_path}': {exc}"
        ) from exc

    if manifest.archive_bytes > MAX_ANEEL_ARCHIVE_BYTES:
        raise AneelCatalogUnavailableError(
            f"Arquivo ANEEL excede limite seguro ({manifest.archive_bytes} > "
            f"{MAX_ANEEL_ARCHIVE_BYTES} bytes)."
        )
    if manifest.json_bytes > MAX_ANEEL_JSON_BYTES:
        raise AneelCatalogUnavailableError(
            f"JSON ANEEL excede limite seguro ({manifest.json_bytes} > "
            f"{MAX_ANEEL_JSON_BYTES} bytes)."
        )

    archive_path = _assert_regular_child(effective_dir, manifest.archive_filename)
    if not archive_path.is_file():
        raise AneelCatalogUnavailableError(
            f"Arquivo '{manifest.archive_filename}' não encontrado em '{effective_dir}'. "
            f"{_SYNC_INSTRUCTION}"
        )

    archive_stat = archive_path.stat()
    cache_key = str(effective_dir.resolve())
    fingerprint = (
        cache_key,
        manifest_stat.st_mtime_ns,
        manifest_stat.st_size,
        archive_stat.st_mtime_ns,
        archive_stat.st_size,
    )
    cached = _CACHE.get(cache_key)
    if cached is not None and cached.fingerprint == fingerprint:
        return cached

    if archive_stat.st_size != manifest.archive_bytes:
        raise AneelCatalogUnavailableError(
            f"Tamanho divergente em '{archive_path.name}': esperado {manifest.archive_bytes} "
            f"bytes, encontrado {archive_stat.st_size} bytes."
        )
    actual_archive_sha = compute_file_sha256(archive_path).lower()
    if actual_archive_sha != manifest.archive_sha256:
        raise AneelCatalogUnavailableError(
            f"SHA-256 divergente em '{archive_path.name}': esperado {manifest.archive_sha256}, "
            f"obtido {actual_archive_sha}."
        )

    with tempfile.TemporaryDirectory(prefix="direitos-br-aneel-read-") as tmp_str:
        tmp_json = Path(tmp_str) / "aneel-tarifas.v1.json"
        try:
            extract_gzip_file_bounded(
                archive_path,
                tmp_json,
                max_bytes=min(MAX_ANEEL_JSON_BYTES, manifest.json_bytes),
            )
        except Exception as exc:
            raise AneelCatalogUnavailableError(
                f"Falha ao descomprimir '{archive_path.name}' dentro do limite seguro: {exc}"
            ) from exc

        actual_json_size = tmp_json.stat().st_size
        if actual_json_size != manifest.json_bytes:
            raise AneelCatalogUnavailableError(
                f"Tamanho JSON divergente após descompressão: esperado {manifest.json_bytes} "
                f"bytes, obtido {actual_json_size} bytes."
            )
        actual_json_sha = compute_file_sha256(tmp_json).lower()
        if actual_json_sha != manifest.json_sha256:
            raise AneelCatalogUnavailableError(
                f"SHA-256 JSON divergente após descompressão: esperado {manifest.json_sha256}, "
                f"obtido {actual_json_sha}."
            )
        try:
            raw_payload = json.loads(tmp_json.read_text(encoding="utf-8"))
            payload = AneelTarifasPayload.from_compact_payload(raw_payload)
        except Exception as exc:
            raise AneelCatalogUnavailableError(
                f"Payload JSON ANEEL inválido ou corrompido: {exc}"
            ) from exc

    by_cnpj: dict[str, AneelDistribuidoraTarifa] = {}
    by_sigla: dict[str, AneelDistribuidoraTarifa] = {}
    uf_buckets: dict[str, list[AneelDistribuidoraTarifa]] = {}
    for dist in payload.distribuidoras:
        if dist.cnpj is not None:
            by_cnpj[dist.cnpj] = dist
        by_sigla[normalize_sigla(dist.sigla)] = dist
        for uf in dist.ufs:
            uf_buckets.setdefault(uf.upper(), []).append(dist)

    entry = _CacheEntry(
        fingerprint=fingerprint,
        manifest=manifest,
        payload=payload,
        by_cnpj=by_cnpj,
        by_sigla=by_sigla,
        by_uf={uf: tuple(items) for uf, items in uf_buckets.items()},
    )
    _CACHE[cache_key] = entry
    return entry


def load_aneel_tarifas(data_dir: Path | None = None) -> AneelTarifasPayload:
    """Carrega (com cache e validação SHA-256) o snapshot offline de tarifas ANEEL."""
    return _load_verified_entry(data_dir).payload


def is_aneel_catalog_available(data_dir: Path | None = None) -> bool:
    """Informa rapidamente se o catálogo ANEEL local existe e passa nas checagens mínimas."""
    effective_dir = resolve_aneel_data_dir(data_dir)
    try:
        manifest_path = _assert_regular_child(effective_dir, "manifest.json")
        if not manifest_path.is_file():
            return False
        manifest = AneelTarifasManifest.model_validate(
            json.loads(manifest_path.read_text(encoding="utf-8"))
        )
        archive_path = _assert_regular_child(effective_dir, manifest.archive_filename)
    except Exception:
        return False
    return archive_path.is_file() and archive_path.stat().st_size > 0


def get_aneel_catalog_status(data_dir: Path | None = None) -> AneelCatalogStatus:
    """Retorna metadados e integridade do catálogo offline ANEEL."""
    effective_dir = resolve_aneel_data_dir(data_dir)
    manifest_path = effective_dir / "manifest.json"
    if not manifest_path.exists() and not manifest_path.is_symlink():
        return AneelCatalogStatus(
            disponivel=False,
            data_dir=str(effective_dir),
            instrucao_sync=_SYNC_INSTRUCTION,
        )
    try:
        entry = _load_verified_entry(data_dir)
    except AneelCatalogUnavailableError as exc:
        return AneelCatalogStatus(
            disponivel=False,
            data_dir=str(effective_dir),
            erro_integridade=str(exc),
            instrucao_sync=_SYNC_INSTRUCTION,
        )
    m = entry.manifest
    return AneelCatalogStatus(
        disponivel=True,
        data_dir=str(effective_dir),
        snapshot_tag=m.snapshot_tag,
        as_of=m.as_of,
        generated_at=m.generated_at,
        schema_version=m.schema_version,
        total_distribuidoras=len(entry.payload.distribuidoras),
        archive_sha256=m.archive_sha256,
        json_sha256=m.json_sha256,
        semantic_sha256=m.semantic_sha256,
        license=m.license,
        instrucao_sync=_SYNC_INSTRUCTION,
    )


def find_distribuidora_by_cnpj(
    cnpj: str,
    *,
    data_dir: Path | None = None,
) -> AneelDistribuidoraTarifa | None:
    """Busca distribuidora por CNPJ (14 dígitos; rejeita CPF de 11 dígitos)."""
    normalized = normalize_cnpj_strict(cnpj)
    return _load_verified_entry(data_dir).by_cnpj.get(normalized)


def find_distribuidora_by_sigla(
    sigla: str,
    *,
    data_dir: Path | None = None,
) -> AneelDistribuidoraTarifa | None:
    """Busca distribuidora por sigla/nome normalizado."""
    normalized = normalize_sigla(sigla)
    if not normalized:
        return None
    return _load_verified_entry(data_dir).by_sigla.get(normalized)


def list_distribuidoras_by_uf(
    uf: str,
    *,
    data_dir: Path | None = None,
) -> list[AneelDistribuidoraTarifa]:
    """Lista distribuidoras atendendo uma UF brasileira válida."""
    normalized = uf.strip().upper()
    if normalized not in VALID_UFS:
        raise ValueError(f"UF brasileira inválida: {uf!r}.")
    return list(_load_verified_entry(data_dir).by_uf.get(normalized, ()))


__all__ = [
    "MAX_ANEEL_ARCHIVE_BYTES",
    "MAX_ANEEL_JSON_BYTES",
    "AneelCatalogUnavailableError",
    "clear_aneel_catalog_cache",
    "find_distribuidora_by_cnpj",
    "find_distribuidora_by_sigla",
    "get_aneel_catalog_status",
    "get_aneel_data_dir",
    "is_aneel_catalog_available",
    "list_distribuidoras_by_uf",
    "load_aneel_tarifas",
    "resolve_aneel_archive_path",
    "resolve_aneel_data_dir",
    "resolve_aneel_manifest_path",
]
