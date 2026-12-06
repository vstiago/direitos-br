"""Pipeline ETL isolado para compilar catálogo offline ANVISA + CNES (`saude.sqlite`)."""

from etl.saude.build import build_saude_snapshot
from etl.saude.schema import SCHEMA_VERSION

__all__ = [
    "SCHEMA_VERSION",
    "build_saude_snapshot",
]
