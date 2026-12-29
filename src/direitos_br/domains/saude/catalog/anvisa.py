"""Consultas offline e busca fuzzy em medicamentos/genéricos ANVISA."""

from __future__ import annotations

import difflib
import sqlite3
import unicodedata
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from direitos_br.core.citations import AVISO_LEGAL_SAUDE, LegalCitation
from direitos_br.domains.saude._deprecation import warn_saude_domain_deprecated
from direitos_br.domains.saude.catalog.models import (
    AnvisaGenericosInput,
    AnvisaGenericosResult,
    AnvisaMedicamentoItem,
)
from direitos_br.domains.saude.catalog.store import active_fuzzy_engine, open_saude_db

_URL_LEI_GENERICOS = "https://www.planalto.gov.br/ccivil_03/leis/l9787.htm"
_URL_ANVISA_DADOS = "https://dados.anvisa.gov.br/dados/DADOS_ABERTOS_MEDICAMENTOS.csv"


def normalize_query(text: str) -> str:
    """Normaliza consulta textual removendo acentos e espaços excedentes."""
    decomposed = unicodedata.normalize("NFKD", text)
    ascii_only = decomposed.encode("ascii", "ignore").decode("ascii")
    return " ".join(ascii_only.upper().split())


def _similarity_score(query_norm: str, candidate_norm: str, engine: str) -> float:
    if not query_norm or not candidate_norm:
        return 0.0
    if query_norm == candidate_norm:
        return 100.0
    if engine == "rapidfuzz":
        from rapidfuzz import fuzz

        return float(fuzz.WRatio(query_norm, candidate_norm))
    ratio = difflib.SequenceMatcher(None, query_norm, candidate_norm).ratio()
    if query_norm in candidate_norm:
        ratio = max(ratio, 0.9)
    else:
        cand_tokens = candidate_norm.split()
        if len(cand_tokens) > 1:
            best_token_ratio = max(
                difflib.SequenceMatcher(None, query_norm, tok).ratio() for tok in cand_tokens
            )
            ratio = max(ratio, best_token_ratio * 0.95)
    return ratio * 100.0


def _quantize_score(score: float) -> Decimal:
    return Decimal(str(round(score, 2))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _row_to_item(
    row: sqlite3.Row,
    *,
    score: float | None = None,
) -> AnvisaMedicamentoItem:
    return AnvisaMedicamentoItem(
        nome_produto=str(row["nome_produto"]),
        principio_ativo=str(row["principio_ativo"]),
        categoria_regulatoria=str(row["categoria_regulatoria"]),
        numero_registro=str(row["numero_registro"]),
        situacao_registro=str(row["situacao_registro"]),
        classe_terapeutica=str(row["classe_terapeutica"]),
        empresa_detentora=str(row["empresa_detentora"]),
        score_similaridade=_quantize_score(score) if score is not None else None,
    )


def query_anvisa_genericos(
    inp: AnvisaGenericosInput,
    *,
    db_path: Path | None = None,
) -> AnvisaGenericosResult:
    """Busca medicamento por nome/princípio ativo e retorna equivalentes genéricos ANVISA."""
    warn_saude_domain_deprecated("query_anvisa_genericos")
    q_norm = normalize_query(inp.consulta)
    engine = active_fuzzy_engine()
    conn = open_saude_db(db_path)

    try:
        meta_row = conn.execute("SELECT value FROM meta WHERE key = 'snapshot_tag'").fetchone()
        snapshot_tag = str(meta_row["value"]) if meta_row is not None else None

        like_pattern = f"%{q_norm}%"
        direct_rows = conn.execute(
            """
            SELECT id, nome_produto, nome_produto_norm, principio_ativo, principio_ativo_norm,
                   categoria_regulatoria, categoria_norm, numero_registro, situacao_registro,
                   classe_terapeutica, empresa_detentora
            FROM anvisa_medicamentos
            WHERE nome_produto_norm LIKE ? OR principio_ativo_norm LIKE ?
            LIMIT 250
            """,
            (like_pattern, like_pattern),
        ).fetchall()

        if len(direct_rows) < 3:
            vocab_rows = conn.execute(
                """
                SELECT DISTINCT nome_produto_norm, principio_ativo_norm
                FROM anvisa_medicamentos
                """
            ).fetchall()
            matched_tokens: list[tuple[float, str]] = []
            seen_terms: set[str] = set()
            for vrow in vocab_rows:
                for col in ("nome_produto_norm", "principio_ativo_norm"):
                    term = str(vrow[col])
                    if not term or term in seen_terms:
                        continue
                    seen_terms.add(term)
                    sc = _similarity_score(q_norm, term, engine)
                    if sc >= 72.0:
                        matched_tokens.append((sc, term))

            matched_tokens.sort(key=lambda item: (-item[0], item[1]))
            top_terms = [term for _, term in matched_tokens[:10]]
            if top_terms:
                placeholders = ",".join("?" for _ in top_terms)
                fuzzy_rows = conn.execute(
                    f"""
                    SELECT id, nome_produto, nome_produto_norm, principio_ativo,
                           principio_ativo_norm, categoria_regulatoria, categoria_norm,
                           numero_registro, situacao_registro, classe_terapeutica,
                           empresa_detentora
                    FROM anvisa_medicamentos
                    WHERE nome_produto_norm IN ({placeholders})
                       OR principio_ativo_norm IN ({placeholders})
                    LIMIT 250
                    """,
                    (*top_terms, *top_terms),
                ).fetchall()
                by_id = {int(r["id"]): r for r in direct_rows}
                for r in fuzzy_rows:
                    by_id.setdefault(int(r["id"]), r)
                direct_rows = list(by_id.values())

        scored_direct: list[tuple[float, sqlite3.Row]] = []
        for row in direct_rows:
            s_nome = _similarity_score(q_norm, str(row["nome_produto_norm"]), engine)
            s_pa = _similarity_score(q_norm, str(row["principio_ativo_norm"]), engine)
            best = max(s_nome, s_pa)
            scored_direct.append((best, row))

        scored_direct.sort(
            key=lambda item: (
                -item[0],
                str(item[1]["nome_produto"]),
                str(item[1]["numero_registro"]),
            )
        )

        correspondencias_diretas = [
            _row_to_item(row, score=score) for score, row in scored_direct[: inp.limite]
        ]

        pa_norms_ordered: list[str] = []
        principios_display: list[str] = []
        seen_pa_norms: set[str] = set()
        for _, row in scored_direct:
            pa_norm = str(row["principio_ativo_norm"])
            if pa_norm and pa_norm not in seen_pa_norms:
                seen_pa_norms.add(pa_norm)
                pa_norms_ordered.append(pa_norm)
                principios_display.append(str(row["principio_ativo"]))
            if len(pa_norms_ordered) >= 5:
                break

        equivalentes_genericos: list[AnvisaMedicamentoItem] = []
        equivalentes_similares: list[AnvisaMedicamentoItem] = []
        total_genericos = 0

        if pa_norms_ordered:
            pa_placeholders = ",".join("?" for _ in pa_norms_ordered)
            count_row = conn.execute(
                f"""
                SELECT COUNT(*) AS total
                FROM anvisa_medicamentos
                WHERE principio_ativo_norm IN ({pa_placeholders})
                  AND categoria_norm = 'GENERICO'
                """,
                tuple(pa_norms_ordered),
            ).fetchone()
            total_genericos = int(count_row["total"]) if count_row is not None else 0

            gen_rows = conn.execute(
                f"""
                SELECT nome_produto, principio_ativo, categoria_regulatoria, numero_registro,
                       situacao_registro, classe_terapeutica, empresa_detentora
                FROM anvisa_medicamentos
                WHERE principio_ativo_norm IN ({pa_placeholders})
                  AND categoria_norm = 'GENERICO'
                ORDER BY nome_produto ASC, numero_registro ASC
                LIMIT ?
                """,
                (*pa_norms_ordered, inp.limite),
            ).fetchall()
            equivalentes_genericos = [_row_to_item(r) for r in gen_rows]

            if not inp.somente_genericos:
                sim_rows = conn.execute(
                    f"""
                    SELECT nome_produto, principio_ativo, categoria_regulatoria, numero_registro,
                           situacao_registro, classe_terapeutica, empresa_detentora
                    FROM anvisa_medicamentos
                    WHERE principio_ativo_norm IN ({pa_placeholders})
                      AND categoria_norm LIKE 'SIMILAR%'
                    ORDER BY nome_produto ASC, numero_registro ASC
                    LIMIT ?
                    """,
                    (*pa_norms_ordered, inp.limite),
                ).fetchall()
                equivalentes_similares = [_row_to_item(r) for r in sim_rows]
    finally:
        conn.close()

    if not correspondencias_diretas:
        resumo = (
            f"Nenhum medicamento regularizado encontrado para '{inp.consulta}' no snapshot local "
            "da ANVISA."
        )
    else:
        resumo = (
            f"Encontrados {len(correspondencias_diretas)} registro(s) relacionados a "
            f"'{inp.consulta}' ({', '.join(principios_display) or 'princípio ativo N/D'}) e "
            f"{total_genericos} genérico(s) regularizado(s) com o mesmo princípio ativo."
        )

    citacoes = [
        LegalCitation(
            norma="Lei nº 9.787/1999 (Lei dos Genéricos) e RDC ANVISA nº 58/2014",
            dispositivo="Intercambialidade e denominação genérica (DCB/DCI)",
            url_oficial=_URL_LEI_GENERICOS,
            resumo=(
                "Define medicamentos genéricos equivalentes terapêuticos e garante preferência "
                "pelo princípio ativo nas prescrições do SUS."
            ),
        ),
        LegalCitation(
            norma="ANVISA — Dados Abertos de Medicamentos Regularizados",
            dispositivo="Cadastro Público de Registros Válidos",
            url_oficial=_URL_ANVISA_DADOS,
            resumo=(
                "Catálogo local compilado a partir dos registros abertos oficiais da ANVISA "
                "(conferir posologia/forma farmacêutica na farmácia)."
            ),
        ),
    ]

    return AnvisaGenericosResult(
        consulta_normalizada=q_norm,
        principios_ativos_identificados=principios_display,
        correspondencias_diretas=correspondencias_diretas,
        equivalentes_genericos=equivalentes_genericos,
        equivalentes_similares=equivalentes_similares,
        total_genericos_encontrados=total_genericos,
        fuzzy_engine=engine,
        snapshot_tag=snapshot_tag,
        resumo=resumo,
        citacoes=citacoes,
        aviso_legal=AVISO_LEGAL_SAUDE,
    )


__all__ = ["normalize_query", "query_anvisa_genericos"]
