"""Descoberta de diretório XDG (`platformdirs`) e abertura read-only de `saude.sqlite`."""

from __future__ import annotations

import importlib.util
import os
import sqlite3
from pathlib import Path
from typing import Literal

from direitos_br.domains.saude.catalog.models import SaudeCatalogStatus

_SYNC_INSTRUCTION = (
    'Instale `pip install "direitos-br[saude-dados]"` (opcional) e execute '
    "`direitos-br data sync saude` para baixar o catálogo offline ANVISA + CNES."
)


class SaudeCatalogUnavailableError(RuntimeError):
    """Erro emitido quando o catálogo SQLite local ANVISA/CNES não foi sincronizado."""


def has_saude_dados_extras() -> bool:
    """Informa se `platformdirs` e `rapidfuzz` estão disponíveis no ambiente."""
    return (
        importlib.util.find_spec("platformdirs") is not None
        and importlib.util.find_spec("rapidfuzz") is not None
    )


def active_fuzzy_engine() -> Literal["rapidfuzz", "difflib"]:
    """Retorna o motor de busca aproximada ativo (`rapidfuzz` ou fallback stdlib)."""
    return "rapidfuzz" if importlib.util.find_spec("rapidfuzz") is not None else "difflib"


def get_saude_data_dir(override_dir: Path | None = None) -> Path:
    """Resolve o diretório local de dados do domínio `saude` via XDG/platformdirs."""
    if override_dir is not None:
        return override_dir

    env_dir = os.environ.get("DIREITOS_BR_DATA_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser() / "saude"

    try:
        from platformdirs import user_data_dir

        base_dir = Path(user_data_dir("direitos-br", "direitos-br"))
    except ImportError:
        base_dir = Path.home() / ".local" / "share" / "direitos-br"

    return base_dir / "saude"


def resolve_saude_db_path(db_path: Path | None = None) -> Path:
    """Resolve o caminho de `saude.sqlite` considerando override explícito ou env."""
    if db_path is not None:
        return db_path

    env_db = os.environ.get("DIREITOS_BR_SAUDE_DB", "").strip()
    if env_db:
        return Path(env_db).expanduser()

    return get_saude_data_dir() / "saude.sqlite"


def is_saude_catalog_available(db_path: Path | None = None) -> bool:
    """Verifica rapidamente se existe um arquivo `saude.sqlite` válido em disco."""
    candidate = resolve_saude_db_path(db_path)
    return candidate.is_file() and candidate.stat().st_size > 0


def open_saude_db(db_path: Path | None = None) -> sqlite3.Connection:
    """Abre conexão SQLite somente leitura (`?mode=ro`) contra o snapshot local."""
    resolved = resolve_saude_db_path(db_path)
    if not resolved.is_file():
        raise SaudeCatalogUnavailableError(
            f"Catálogo offline ANVISA/CNES não encontrado em '{resolved}'. {_SYNC_INSTRUCTION}"
        )

    uri = f"file:{resolved.resolve()}?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True)
    except sqlite3.Error as exc:
        raise SaudeCatalogUnavailableError(
            f"Não foi possível abrir o catálogo offline em '{resolved}': {exc}"
        ) from exc
    conn.row_factory = sqlite3.Row
    return conn


def get_saude_catalog_status(db_path: Path | None = None) -> SaudeCatalogStatus:
    """Lê metadados, versão e contagens do catálogo offline `saude.sqlite`."""
    extras = has_saude_dados_extras()
    engine = active_fuzzy_engine()
    if not is_saude_catalog_available(db_path):
        return SaudeCatalogStatus(
            disponivel=False,
            extras_instalados=extras,
            fuzzy_engine=engine,
            instrucao_sync=_SYNC_INSTRUCTION,
        )

    try:
        conn = open_saude_db(db_path)
    except SaudeCatalogUnavailableError:
        return SaudeCatalogStatus(
            disponivel=False,
            extras_instalados=extras,
            fuzzy_engine=engine,
            instrucao_sync=_SYNC_INSTRUCTION,
        )

    try:
        meta = {
            str(row["key"]): str(row["value"])
            for row in conn.execute("SELECT key, value FROM meta").fetchall()
        }
        anvisa_row = conn.execute("SELECT COUNT(*) AS total FROM anvisa_medicamentos").fetchone()
        cnes_row = conn.execute("SELECT COUNT(*) AS total FROM cnes_estabelecimentos").fetchone()
        total_anvisa = int(anvisa_row["total"]) if anvisa_row is not None else 0
        total_cnes = int(cnes_row["total"]) if cnes_row is not None else 0
    except sqlite3.Error:
        return SaudeCatalogStatus(
            disponivel=False,
            extras_instalados=extras,
            fuzzy_engine=engine,
            instrucao_sync=_SYNC_INSTRUCTION,
        )
    finally:
        conn.close()

    schema_raw = meta.get("schema_version")
    schema_version = int(schema_raw) if schema_raw and schema_raw.isdigit() else None
    fontes = {
        k: meta[v] for k, v in (("anvisa", "anvisa_url"), ("cnes", "cnes_url")) if meta.get(v)
    }
    return SaudeCatalogStatus(
        disponivel=True,
        extras_instalados=extras,
        fuzzy_engine=engine,
        snapshot_tag=meta.get("snapshot_tag"),
        built_at_utc=meta.get("built_at_utc"),
        schema_version=schema_version,
        total_medicamentos_anvisa=total_anvisa,
        total_unidades_cnes=total_cnes,
        sqlite_sha256=meta.get("sqlite_sha256"),
        fontes=fontes,
        instrucao_sync=_SYNC_INSTRUCTION,
    )


__all__ = [
    "SaudeCatalogUnavailableError",
    "active_fuzzy_engine",
    "get_saude_catalog_status",
    "get_saude_data_dir",
    "has_saude_dados_extras",
    "is_saude_catalog_available",
    "open_saude_db",
    "resolve_saude_db_path",
]
