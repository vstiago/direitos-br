"""Compilador do snapshot offline `bcb-credito.v1.json.gz` + `manifest.json` (fail-closed)."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from etl.bcb.schema import (
    ARCHIVE_FILENAME,
    CONSUMIDOR_GOV_PERIODO_DIAS,
    CONSUMIDOR_GOV_RANKING_URL,
    CONSUMIDOR_GOV_SEGMENTOS,
    DATASET_NAME,
    DEFAULT_MAX_ARCHIVE_BYTES,
    DEFAULT_MAX_MISSING_RECENT_RATIO,
    DEFAULT_MAX_RATE_AM_BPS,
    DEFAULT_MIN_CONSUMIDOR_GOV_EMPRESAS,
    DEFAULT_MIN_MONTHS,
    DEFAULT_MIN_RDR_INSTITUICOES,
    JSON_FILENAME,
    RDR_QUARTERS_KEEP,
    REQUIRED_CONSUMIDOR_GOV_BANKS,
    REQUIRED_RETAIL_BANKS,
    SCALE_INDEX_X100,
    SCALE_RATE_BPS,
    SCHEMA_VERSION,
    SGS_MODALIDADES,
    START_YM,
    compute_semantic_sha256,
    index_to_ym,
    normalize_text,
    resolve_curated_aliases,
    ym_to_index,
)
from etl.bcb.sources import (
    ConsumidorGovRawRow,
    RdrPeriodRef,
    RdrRawRow,
    create_bcb_http_client,
    fetch_consumidor_gov_banking,
    fetch_rdr_recent_quarters,
    fetch_sgs_series,
)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_deterministic_gzip(path: Path, raw_json: bytes) -> tuple[str, int]:
    """Grava gzip determinístico (mtime=0, compresslevel=9) e retorna (sha256, size_bytes)."""
    with (
        path.open("wb") as fh,
        gzip.GzipFile(
            filename="",
            mode="wb",
            fileobj=fh,
            mtime=0,
            compresslevel=9,
        ) as gz,
    ):
        gz.write(raw_json)
    gz_bytes = path.read_bytes()
    return _sha256_bytes(gz_bytes), len(gz_bytes)


def assemble_sgs_block(
    series_am: dict[str, dict[str, int]],
    series_aa: dict[str, dict[str, int]],
    *,
    start_ym: str = START_YM,
    min_months: int = DEFAULT_MIN_MONTHS,
) -> dict[str, Any]:
    """Alinha as 10 duplas de séries mensais/anuais em arrays posicionais e valida invariantes."""
    for spec in SGS_MODALIDADES:
        if spec.slug not in series_am or spec.slug not in series_aa:
            raise ValueError(f"Série SGS obrigatória ausente: {spec.slug}.")

    # Usa o último mês onde ao menos todas as séries mensais tenham dado (evita ponta parcial).
    common_am_yms = set.intersection(*(set(series_am[s.slug].keys()) for s in SGS_MODALIDADES))
    if not common_am_yms:
        raise ValueError("Nenhuma competência comum encontrada entre as 10 séries mensais SGS.")
    end_ym = max(common_am_yms)
    if end_ym < start_ym:
        raise ValueError(f"end_ym ({end_ym}) anterior a start_ym ({start_ym}).")

    start_idx = ym_to_index(start_ym, start_ym)
    end_idx = ym_to_index(end_ym, start_ym)
    months_count = end_idx - start_idx + 1
    if months_count < min_months:
        raise ValueError(
            f"Janela SGS insuficiente: {months_count} meses < mínimo {min_months} "
            f"({start_ym}..{end_ym})."
        )

    out_series: dict[str, dict[str, Any]] = {}
    recent_window = min(24, months_count)
    for spec in SGS_MODALIDADES:
        am_map = series_am[spec.slug]
        aa_map = series_aa[spec.slug]
        am_arr: list[int | None] = []
        aa_arr: list[int | None] = []
        for idx in range(months_count):
            ym = index_to_ym(idx, start_ym)
            am_val = am_map.get(ym)
            aa_val = aa_map.get(ym)
            if am_val is not None and not (0 < am_val <= DEFAULT_MAX_RATE_AM_BPS):
                raise ValueError(
                    f"Taxa mensal fora da faixa plausível em {spec.slug}/{ym}: "
                    f"{am_val} bps (limite 1..{DEFAULT_MAX_RATE_AM_BPS})."
                )
            if aa_val is not None and aa_val <= 0:
                raise ValueError(f"Taxa anual não positiva em {spec.slug}/{ym}: {aa_val} bps.")
            am_arr.append(am_val)
            aa_arr.append(aa_val)

        # Invariante de nulos nos últimos 24 meses.
        recent_am_nulls = sum(1 for v in am_arr[-recent_window:] if v is None)
        recent_aa_nulls = sum(1 for v in aa_arr[-recent_window:] if v is None)
        if Decimal(recent_am_nulls) / Decimal(recent_window) > DEFAULT_MAX_MISSING_RECENT_RATIO:
            raise ValueError(
                f"Muitos nulos recentes em {spec.slug} mensal: {recent_am_nulls}/{recent_window}."
            )
        if Decimal(recent_aa_nulls) / Decimal(recent_window) > DEFAULT_MAX_MISSING_RECENT_RATIO:
            raise ValueError(
                f"Muitos nulos recentes em {spec.slug} anual: {recent_aa_nulls}/{recent_window}."
            )

        # Checagem cruzada mensal vs. anual nos meses recentes (tolerância para arredondamento BCB).
        for offset in range(months_count - recent_window, months_count):
            am_v = am_arr[offset]
            aa_v = aa_arr[offset]
            if am_v is None or aa_v is None:
                continue
            ym = index_to_ym(offset, start_ym)
            i_m = Decimal(am_v) / Decimal(SCALE_RATE_BPS * 100)
            calc_aa_pct = ((Decimal("1") + i_m) ** 12 - Decimal("1")) * Decimal("100")
            actual_aa_pct = Decimal(aa_v) / Decimal(SCALE_RATE_BPS)
            tol_pp = max(Decimal("1.5"), actual_aa_pct * Decimal("0.03"))
            if abs(calc_aa_pct - actual_aa_pct) > tol_pp:
                raise ValueError(
                    f"Inconsistência mensal/anual em {spec.slug}/{ym}: "
                    f"calc={calc_aa_pct:.2f}% vs bcb={actual_aa_pct:.2f}% (tol={tol_pp:.2f} p.p.)."
                )

        out_series[spec.slug] = {
            "sgs_am": spec.sgs_am,
            "sgs_aa": spec.sgs_aa,
            "label": spec.label,
            "tipo_amortizacao": spec.tipo_amortizacao,
            "am_bps": am_arr,
            "aa_bps": aa_arr,
        }

    return {
        "start_ym": start_ym,
        "end_ym": end_ym,
        "months_count": months_count,
        "series": out_series,
    }


_DESATIVADO_RE = re.compile(r"\bDESATIVAD[OA]S?\b")


def assemble_rdr_block(
    periods: list[RdrPeriodRef],
    raw_rows: list[RdrRawRow],
    *,
    min_instituicoes: int = DEFAULT_MIN_RDR_INSTITUICOES,
    check_required_banks: bool = True,
) -> dict[str, Any]:
    """Consolida os últimos trimestres do BCB RDR por instituição/conglomerado."""
    trimestres = [p.label for p in periods]
    if not trimestres:
        raise ValueError("Lista de trimestres RDR vazia.")
    latest_q = trimestres[-1]
    q_pos = {label: i for i, label in enumerate(trimestres)}

    valid_rows = [row for row in raw_rows if row.periodo_label in q_pos]
    # Mapeia transições `cnpj8=None` <-> `cnpj8` preenchido quando um único CNPJ8
    # corresponde ao mesmo nome normalizado dentro da janela trimestral.
    cnpjs_by_name: dict[str, set[str]] = {}
    for row in valid_rows:
        if row.cnpj8:
            cnpjs_by_name.setdefault(row.nome_key, set()).add(row.cnpj8)
    unique_cnpj_by_name = {
        name_k: next(iter(cnpjs)) for name_k, cnpjs in cnpjs_by_name.items() if len(cnpjs) == 1
    }

    # Resolve duplicatas no mesmo trimestre de forma determinística pelo maior
    # `(clientes_ccs_scr, total_reclamacoes)`.
    grouped_by_q: dict[str, dict[str, RdrRawRow]] = {}
    for row in valid_rows:
        canonical_cnpj = row.cnpj8 or unique_cnpj_by_name.get(row.nome_key)
        key = canonical_cnpj if canonical_cnpj else f"NAME:{row.nome_key}"
        per_q = grouped_by_q.setdefault(key, {})
        prev = per_q.get(row.periodo_label)
        if prev is None or (row.clientes_ccs_scr, row.total_reclamacoes) > (
            prev.clientes_ccs_scr,
            prev.total_reclamacoes,
        ):
            per_q[row.periodo_label] = row

    instituicoes: list[dict[str, Any]] = []
    for per_q in grouped_by_q.values():
        rows_sorted = sorted(per_q.values(), key=lambda r: q_pos[r.periodo_label])
        latest_row = rows_sorted[-1]
        # Prioriza instituições presentes no último trimestre (ou Top 15/relevantes no histórico).
        if latest_row.periodo_label != latest_q:
            continue
        hist: list[int | None] = [None] * len(trimestres)
        for r in rows_sorted:
            hist[q_pos[r.periodo_label]] = r.indice_x100

        aliases = resolve_curated_aliases(latest_row.nome)
        instituicoes.append(
            {
                "cnpj8": latest_row.cnpj8 or unique_cnpj_by_name.get(latest_row.nome_key),
                "nome": latest_row.nome,
                "aliases": aliases,
                "tipo": latest_row.tipo,
                "porte": latest_row.porte,
                "ultimo_trimestre": latest_row.periodo_label,
                "clientes_ccs_scr": latest_row.clientes_ccs_scr,
                "indice_x100": latest_row.indice_x100,
                "reg_procedentes": latest_row.reg_procedentes,
                "reg_outras": latest_row.reg_outras,
                "nao_reguladas": latest_row.nao_reguladas,
                "total_reclamacoes": latest_row.total_reclamacoes,
                "hist_indice_x100": hist,
            }
        )

    instituicoes.sort(
        key=lambda item: (
            0 if item["porte"] == "top15" else 1,
            -int(item["clientes_ccs_scr"]),
            str(item["nome"]),
        )
    )

    if len(instituicoes) < min_instituicoes:
        raise ValueError(
            f"RDR insuficiente: {len(instituicoes)} instituições < mínimo {min_instituicoes}."
        )

    if check_required_banks:
        haystack = " | ".join(
            normalize_text(f"{i['nome']} {' '.join(i['aliases'])}") for i in instituicoes
        )
        missing = [
            bank
            for bank in REQUIRED_RETAIL_BANKS
            if not re.search(rf"\b{re.escape(bank)}\b", haystack)
        ]
        if missing:
            raise ValueError(f"Bancos de varejo obrigatórios ausentes no RDR: {missing}.")

    return {
        "trimestres": trimestres,
        "instituicoes": instituicoes,
    }


def assemble_consumidor_gov_block(
    raw_rows: list[ConsumidorGovRawRow],
    *,
    periodo_dias: int = CONSUMIDOR_GOV_PERIODO_DIAS,
    coleta_em: str | None = None,
    min_empresas: int = DEFAULT_MIN_CONSUMIDOR_GOV_EMPRESAS,
    check_required_banks: bool = True,
) -> dict[str, Any]:
    """Consolida métricas do Consumidor.gov.br (segmentos financeiros) com validação fail-closed."""
    grouped: dict[str, dict[str, Any]] = {}
    for row in raw_rows:
        nf_norm = normalize_text(row.nome_fantasia)
        rs_norm = normalize_text(row.razao_social)
        if _DESATIVADO_RE.search(nf_norm) or _DESATIVADO_RE.search(rs_norm):
            continue
        entry = grouped.get(row.id_empresa)
        if entry is None:
            entry = {
                "id": row.id_empresa,
                "nome_fantasia": row.nome_fantasia,
                "razao_social": row.razao_social,
                "segmento": row.segmento,
                "solucao_bps": None,
                "satisfacao_x100": None,
                "prazo_dias_x100": None,
                "respondidas_bps": None,
            }
            grouped[row.id_empresa] = entry
        elif (
            entry["segmento"] != "bancos_financeiras_cartoes"
            and row.segmento == "bancos_financeiras_cartoes"
        ):
            entry["segmento"] = row.segmento

        val = row.valor_scaled
        if val is None:
            continue
        if row.metrica == "solucao":
            if not (0 <= val <= 10_000):
                raise ValueError(
                    f"Índice de solução fora da faixa [0..100%] em {row.nome_fantasia}: {val}."
                )
            entry["solucao_bps"] = val
        elif row.metrica == "respondidas":
            if not (0 <= val <= 10_000):
                raise ValueError(
                    f"Índice de respondidas fora da faixa [0..100%] em {row.nome_fantasia}: {val}."
                )
            entry["respondidas_bps"] = val
        elif row.metrica == "satisfacao":
            if not (100 <= val <= 500):
                raise ValueError(f"Satisfação fora da faixa [1..5] em {row.nome_fantasia}: {val}.")
            entry["satisfacao_x100"] = val
        elif row.metrica == "prazo":
            # Metodologia Senacon/MJSP: fornecedores têm até 10 dias corridos para responder
            # (escala `x100` -> `0..1_000` representa `0,00..10,00` dias).
            if not (0 <= val <= 1_000):
                raise ValueError(
                    f"Prazo médio fora da faixa [0..10 dias] em {row.nome_fantasia}: {val}."
                )
            entry["prazo_dias_x100"] = val

    empresas: list[dict[str, Any]] = []
    for entry in grouped.values():
        if (
            entry["solucao_bps"] is None
            and entry["satisfacao_x100"] is None
            and entry["prazo_dias_x100"] is None
            and entry["respondidas_bps"] is None
        ):
            continue
        aliases = resolve_curated_aliases(f"{entry['nome_fantasia']} {entry['razao_social']}")
        empresas.append(
            {
                "id": entry["id"],
                "nome_fantasia": entry["nome_fantasia"],
                "razao_social": entry["razao_social"],
                "aliases": aliases,
                "segmento": entry["segmento"],
                "solucao_bps": entry["solucao_bps"],
                "satisfacao_x100": entry["satisfacao_x100"],
                "prazo_dias_x100": entry["prazo_dias_x100"],
                "respondidas_bps": entry["respondidas_bps"],
            }
        )

    empresas.sort(
        key=lambda item: (
            0 if item["segmento"] == "bancos_financeiras_cartoes" else 1,
            normalize_text(str(item["nome_fantasia"])),
            str(item["id"]),
        )
    )

    if len(empresas) < min_empresas:
        raise ValueError(
            f"Consumidor.gov.br insuficiente: {len(empresas)} empresas < mínimo {min_empresas}."
        )

    if check_required_banks:
        haystack = " | ".join(
            normalize_text(f"{e['nome_fantasia']} {e['razao_social']} {' '.join(e['aliases'])}")
            for e in empresas
        )
        missing = [
            bank
            for bank in REQUIRED_CONSUMIDOR_GOV_BANKS
            if not re.search(rf"\b{re.escape(bank)}\b", haystack)
        ]
        if missing:
            raise ValueError(
                f"Bancos de varejo obrigatórios ausentes no Consumidor.gov.br: {missing}."
            )

    coleta_str = coleta_em or date.today().isoformat()
    return {
        "fonte": "Consumidor.gov.br (Senacon/MJSP)",
        "periodo_dias": periodo_dias,
        "coleta_em": coleta_str,
        "segmentos": [slug for _, slug in CONSUMIDOR_GOV_SEGMENTOS],
        "empresas": empresas,
    }


def build_snapshot_from_data(
    *,
    series_am: dict[str, dict[str, int]],
    series_aa: dict[str, dict[str, int]],
    rdr_periods: list[RdrPeriodRef],
    rdr_rows: list[RdrRawRow],
    output_dir: Path,
    snapshot_tag: str,
    as_of: str | None = None,
    min_months: int = DEFAULT_MIN_MONTHS,
    min_instituicoes: int = DEFAULT_MIN_RDR_INSTITUICOES,
    max_archive_bytes: int = DEFAULT_MAX_ARCHIVE_BYTES,
    check_required_banks: bool = True,
    consumidor_gov_rows: list[ConsumidorGovRawRow] | None = None,
    consumidor_gov_periodo_dias: int = CONSUMIDOR_GOV_PERIODO_DIAS,
    min_consumidor_gov_empresas: int = DEFAULT_MIN_CONSUMIDOR_GOV_EMPRESAS,
    check_required_consumidor_gov_banks: bool = True,
) -> dict[str, Any]:
    """Compila, valida fail-closed e grava `bcb-credito.v1.json.gz` + `manifest.json`."""
    sgs_block = assemble_sgs_block(series_am, series_aa, min_months=min_months)
    rdr_block = assemble_rdr_block(
        rdr_periods,
        rdr_rows,
        min_instituicoes=min_instituicoes,
        check_required_banks=check_required_banks,
    )
    now_utc = datetime.now(UTC).replace(microsecond=0)
    as_of_str = as_of or now_utc.date().isoformat()
    built_at = now_utc.isoformat().replace("+00:00", "Z")

    cg_block: dict[str, Any] | None = None
    if consumidor_gov_rows is not None:
        cg_block = assemble_consumidor_gov_block(
            consumidor_gov_rows,
            periodo_dias=consumidor_gov_periodo_dias,
            coleta_em=as_of_str,
            min_empresas=min_consumidor_gov_empresas,
            check_required_banks=check_required_consumidor_gov_banks,
        )

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "dataset": DATASET_NAME,
        "as_of": as_of_str,
        "license": "ODbL",
        "scale_rate_bps": SCALE_RATE_BPS,
        "scale_index_x100": SCALE_INDEX_X100,
        "sgs": sgs_block,
        "rdr": rdr_block,
        "consumidor_gov_opcional": cg_block,
    }
    semantic_sha = compute_semantic_sha256(payload)
    raw_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    json_sha = _sha256_bytes(raw_json)

    output_dir.mkdir(parents=True, exist_ok=True)
    archive_path = output_dir / ARCHIVE_FILENAME
    archive_sha, archive_bytes = _write_deterministic_gzip(archive_path, raw_json)
    if archive_bytes > max_archive_bytes:
        archive_path.unlink(missing_ok=True)
        raise ValueError(
            f"Snapshot gzip excedeu orçamento máximo: {archive_bytes} > {max_archive_bytes} bytes."
        )

    sources_dict: dict[str, Any] = {
        "license": "ODbL",
        "sgs_endpoint": "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{cod}/dados",
        "sgs_series": {m.slug: {"am": m.sgs_am, "aa": m.sgs_aa} for m in SGS_MODALIDADES},
        "rdr_list_endpoint": "https://www3.bcb.gov.br/rdrweb/rest/ext/ranking",
        "rdr_file_endpoint": "https://www3.bcb.gov.br/rdrweb/rest/ext/ranking/arquivo",
        "consumidor_gov_incluido": cg_block is not None,
    }
    if cg_block is not None:
        sources_dict["consumidor_gov_endpoint"] = CONSUMIDOR_GOV_RANKING_URL
        sources_dict["consumidor_gov_periodo_dias"] = consumidor_gov_periodo_dias

    manifest: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "dataset": DATASET_NAME,
        "snapshot_tag": snapshot_tag,
        "as_of": as_of_str,
        "generated_at": built_at,
        "built_at_utc": built_at,
        "json_filename": JSON_FILENAME,
        "archive_filename": ARCHIVE_FILENAME,
        "json_bytes": len(raw_json),
        "archive_bytes": archive_bytes,
        "json_sha256": json_sha,
        "archive_sha256": archive_sha,
        "semantic_sha256": semantic_sha,
        "scale_rate_bps": SCALE_RATE_BPS,
        "scale_index_x100": SCALE_INDEX_X100,
        "license": "ODbL",
        "sgs_start_ym": sgs_block["start_ym"],
        "sgs_end_ym": sgs_block["end_ym"],
        "sgs_months_count": sgs_block["months_count"],
        "total_modalidades": len(sgs_block["series"]),
        "rdr_trimestres": rdr_block["trimestres"],
        "rdr_ultimo_trimestre": rdr_block["trimestres"][-1],
        "total_instituicoes_rdr": len(rdr_block["instituicoes"]),
        "total_empresas_consumidor_gov": len(cg_block["empresas"]) if cg_block is not None else 0,
        "sources": sources_dict,
    }
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def build_snapshot_live(
    *,
    output_dir: Path,
    snapshot_tag: str,
    min_months: int = DEFAULT_MIN_MONTHS,
    min_instituicoes: int = DEFAULT_MIN_RDR_INSTITUICOES,
    max_archive_bytes: int = DEFAULT_MAX_ARCHIVE_BYTES,
    quarters_keep: int = RDR_QUARTERS_KEEP,
    include_consumidor_gov: bool = True,
    consumidor_gov_best_effort: bool = False,
) -> dict[str, Any]:
    """Coleta dados ao vivo do BCB (SGS + RDR) e opcionalmente Consumidor.gov.br."""
    today = date.today()
    series_am: dict[str, dict[str, int]] = {}
    series_aa: dict[str, dict[str, int]] = {}
    cg_rows: list[ConsumidorGovRawRow] | None = None
    with create_bcb_http_client() as client:
        for spec in SGS_MODALIDADES:
            print(f"[SGS] Baixando {spec.slug} (am={spec.sgs_am}, aa={spec.sgs_aa})...")
            series_am[spec.slug] = fetch_sgs_series(client, spec.sgs_am, end_date=today)
            series_aa[spec.slug] = fetch_sgs_series(client, spec.sgs_aa, end_date=today)
        print(f"[RDR] Baixando últimos {quarters_keep} trimestres de Bancos e financeiras...")
        rdr_periods, rdr_rows = fetch_rdr_recent_quarters(client, keep=quarters_keep)
        if include_consumidor_gov:
            print("[CGOV] Baixando indicadores de bancos/pagamentos (últimos 365 dias)...")
            try:
                cg_rows = fetch_consumidor_gov_banking(client)
            except Exception as exc:
                if not consumidor_gov_best_effort:
                    raise
                print(
                    f"[AVISO] Consumidor.gov.br indisponível ({exc}); "
                    "mantendo consumidor_gov_opcional=null."
                )
                cg_rows = None

    manifest = build_snapshot_from_data(
        series_am=series_am,
        series_aa=series_aa,
        rdr_periods=rdr_periods,
        rdr_rows=rdr_rows,
        output_dir=output_dir,
        snapshot_tag=snapshot_tag,
        min_months=min_months,
        min_instituicoes=min_instituicoes,
        max_archive_bytes=max_archive_bytes,
        consumidor_gov_rows=cg_rows,
    )
    print(
        f"[OK] {ARCHIVE_FILENAME}: {manifest['archive_bytes']} bytes gzip "
        f"({manifest['json_bytes']} bytes JSON) | SGS: {manifest['sgs_start_ym']}.."
        f"{manifest['sgs_end_ym']} ({manifest['sgs_months_count']}m) | "
        f"RDR: {manifest['total_instituicoes_rdr']} instituições "
        f"({manifest['rdr_ultimo_trimestre']}) | "
        f"CGOV: {manifest['total_empresas_consumidor_gov']} empresas"
    )
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Compila snapshot offline BCB Crédito PF "
            "(SGS 10 modalidades + RDR trimestral + Consumidor.gov.br opcional)."
        )
    )
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--snapshot-tag", default=f"data-bcb-{date.today().strftime('%Y-%m')}")
    parser.add_argument("--min-months", type=int, default=DEFAULT_MIN_MONTHS)
    parser.add_argument("--min-instituicoes", type=int, default=DEFAULT_MIN_RDR_INSTITUICOES)
    parser.add_argument("--max-archive-bytes", type=int, default=DEFAULT_MAX_ARCHIVE_BYTES)
    parser.add_argument(
        "--no-consumidor-gov",
        action="store_true",
        help="Mantém consumidor_gov_opcional=null (modo Fase 1).",
    )
    parser.add_argument(
        "--consumidor-gov-best-effort",
        action="store_true",
        help="Em caso de falha de rede na Senacon, mantém consumidor_gov_opcional=null.",
    )
    args = parser.parse_args(argv)

    build_snapshot_live(
        output_dir=args.output_dir,
        snapshot_tag=args.snapshot_tag,
        min_months=args.min_months,
        min_instituicoes=args.min_instituicoes,
        max_archive_bytes=args.max_archive_bytes,
        include_consumidor_gov=not args.no_consumidor_gov,
        consumidor_gov_best_effort=args.consumidor_gov_best_effort,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
