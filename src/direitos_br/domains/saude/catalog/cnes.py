"""Consultas offline Zero-PII ao catálogo CNES (UBS, UPA, CAPS e Farmácias SUS)."""

from __future__ import annotations

import math
import sqlite3
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

from direitos_br.core.citations import AVISO_LEGAL_SAUDE, LegalCitation
from direitos_br.domains.saude._deprecation import warn_saude_domain_deprecated
from direitos_br.domains.saude.catalog.models import (
    CnesUnidadeItem,
    CnesUnidadesInput,
    CnesUnidadesResult,
)
from direitos_br.domains.saude.catalog.store import open_saude_db

_URL_CNES = (
    "https://dadosabertos.saude.gov.br/dataset/cnes-cadastro-nacional-de-estabelecimentos-de-saude"
)
_URL_LEI_8080 = "https://www.planalto.gov.br/ccivil_03/leis/l8080.htm"


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> Decimal:
    """Calcula distância geodésica em km arredondada para 2 casas decimais."""
    earth_radius_km = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * (math.sin(dlambda / 2.0) ** 2)
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    dist = earth_radius_km * c
    return Decimal(str(round(dist, 2))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _row_to_cnes_item(
    row: sqlite3.Row,
    *,
    distancia_km: Decimal | None = None,
) -> CnesUnidadeItem:
    raw_lat = row["latitude"]
    raw_lon = row["longitude"]
    return CnesUnidadeItem(
        co_cnes=str(row["co_cnes"]),
        nome_fantasia=str(row["nome_fantasia"]),
        categoria=str(row["categoria"]),
        descricao_tipo=str(row["descricao_tipo"]),
        tp_unidade=str(row["tp_unidade"]),
        uf=str(row["uf"]),
        codigo_ibge=str(row["codigo_ibge"]),
        municipio=str(row["municipio"]),
        bairro=str(row["bairro"]),
        logradouro=str(row["logradouro"]),
        numero=str(row["numero"]),
        cep_unidade=str(row["cep_unidade"]),
        telefone_unidade=str(row["telefone_unidade"]),
        latitude=float(raw_lat) if raw_lat is not None else None,
        longitude=float(raw_lon) if raw_lon is not None else None,
        distancia_km=distancia_km,
    )


def query_cnes_unidades(
    inp: CnesUnidadesInput,
    *,
    db_path: Path | None = None,
) -> CnesUnidadesResult:
    """Localiza unidades SUS ativas (UBS, UPA, CAPS, Farmácia SUS) por UF, IBGE ou raio."""
    warn_saude_domain_deprecated("query_cnes_unidades")
    conn = open_saude_db(db_path)
    ibge_6 = inp.codigo_ibge[:6] if inp.codigo_ibge is not None else None
    has_geo = inp.latitude is not None and inp.longitude is not None

    try:
        meta_row = conn.execute("SELECT value FROM meta WHERE key = 'snapshot_tag'").fetchone()
        snapshot_tag = str(meta_row["value"]) if meta_row is not None else None

        clauses: list[str] = ["atende_sus = 1"]
        params: list[Any] = []

        if inp.uf is not None:
            clauses.append("uf = ?")
            params.append(inp.uf)
        if ibge_6 is not None:
            clauses.append("codigo_ibge = ?")
            params.append(ibge_6)
        if inp.categoria != "todas":
            clauses.append("categoria = ?")
            params.append(inp.categoria)

        if has_geo:
            assert inp.latitude is not None and inp.longitude is not None
            dlat = inp.raio_km / 111.0
            cos_lat = max(abs(math.cos(math.radians(inp.latitude))), 0.1)
            dlon = inp.raio_km / (111.0 * cos_lat)
            clauses.append("latitude IS NOT NULL AND longitude IS NOT NULL")
            clauses.append("latitude BETWEEN ? AND ?")
            clauses.append("longitude BETWEEN ? AND ?")
            params.extend(
                [
                    inp.latitude - dlat,
                    inp.latitude + dlat,
                    inp.longitude - dlon,
                    inp.longitude + dlon,
                ]
            )
            where_sql = " AND ".join(clauses)
            rows = conn.execute(
                f"""
                SELECT co_cnes, nome_fantasia, categoria, descricao_tipo, tp_unidade,
                       uf, codigo_ibge, municipio, bairro, logradouro, numero,
                       cep_unidade, telefone_unidade, latitude, longitude
                FROM cnes_estabelecimentos
                WHERE {where_sql}
                """,
                tuple(params),
            ).fetchall()

            max_dist = Decimal(str(inp.raio_km))
            ranked: list[tuple[Decimal, CnesUnidadeItem]] = []
            for row in rows:
                lat_val = float(row["latitude"])
                lon_val = float(row["longitude"])
                dist_km = haversine_km(inp.latitude, inp.longitude, lat_val, lon_val)
                if dist_km <= max_dist:
                    ranked.append((dist_km, _row_to_cnes_item(row, distancia_km=dist_km)))

            ranked.sort(key=lambda item: (item[0], item[1].nome_fantasia, item[1].co_cnes))
            total_encontradas = len(ranked)
            unidades = [item for _, item in ranked[: inp.limite]]
        else:
            where_sql = " AND ".join(clauses)
            count_row = conn.execute(
                f"SELECT COUNT(*) AS total FROM cnes_estabelecimentos WHERE {where_sql}",
                tuple(params),
            ).fetchone()
            total_encontradas = int(count_row["total"]) if count_row is not None else 0

            rows = conn.execute(
                f"""
                SELECT co_cnes, nome_fantasia, categoria, descricao_tipo, tp_unidade,
                       uf, codigo_ibge, municipio, bairro, logradouro, numero,
                       cep_unidade, telefone_unidade, latitude, longitude
                FROM cnes_estabelecimentos
                WHERE {where_sql}
                ORDER BY nome_fantasia ASC, co_cnes ASC
                LIMIT ?
                """,
                (*params, inp.limite),
            ).fetchall()
            unidades = [_row_to_cnes_item(r) for r in rows]
    finally:
        conn.close()

    precisao_coordenadas = "0.01 grau (~1.1 km — privacidade Zero-PII)" if has_geo else None
    resumo = (
        f"Encontrada(s) {total_encontradas} unidade(s) pública(s)/SUS ativa(s) no CNES "
        f"(categoria='{inp.categoria}')."
    )
    citacoes = [
        LegalCitation(
            norma="Ministério da Saúde — Cadastro Nacional de Estabelecimentos de Saúde (CNES)",
            dispositivo="Estabelecimentos Públicos/SUS (UBS, UPA, CAPS, Farmácia SUS)",
            url_oficial=_URL_CNES,
            resumo=(
                "Base aberta nacional para localização territorial sem exposição de dados "
                "do usuário."
            ),
        ),
        LegalCitation(
            norma="Lei nº 8.080/1990 (Lei Orgânica da Saúde)",
            dispositivo="Regionalização e porta de entrada na Rede de Atenção à Saúde",
            url_oficial=_URL_LEI_8080,
            resumo=(
                "Organiza a atenção primária (UBS), urgência (UPA) e saúde mental (CAPS) no SUS."
            ),
        ),
    ]

    return CnesUnidadesResult(
        unidades=unidades,
        total_encontradas=total_encontradas,
        categoria_filtrada=inp.categoria,
        uf_filtrada=inp.uf,
        codigo_ibge_filtrado=ibge_6,
        precisao_coordenadas=precisao_coordenadas,
        snapshot_tag=snapshot_tag,
        resumo=resumo,
        citacoes=citacoes,
        aviso_legal=AVISO_LEGAL_SAUDE,
    )


__all__ = ["haversine_km", "query_cnes_unidades"]
