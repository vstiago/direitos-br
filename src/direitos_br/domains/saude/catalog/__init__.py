"""Camada opcional de dados offline Saúde (`direitos-br[saude-dados]`: ANVISA + CNES)."""

from direitos_br.domains.saude.catalog.anvisa import normalize_query, query_anvisa_genericos
from direitos_br.domains.saude.catalog.cnes import haversine_km, query_cnes_unidades
from direitos_br.domains.saude.catalog.models import (
    VALID_UFS,
    AnvisaGenericosInput,
    AnvisaGenericosResult,
    AnvisaMedicamentoItem,
    CnesCategoria,
    CnesUnidadeItem,
    CnesUnidadesInput,
    CnesUnidadesResult,
    SaudeCatalogStatus,
    SaudeSyncResult,
)
from direitos_br.domains.saude.catalog.store import (
    SaudeCatalogUnavailableError,
    active_fuzzy_engine,
    get_saude_catalog_status,
    get_saude_data_dir,
    has_saude_dados_extras,
    is_saude_catalog_available,
    open_saude_db,
    resolve_saude_db_path,
)
from direitos_br.domains.saude.catalog.sync import DEFAULT_GITHUB_REPO, sync_saude_catalog

__all__ = [
    "DEFAULT_GITHUB_REPO",
    "VALID_UFS",
    "AnvisaGenericosInput",
    "AnvisaGenericosResult",
    "AnvisaMedicamentoItem",
    "CnesCategoria",
    "CnesUnidadeItem",
    "CnesUnidadesInput",
    "CnesUnidadesResult",
    "SaudeCatalogStatus",
    "SaudeCatalogUnavailableError",
    "SaudeSyncResult",
    "active_fuzzy_engine",
    "get_saude_catalog_status",
    "get_saude_data_dir",
    "has_saude_dados_extras",
    "haversine_km",
    "is_saude_catalog_available",
    "normalize_query",
    "open_saude_db",
    "query_anvisa_genericos",
    "query_cnes_unidades",
    "resolve_saude_db_path",
    "sync_saude_catalog",
]
