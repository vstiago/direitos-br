"""Store offline cacheado em memória e consultas indexadas do catálogo BCB Crédito PF v1."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ecobr_core.snapshots import compute_file_sha256, extract_gzip_file_bounded

from direitos_br.domains.financeiro.catalog.models import (
    ALLOWED_ARCHIVE_FILENAME,
    BcbCatalogStatus,
    BcbCreditoManifest,
    BcbCreditoPayload,
    BcbRdrInstituicao,
    BcbSgsLookupResult,
    ConsumidorGovEmpresa,
    bps_to_pct,
    normalize_search_text,
    ym_to_offset,
)

MAX_BCB_ARCHIVE_BYTES = 1 * 1024 * 1024  # 1 MiB (orçamento alvo <= 150 KB)
MAX_BCB_JSON_BYTES = 8 * 1024 * 1024  # 8 MiB descomprimido
_CONGLOM_SUFFIX_RE = re.compile(r"\s*\(CONGLOMERADO\)\s*$", re.IGNORECASE)
_SPACE_RE = re.compile(r"\s+")

_SYNC_INSTRUCTION = (
    "Execute `direitos-br data sync bcb` para baixar o snapshot verificado de juros PF e "
    "ranking de reclamações do Banco Central (licença ODbL)."
)


def normalize_institution_key(nome: str) -> str:
    """Normaliza nome de instituição/conglomerado removendo sufixo '(conglomerado)'."""
    cleaned = _CONGLOM_SUFFIX_RE.sub("", normalize_search_text(nome))
    return _SPACE_RE.sub(" ", cleaned).strip()


class BcbCatalogUnavailableError(RuntimeError):
    """Erro emitido quando o catálogo offline BCB está ausente, corrompido ou inválido."""


def _compute_semantic_sha256(payload: dict[str, Any]) -> str:
    """Calcula SHA-256 semântico determinístico (autônomo, sem importar `etl/`)."""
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


def _assert_regular_child(base_dir: Path, filename: str) -> Path:
    if ".." in filename or "/" in filename or "\\" in filename:
        raise BcbCatalogUnavailableError(f"Nome de arquivo inválido: {filename!r}.")
    candidate = base_dir / filename
    if candidate.is_symlink():
        raise BcbCatalogUnavailableError(f"Symlink rejeitado por segurança em '{candidate}'.")
    resolved_base = base_dir.resolve()
    resolved_child = candidate.resolve()
    if not resolved_child.is_relative_to(resolved_base):
        raise BcbCatalogUnavailableError(
            f"Caminho fora do diretório do catálogo rejeitado: '{filename}'."
        )
    return candidate


@dataclass(frozen=True)
class _CacheEntry:
    fingerprint: tuple[str, int, int, int, int]
    manifest: BcbCreditoManifest
    payload: BcbCreditoPayload
    indexed_rdr: tuple[tuple[str | None, str, tuple[str, ...], BcbRdrInstituicao], ...]
    indexed_cg: tuple[tuple[str, str, tuple[str, ...], ConsumidorGovEmpresa], ...]


_CACHE: dict[str, _CacheEntry] = {}


def clear_bcb_catalog_cache() -> None:
    """Limpa o cache em memória do catálogo BCB."""
    _CACHE.clear()


def _repo_web_fallback_dir() -> Path | None:
    candidate = Path(__file__).resolve().parents[5] / "web" / "data" / "bcb"
    if (candidate / "manifest.json").is_file():
        return candidate
    return None


def get_bcb_data_dir(override_dir: Path | None = None) -> Path:
    """Resolve diretório local de dados BCB (`override` / env / `platformdirs`)."""
    if override_dir is not None:
        return override_dir

    env_bcb = os.environ.get("DIREITOS_BR_BCB_DATA_DIR", "").strip()
    if env_bcb:
        return Path(env_bcb).expanduser()

    env_root = os.environ.get("DIREITOS_BR_DATA_DIR", "").strip()
    if env_root:
        return Path(env_root).expanduser() / "bcb"

    try:
        from platformdirs import user_data_dir

        base_dir = Path(user_data_dir("direitos-br", "direitos-br"))
    except ImportError:
        base_dir = Path.home() / ".local" / "share" / "direitos-br"

    return base_dir / "bcb"


def resolve_bcb_data_dir(data_dir: Path | None = None) -> Path:
    """Resolve diretório efetivo de leitura (com fallback `web/data/bcb` em dev)."""
    if data_dir is not None:
        return data_dir
    if os.environ.get("DIREITOS_BR_BCB_DATA_DIR", "").strip():
        return get_bcb_data_dir()
    if os.environ.get("DIREITOS_BR_DATA_DIR", "").strip():
        return get_bcb_data_dir()
    xdg_dir = get_bcb_data_dir()
    if (xdg_dir / "manifest.json").is_file():
        return xdg_dir
    fallback = _repo_web_fallback_dir()
    return fallback if fallback is not None else xdg_dir


def resolve_bcb_manifest_path(data_dir: Path | None = None) -> Path:
    """Retorna o caminho esperado de `manifest.json` do catálogo BCB."""
    return resolve_bcb_data_dir(data_dir) / "manifest.json"


def resolve_bcb_archive_path(data_dir: Path | None = None) -> Path:
    """Retorna o caminho esperado do arquivo compactado do catálogo BCB."""
    return resolve_bcb_data_dir(data_dir) / ALLOWED_ARCHIVE_FILENAME


def _load_verified_entry(data_dir: Path | None = None) -> _CacheEntry:
    effective_dir = resolve_bcb_data_dir(data_dir)
    manifest_path = _assert_regular_child(effective_dir, "manifest.json")
    if not manifest_path.is_file():
        raise BcbCatalogUnavailableError(
            f"Catálogo offline BCB não encontrado em '{effective_dir}'. {_SYNC_INSTRUCTION}"
        )

    manifest_stat = manifest_path.stat()
    if manifest_stat.st_size > 2 * 1024 * 1024:
        raise BcbCatalogUnavailableError(f"Manifest BCB excede limite seguro em '{manifest_path}'.")

    try:
        manifest_raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest = BcbCreditoManifest.model_validate(manifest_raw)
    except Exception as exc:
        raise BcbCatalogUnavailableError(
            f"Manifest BCB inválido em '{manifest_path}': {exc}"
        ) from exc

    if manifest.archive_bytes > MAX_BCB_ARCHIVE_BYTES:
        raise BcbCatalogUnavailableError(
            f"Arquivo BCB excede limite seguro ({manifest.archive_bytes} > "
            f"{MAX_BCB_ARCHIVE_BYTES} bytes)."
        )
    if manifest.json_bytes > MAX_BCB_JSON_BYTES:
        raise BcbCatalogUnavailableError(
            f"JSON BCB excede limite seguro ({manifest.json_bytes} > {MAX_BCB_JSON_BYTES} bytes)."
        )

    archive_path = _assert_regular_child(effective_dir, manifest.archive_filename)
    if not archive_path.is_file():
        raise BcbCatalogUnavailableError(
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
        raise BcbCatalogUnavailableError(
            f"Tamanho divergente em '{archive_path.name}': esperado {manifest.archive_bytes} "
            f"bytes, encontrado {archive_stat.st_size} bytes."
        )
    actual_archive_sha = compute_file_sha256(archive_path).lower()
    if actual_archive_sha != manifest.archive_sha256:
        raise BcbCatalogUnavailableError(
            f"SHA-256 divergente em '{archive_path.name}': esperado {manifest.archive_sha256}, "
            f"obtido {actual_archive_sha}."
        )

    with tempfile.TemporaryDirectory(prefix="direitos-br-bcb-read-") as tmp_str:
        tmp_json = Path(tmp_str) / "bcb-credito.v1.json"
        try:
            extract_gzip_file_bounded(
                archive_path,
                tmp_json,
                max_bytes=min(MAX_BCB_JSON_BYTES, manifest.json_bytes),
            )
        except Exception as exc:
            raise BcbCatalogUnavailableError(
                f"Falha ao descomprimir '{archive_path.name}' dentro do limite seguro: {exc}"
            ) from exc

        actual_json_size = tmp_json.stat().st_size
        if actual_json_size != manifest.json_bytes:
            raise BcbCatalogUnavailableError(
                f"Tamanho JSON divergente após descompressão: esperado {manifest.json_bytes} "
                f"bytes, obtido {actual_json_size} bytes."
            )
        actual_json_sha = compute_file_sha256(tmp_json).lower()
        if actual_json_sha != manifest.json_sha256:
            raise BcbCatalogUnavailableError(
                f"SHA-256 JSON divergente após descompressão: esperado {manifest.json_sha256}, "
                f"obtido {actual_json_sha}."
            )
        try:
            raw_payload = json.loads(tmp_json.read_text(encoding="utf-8"))
            payload = BcbCreditoPayload.from_compact_payload(raw_payload)
        except Exception as exc:
            raise BcbCatalogUnavailableError(
                f"Payload JSON BCB inválido ou corrompido: {exc}"
            ) from exc

        actual_semantic_sha = _compute_semantic_sha256(raw_payload).lower()
        if actual_semantic_sha != manifest.semantic_sha256:
            raise BcbCatalogUnavailableError(
                f"semantic_sha256 divergente do manifesto: esperado {manifest.semantic_sha256}, "
                f"obtido {actual_semantic_sha}."
            )
        if payload.sgs.months_count != manifest.sgs_months_count:
            raise BcbCatalogUnavailableError(
                f"Contagem sgs_months_count diverge do manifesto: "
                f"{payload.sgs.months_count} != {manifest.sgs_months_count}."
            )
        if len(payload.sgs.series) != manifest.total_modalidades:
            raise BcbCatalogUnavailableError(
                f"Contagem total_modalidades diverge do manifesto: "
                f"{len(payload.sgs.series)} != {manifest.total_modalidades}."
            )
        if len(payload.rdr.instituicoes) != manifest.total_instituicoes_rdr:
            raise BcbCatalogUnavailableError(
                f"Contagem total_instituicoes_rdr diverge do manifesto: "
                f"{len(payload.rdr.instituicoes)} != {manifest.total_instituicoes_rdr}."
            )
        actual_cg_count = (
            len(payload.consumidor_gov_opcional.empresas)
            if payload.consumidor_gov_opcional is not None
            else 0
        )
        if actual_cg_count != manifest.total_empresas_consumidor_gov:
            raise BcbCatalogUnavailableError(
                f"Contagem total_empresas_consumidor_gov diverge do manifesto: "
                f"{actual_cg_count} != {manifest.total_empresas_consumidor_gov}."
            )

    indexed = tuple(
        (
            inst.cnpj8,
            normalize_search_text(inst.nome),
            tuple(normalize_search_text(a) for a in inst.aliases),
            inst,
        )
        for inst in payload.rdr.instituicoes
    )
    cg_block = payload.consumidor_gov_opcional
    indexed_cg = (
        tuple(
            (
                normalize_search_text(emp.nome_fantasia),
                normalize_search_text(emp.razao_social),
                tuple(normalize_search_text(a) for a in emp.aliases),
                emp,
            )
            for emp in cg_block.empresas
        )
        if cg_block is not None
        else ()
    )
    entry = _CacheEntry(
        fingerprint=fingerprint,
        manifest=manifest,
        payload=payload,
        indexed_rdr=indexed,
        indexed_cg=indexed_cg,
    )
    _CACHE[cache_key] = entry
    return entry


def load_bcb_credito(data_dir: Path | None = None) -> BcbCreditoPayload:
    """Carrega (com cache e validação SHA-256) o snapshot offline BCB Crédito PF."""
    return _load_verified_entry(data_dir).payload


def is_bcb_catalog_available(data_dir: Path | None = None) -> bool:
    """Informa se o catálogo offline BCB local existe e passa na validação de integridade."""
    try:
        _load_verified_entry(data_dir)
        return True
    except BcbCatalogUnavailableError:
        return False


def get_bcb_catalog_status(data_dir: Path | None = None) -> BcbCatalogStatus:
    """Retorna metadados e integridade do catálogo offline BCB instalado."""
    effective_dir = resolve_bcb_data_dir(data_dir)
    manifest_path = effective_dir / "manifest.json"
    if not manifest_path.is_file() and not manifest_path.is_symlink():
        return BcbCatalogStatus(
            disponivel=False,
            data_dir=str(effective_dir),
            instrucao_sync=_SYNC_INSTRUCTION,
        )
    try:
        entry = _load_verified_entry(data_dir)
    except BcbCatalogUnavailableError as exc:
        return BcbCatalogStatus(
            disponivel=False,
            data_dir=str(effective_dir),
            erro_integridade=str(exc),
            instrucao_sync=_SYNC_INSTRUCTION,
        )
    m = entry.manifest
    cg_block = entry.payload.consumidor_gov_opcional
    return BcbCatalogStatus(
        disponivel=True,
        data_dir=str(effective_dir),
        snapshot_tag=m.snapshot_tag,
        as_of=m.as_of,
        license=m.license,
        sgs_start_ym=m.sgs_start_ym,
        sgs_end_ym=m.sgs_end_ym,
        sgs_months_count=m.sgs_months_count,
        total_modalidades=m.total_modalidades,
        rdr_ultimo_trimestre=m.rdr_ultimo_trimestre,
        total_instituicoes_rdr=m.total_instituicoes_rdr,
        consumidor_gov_disponivel=cg_block is not None,
        total_empresas_consumidor_gov=len(cg_block.empresas) if cg_block is not None else 0,
        archive_bytes=m.archive_bytes,
        archive_sha256=m.archive_sha256,
        semantic_sha256=m.semantic_sha256,
        instrucao_sync=_SYNC_INSTRUCTION,
    )


def lookup_sgs_rate(
    modalidade: str,
    ano_mes: str,
    *,
    data_dir: Path | None = None,
) -> BcbSgsLookupResult | None:
    """Consulta taxa média mensal/anual BCB SGS para `(modalidade, YYYY-MM)`.

    - Se `ano_mes < start_ym`: retorna `None` (fora da janela offline).
    - Se `ano_mes > end_ym`: faz fallback controlado para `end_ym` com `fallback_ultimo_mes=True`.
    """
    payload = load_bcb_credito(data_dir)
    rec = payload.sgs.series.get(modalidade)
    if rec is None:
        return None
    start_ym = payload.sgs.start_ym
    end_ym = payload.sgs.end_ym
    offset = ym_to_offset(ano_mes, start_ym)
    if offset < 0:
        return None
    max_idx = payload.sgs.months_count - 1
    fallback = False
    ref_ym = ano_mes
    if offset > max_idx:
        offset = max_idx
        ref_ym = end_ym
        fallback = True

    am_bps = rec.am_bps[offset]
    aa_bps = rec.aa_bps[offset]
    # Se o mês exato tiver nulo (raro), retrocede até o último valor publicado disponível.
    if am_bps is None and aa_bps is None:
        while offset > 0 and rec.am_bps[offset] is None and rec.aa_bps[offset] is None:
            offset -= 1
            fallback = True
        am_bps = rec.am_bps[offset]
        aa_bps = rec.aa_bps[offset]
        sy, sm = int(start_ym[:4]), int(start_ym[5:7])
        total_m = sy * 12 + (sm - 1) + offset
        ry, rm0 = divmod(total_m, 12)
        ref_ym = f"{ry:04d}-{rm0 + 1:02d}"

    return BcbSgsLookupResult(
        modalidade=modalidade,
        label=rec.label,
        sgs_am=rec.sgs_am,
        sgs_aa=rec.sgs_aa,
        tipo_amortizacao=rec.tipo_amortizacao,
        mes_solicitado=ano_mes,
        mes_referencia_usado=ref_ym,
        fallback_ultimo_mes=fallback,
        taxa_am_pct=bps_to_pct(am_bps) if am_bps is not None else None,
        taxa_aa_pct=bps_to_pct(aa_bps) if aa_bps is not None else None,
    )


def search_rdr_instituicoes(
    consulta: str,
    *,
    porte: str = "todos",
    limite: int = 10,
    data_dir: Path | None = None,
) -> tuple[list[str], list[BcbRdrInstituicao], int]:
    """Busca instituições/conglomerados no BCB RDR por CNPJ8, nome ou alias curado.

    Retorna `(trimestres_historico, resultados_limitados, total_encontrado)`.
    """
    entry = _load_verified_entry(data_dir)
    q_norm = normalize_search_text(consulta)
    if not q_norm:
        return list(entry.payload.rdr.trimestres), [], 0
    has_alpha = any(ch.isalpha() for ch in consulta)
    digits = "".join(ch for ch in consulta if ch.isdigit())
    cnpj_prefix = digits[:8] if (not has_alpha and len(digits) in (8, 14)) else None
    matches: list[tuple[int, int, int, str, BcbRdrInstituicao]] = []

    for cnpj8, nome_norm, alias_norms, inst in entry.indexed_rdr:
        if porte != "todos" and inst.porte != porte:
            continue
        rank: int | None = None
        if cnpj_prefix is not None and cnpj8 == cnpj_prefix:
            rank = 0
        elif nome_norm == q_norm or q_norm in alias_norms:
            rank = 1
        elif nome_norm.startswith(q_norm) or any(a.startswith(q_norm) for a in alias_norms):
            rank = 2
        elif q_norm in nome_norm or any(q_norm in a for a in alias_norms):
            rank = 3
        if rank is not None:
            matches.append(
                (
                    rank,
                    0 if inst.porte == "top15" else 1,
                    -inst.clientes_ccs_scr,
                    inst.nome,
                    inst,
                )
            )

    matches.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
    total = len(matches)
    items = [] if limite <= 0 else [item[4] for item in matches[:limite]]
    return list(entry.payload.rdr.trimestres), items, total


def _match_cg_query(
    indexed_cg: tuple[tuple[str, str, tuple[str, ...], ConsumidorGovEmpresa], ...],
    q_norm: str,
) -> list[tuple[int, int, str, str, ConsumidorGovEmpresa]]:
    if not q_norm:
        return []
    matches: list[tuple[int, int, str, str, ConsumidorGovEmpresa]] = []
    for nf_norm, razao_norm, alias_norms, emp in indexed_cg:
        rank: int | None = None
        if nf_norm == q_norm or razao_norm == q_norm or q_norm in alias_norms:
            rank = 1
        elif (
            nf_norm.startswith(q_norm)
            or razao_norm.startswith(q_norm)
            or any(a.startswith(q_norm) for a in alias_norms)
        ):
            rank = 2
        elif q_norm in nf_norm or q_norm in razao_norm or any(q_norm in a for a in alias_norms):
            rank = 3
        if rank is not None:
            matches.append(
                (
                    rank,
                    0 if emp.segmento == "bancos_financeiras_cartoes" else 1,
                    nf_norm,
                    emp.id,
                    emp,
                )
            )
    matches.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
    return matches


def search_consumidor_gov_empresas(
    consulta: str,
    *,
    limite: int = 10,
    fallback_query: str | None = None,
    data_dir: Path | None = None,
) -> tuple[bool, int | None, str | None, list[ConsumidorGovEmpresa], int]:
    """Busca lexical determinística no bloco opcional Consumidor.gov.br.

    Retorna `(disponivel, periodo_dias, coleta_em, resultados_limitados, total_encontrado)`.
    """
    entry = _load_verified_entry(data_dir)
    cg_block = entry.payload.consumidor_gov_opcional
    if cg_block is None:
        return False, None, None, [], 0

    q_norm = normalize_search_text(consulta)
    fallback_norm = normalize_search_text(fallback_query) if fallback_query else ""
    if not q_norm and not fallback_norm:
        return True, cg_block.periodo_dias, cg_block.coleta_em, [], 0
    matches = _match_cg_query(entry.indexed_cg, q_norm) if q_norm else []
    if not matches and fallback_norm:
        matches = _match_cg_query(entry.indexed_cg, fallback_norm)
    total = len(matches)
    items = [] if limite <= 0 else [item[4] for item in matches[:limite]]
    return (
        True,
        cg_block.periodo_dias,
        cg_block.coleta_em,
        items,
        total,
    )


__all__ = [
    "MAX_BCB_ARCHIVE_BYTES",
    "MAX_BCB_JSON_BYTES",
    "BcbCatalogUnavailableError",
    "clear_bcb_catalog_cache",
    "get_bcb_catalog_status",
    "get_bcb_data_dir",
    "is_bcb_catalog_available",
    "load_bcb_credito",
    "lookup_sgs_rate",
    "normalize_institution_key",
    "resolve_bcb_archive_path",
    "resolve_bcb_data_dir",
    "resolve_bcb_manifest_path",
    "search_consumidor_gov_empresas",
    "search_rdr_instituicoes",
]
