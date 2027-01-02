"""Coletores REST/CSV do Banco Central do Brasil (SGS JSON em blocos + RDR trimestral)."""

from __future__ import annotations

import csv
import io
import json
import time
from dataclasses import dataclass
from datetime import date
from typing import Any

import httpx
from ecobr_core.snapshots import assert_safe_https_url

from etl.bcb.schema import (
    BCB_ALLOWED_HOSTS,
    CONSUMIDOR_GOV_ALLOWED_HOSTS,
    CONSUMIDOR_GOV_METRICAS,
    CONSUMIDOR_GOV_PERIODO_DIAS,
    CONSUMIDOR_GOV_RANKING_URL,
    CONSUMIDOR_GOV_SEGMENTOS,
    RDR_FILE_URL,
    RDR_LIST_URL,
    RDR_QUARTERS_KEEP,
    SCALE_INDEX_X100,
    SCALE_RATE_BPS,
    SGS_BASE_URL,
    START_YM,
    decimal_to_scaled_int,
    normalize_cnpj8,
    normalize_institution_key,
    normalize_text,
    parse_nonneg_int,
    parse_optional_scaled_int,
    parse_ym,
)

_MAX_RESPONSE_BYTES = 10 * 1024 * 1024
_DEFAULT_TIMEOUT = 30.0
_MAX_RETRIES = 3
_SGS_BLOCK_YEARS = 8
_CONSUMIDOR_GOV_PAGE_SIZE = 500
_MAX_CG_PAGES = 20


@dataclass(frozen=True)
class RdrPeriodRef:
    ano: int
    periodicidade: str
    periodo: int
    tipo: str

    @property
    def label(self) -> str:
        return f"{self.ano:04d}-T{self.periodo}"


@dataclass(frozen=True)
class RdrRawRow:
    periodo_label: str
    cnpj8: str | None
    nome: str
    nome_key: str
    tipo: str
    porte: str
    indice_x100: int | None
    reg_procedentes: int
    reg_outras: int
    nao_reguladas: int
    total_reclamacoes: int
    clientes_ccs_scr: int


@dataclass(frozen=True)
class ConsumidorGovRawRow:
    id_empresa: str
    nome_fantasia: str
    razao_social: str
    segmento: str
    metrica: str
    valor_scaled: int | None


def _http_get_bytes(
    client: httpx.Client,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    allowed_hosts: tuple[str, ...] = BCB_ALLOWED_HOSTS,
) -> bytes:
    """GET HTTPS validando allowlist de hosts, com retry/backoff para falhas transitórias."""
    safe_url = assert_safe_https_url(url, allowed_hosts=allowed_hosts)
    last_exc: Exception | None = None
    for attempt in range(_MAX_RETRIES):
        try:
            with client.stream("GET", safe_url, params=params, follow_redirects=False) as resp:
                if resp.status_code in {429, 500, 502, 503, 504} and attempt < _MAX_RETRIES - 1:
                    time.sleep(1.5 * (2**attempt))
                    continue
                resp.raise_for_status()
                chunks: list[bytes] = []
                total = 0
                for chunk in resp.iter_bytes(chunk_size=65_536):
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > _MAX_RESPONSE_BYTES:
                        raise ValueError(
                            f"Resposta BCB excedeu limite seguro de {_MAX_RESPONSE_BYTES} bytes."
                        )
                    chunks.append(chunk)
                return b"".join(chunks)
        except (httpx.TransportError, httpx.HTTPStatusError) as exc:
            if (
                isinstance(exc, httpx.HTTPStatusError)
                and exc.response.status_code != 429
                and exc.response.status_code < 500
            ):
                raise
            last_exc = exc
            if attempt < _MAX_RETRIES - 1:
                time.sleep(1.5 * (2**attempt))
                continue
            raise
    if last_exc is not None:
        raise last_exc
    raise RuntimeError(f"Falha inesperada ao consultar {safe_url}.")


def iter_sgs_date_blocks(
    start_ym: str = START_YM, end_date: date | None = None
) -> list[tuple[str, str]]:
    """Fatia o intervalo [start_ym, end_date] em blocos <= 8 anos (formato DD/MM/YYYY)."""
    sy, sm = parse_ym(start_ym)
    today = end_date or date.today()
    cur_start = date(sy, sm, 1)
    blocks: list[tuple[str, str]] = []
    while cur_start <= today:
        end_year = cur_start.year + _SGS_BLOCK_YEARS - 1
        candidate_end = date(end_year, 12, 31)
        cur_end = candidate_end if candidate_end < today else today
        blocks.append((cur_start.strftime("%d/%m/%Y"), cur_end.strftime("%d/%m/%Y")))
        cur_start = date(cur_end.year + 1, 1, 1)
    return blocks


def parse_sgs_json_rows(raw_rows: Any) -> dict[str, int]:
    """Parseia lista JSON `[{"data": "DD/MM/YYYY", "valor": "1.97"}]` -> `{'YYYY-MM': bps}`."""
    if not isinstance(raw_rows, list):
        raise ValueError("Resposta SGS inválida: esperada lista JSON.")
    out: dict[str, int] = {}
    for item in raw_rows:
        if not isinstance(item, dict):
            continue
        raw_date = str(item.get("data", "")).strip()
        raw_val = str(item.get("valor", "")).strip()
        parts = raw_date.split("/")
        if len(parts) != 3:
            continue
        dd, mm, yyyy = parts
        if not (dd.isdigit() and mm.isdigit() and yyyy.isdigit() and len(yyyy) == 4):
            continue
        ym = f"{yyyy}-{int(mm):02d}"
        if not raw_val or raw_val in {"-", "null", "None"}:
            continue
        bps = decimal_to_scaled_int(raw_val, SCALE_RATE_BPS)
        out[ym] = bps
    return out


def fetch_sgs_series(
    client: httpx.Client,
    code: int,
    *,
    start_ym: str = START_YM,
    end_date: date | None = None,
) -> dict[str, int]:
    """Baixa uma série mensal do SGS em blocos <= 8 anos (REST JSON, sem WSDL)."""
    url = SGS_BASE_URL.format(code=code)
    merged: dict[str, int] = {}
    for data_ini, data_fim in iter_sgs_date_blocks(start_ym=start_ym, end_date=end_date):
        try:
            raw_bytes = _http_get_bytes(
                client,
                url,
                params={"formato": "json", "dataInicial": data_ini, "dataFinal": data_fim},
            )
        except httpx.HTTPStatusError as exc:
            # BCData/SGS retorna 404 quando a janela solicitada ainda não possui observações.
            if exc.response.status_code == 404:
                continue
            raise
        parsed = json.loads(raw_bytes.decode("utf-8"))
        merged.update(parse_sgs_json_rows(parsed))
    return dict(sorted(merged.items()))


def select_latest_rdr_quarters(
    listing_payload: Any,
    *,
    keep: int = RDR_QUARTERS_KEEP,
) -> list[RdrPeriodRef]:
    """Seleciona os `keep` trimestres mais recentes de 'Bancos e financeiras' (cronológico)."""
    if not isinstance(listing_payload, dict) or not isinstance(listing_payload.get("anos"), list):
        raise ValueError("Listagem RDR inválida: campo 'anos' ausente.")
    found: list[RdrPeriodRef] = []
    for year_entry in listing_payload["anos"]:
        if not isinstance(year_entry, dict):
            continue
        ano_raw = str(year_entry.get("ano", "")).strip()
        if not ano_raw.isdigit():
            continue
        ano = int(ano_raw)
        for per_group in year_entry.get("periodicidades", []) or []:
            if not isinstance(per_group, dict):
                continue
            periodicidade = str(per_group.get("periodicidade", "")).strip()
            if periodicidade.upper() != "TRIMESTRAL":
                continue
            for per_item in per_group.get("periodos", []) or []:
                if not isinstance(per_item, dict):
                    continue
                periodo_raw = per_item.get("periodo")
                if not isinstance(periodo_raw, int) or not (1 <= periodo_raw <= 4):
                    continue
                for tipo_item in per_item.get("tipos", []) or []:
                    if not isinstance(tipo_item, dict):
                        continue
                    tipo_str = str(tipo_item.get("tipo", "")).strip()
                    if normalize_text(tipo_str) == "BANCOS E FINANCEIRAS":
                        found.append(
                            RdrPeriodRef(
                                ano=ano,
                                periodicidade=periodicidade,
                                periodo=periodo_raw,
                                tipo=tipo_str,
                            )
                        )
    found.sort(key=lambda r: (r.ano, r.periodo))
    if not found:
        raise ValueError("Nenhum ranking trimestral de Bancos e financeiras encontrado no BCB RDR.")
    return found[-keep:]


def _decode_rdr_csv(raw_bytes: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw_bytes.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("latin-1", errors="replace")


def _resolve_col(header_map: dict[str, int], *candidates: str) -> int | None:
    for cand in candidates:
        norm = normalize_text(cand)
        if norm in header_map:
            return header_map[norm]
    for cand in candidates:
        norm = normalize_text(cand)
        for h_key, idx in header_map.items():
            if norm in h_key:
                return idx
    return None


def parse_rdr_csv(raw_bytes: bytes, periodo_label: str) -> list[RdrRawRow]:
    """Parseia CSV trimestral do BCB RDR (suportando layout 2026 e colunas legadas)."""
    text = _decode_rdr_csv(raw_bytes)
    reader = csv.reader(io.StringIO(text), delimiter=";")
    try:
        header = next(reader)
    except StopIteration as exc:
        raise ValueError(f"CSV RDR vazio para {periodo_label}.") from exc

    header_map: dict[str, int] = {}
    for idx, col in enumerate(header):
        norm = normalize_text(col)
        if norm:
            header_map[norm] = idx

    idx_cat = _resolve_col(header_map, "CATEGORIA")
    idx_tipo = _resolve_col(header_map, "TIPO")
    idx_cnpj = _resolve_col(header_map, "CNPJ IF", "CNPJ")
    idx_nome = _resolve_col(header_map, "INSTITUICAO FINANCEIRA", "INSTITUICAO")
    idx_indice = _resolve_col(header_map, "INDICE")
    idx_proc = _resolve_col(
        header_map,
        "QUANTIDADE DE RECLAMACOES PROCEDENTES",
        "QUANTIDADE DE RECLAMACOES REGULADAS PROCEDENTES",
    )
    idx_proc_extrap = _resolve_col(
        header_map,
        "QUANTIDADE DE RECLAMACOES PROCEDENTES EXTRAPOLADAS",
    )
    idx_outras = _resolve_col(
        header_map,
        "QUANTIDADE DE RECLAMACOES REGULADAS - OUTRAS",
        "QUANTIDADE TOTAL DE RECLAMACOES ANALISADAS",
    )
    idx_nao_reg = _resolve_col(
        header_map,
        "QUANTIDADE DE RECLAMACOES NAO REGULADAS",
    )
    idx_total = _resolve_col(
        header_map,
        "QUANTIDADE TOTAL DE RECLAMACOES RESPONDIDAS",
        "QUANTIDADE TOTAL DE RECLAMACOES",
    )
    idx_clientes = _resolve_col(
        header_map,
        "QUANTIDADE TOTAL DE CLIENTES - CCS E SCR",
        "QUANTIDADE TOTAL DE CLIENTES \u2013 CCS E SCR",
        "QUANTIDADE TOTAL DE CLIENTES",
    )

    if idx_nome is None or idx_clientes is None:
        raise ValueError(
            f"Cabeçalho RDR incompatível em {periodo_label}: colunas encontradas = {header!r}."
        )

    def _cell(row: list[str], col_idx: int | None) -> str:
        if col_idx is None or col_idx >= len(row):
            return ""
        return row[col_idx].strip()

    rows: list[RdrRawRow] = []
    for raw_row in reader:
        if not raw_row or not any(c.strip() for c in raw_row):
            continue
        nome = _cell(raw_row, idx_nome)
        if not nome:
            continue
        categoria = _cell(raw_row, idx_cat)
        tipo_raw = _cell(raw_row, idx_tipo)
        tipo = "conglomerado" if "CONGLOM" in normalize_text(tipo_raw) else "banco_financeira"
        cnpj8 = normalize_cnpj8(_cell(raw_row, idx_cnpj))
        indice_x100 = parse_optional_scaled_int(_cell(raw_row, idx_indice), SCALE_INDEX_X100)
        clientes = parse_nonneg_int(_cell(raw_row, idx_clientes))

        # No layout 2026 do BCB, preserva-se `procedentes` bruto quando > 0;
        # `extrapoladas` é usado apenas como fallback quando `procedentes == 0`.
        proc = parse_nonneg_int(_cell(raw_row, idx_proc))
        if idx_proc_extrap is not None and proc == 0:
            proc_extrap = parse_nonneg_int(_cell(raw_row, idx_proc_extrap))
            proc = max(proc, proc_extrap)

        total_rec = parse_nonneg_int(_cell(raw_row, idx_total))
        outras_val = parse_nonneg_int(_cell(raw_row, idx_outras))
        nao_reg_val = parse_nonneg_int(_cell(raw_row, idx_nao_reg))

        if idx_nao_reg is None:
            # Layout 2026 não separa "não reguladas" de "outras": `reg_outras` agrega
            # todo o restante das reclamações respondidas (`total_rec - proc`).
            nao_reg_val = 0
            outras_val = max(0, total_rec - proc)

        if total_rec == 0:
            total_rec = proc + outras_val + nao_reg_val

        cat_norm = normalize_text(categoria)
        porte = "top15" if (cat_norm.startswith("TOP 15") or clientes >= 4_000_000) else "demais"
        nome_key = normalize_institution_key(nome)
        rows.append(
            RdrRawRow(
                periodo_label=periodo_label,
                cnpj8=cnpj8,
                nome=nome,
                nome_key=nome_key,
                tipo=tipo,
                porte=porte,
                indice_x100=indice_x100,
                reg_procedentes=proc,
                reg_outras=outras_val,
                nao_reguladas=nao_reg_val,
                total_reclamacoes=total_rec,
                clientes_ccs_scr=clientes,
            )
        )
    return rows


def fetch_rdr_recent_quarters(
    client: httpx.Client,
    *,
    keep: int = RDR_QUARTERS_KEEP,
) -> tuple[list[RdrPeriodRef], list[RdrRawRow]]:
    """Baixa a lista RDR e os CSVs dos `keep` trimestres mais recentes de Bancos e financeiras."""
    list_bytes = _http_get_bytes(client, RDR_LIST_URL)
    listing = json.loads(list_bytes.decode("utf-8"))
    periods = select_latest_rdr_quarters(listing, keep=keep)
    all_rows: list[RdrRawRow] = []
    for ref in periods:
        csv_bytes = _http_get_bytes(
            client,
            RDR_FILE_URL,
            params={
                "ano": ref.ano,
                "periodicidade": ref.periodicidade,
                "periodo": ref.periodo,
                "tipo": ref.tipo,
            },
        )
        all_rows.extend(parse_rdr_csv(csv_bytes, ref.label))
    return periods, all_rows


def parse_consumidor_gov_page(
    payload: Any,
    *,
    segmento: str,
    metrica: str,
) -> tuple[list[ConsumidorGovRawRow], int]:
    """Parseia página JSON de `indicador/ranking/listar.json` do Consumidor.gov.br."""
    if not isinstance(payload, dict) or not isinstance(payload.get("dados"), dict):
        raise ValueError(
            f"Resposta Consumidor.gov.br inválida ({segmento}/{metrica}): campo 'dados' ausente."
        )
    dados = payload["dados"]
    total_raw = dados.get("iTotalRecords", 0)
    if isinstance(total_raw, int) and not isinstance(total_raw, bool) and total_raw >= 0:
        total = total_raw
    elif isinstance(total_raw, str):
        total_str = total_raw.strip()
        total = int(total_str) if (total_str.isascii() and total_str.isdigit()) else 0
    else:
        total = 0
    rows_raw = dados.get("aaData")
    if not isinstance(rows_raw, list):
        raise ValueError(
            f"Resposta Consumidor.gov.br inválida ({segmento}/{metrica}): 'aaData' ausente."
        )

    out: list[ConsumidorGovRawRow] = []
    for item in rows_raw:
        if not isinstance(item, dict):
            continue
        id_emp = str(item.get("numeroIdentificacao") or "").strip()
        nome_fantasia = str(
            item.get("nomeFantasia") or item.get("nomeFantasiaOuRazaoSocial") or ""
        ).strip()
        razao_social = str(item.get("nome") or nome_fantasia).strip()
        if not id_emp or not (nome_fantasia or razao_social):
            continue
        raw_val = item.get("valor")
        val_str = "" if raw_val is None else str(raw_val).strip()
        valor_scaled = parse_optional_scaled_int(val_str, SCALE_INDEX_X100)
        out.append(
            ConsumidorGovRawRow(
                id_empresa=id_emp,
                nome_fantasia=nome_fantasia or razao_social,
                razao_social=razao_social or nome_fantasia,
                segmento=segmento,
                metrica=metrica,
                valor_scaled=valor_scaled,
            )
        )
    return out, total


def fetch_consumidor_gov_banking(
    client: httpx.Client,
    *,
    periodo_dias: int = CONSUMIDOR_GOV_PERIODO_DIAS,
) -> list[ConsumidorGovRawRow]:
    """Coleta indicadores públicos dos segmentos financeiros/pagamentos do Consumidor.gov.br."""
    all_rows: list[ConsumidorGovRawRow] = []
    for seg_id, seg_slug in CONSUMIDOR_GOV_SEGMENTOS:
        for metrica in CONSUMIDOR_GOV_METRICAS:
            offset = 0
            echo = 1
            while True:
                if echo > _MAX_CG_PAGES:
                    raise ValueError(
                        f"Paginação Consumidor.gov.br ({seg_slug}/{metrica}) excedeu "
                        f"limite seguro de {_MAX_CG_PAGES} páginas."
                    )
                raw_bytes = _http_get_bytes(
                    client,
                    CONSUMIDOR_GOV_RANKING_URL,
                    params={
                        "sEcho": echo,
                        "iDisplayStart": offset,
                        "iDisplayLength": _CONSUMIDOR_GOV_PAGE_SIZE,
                        "periodo": periodo_dias,
                        "segmento": seg_id,
                        "tipo": metrica,
                    },
                    allowed_hosts=CONSUMIDOR_GOV_ALLOWED_HOSTS,
                )
                parsed = json.loads(raw_bytes.decode("utf-8"))
                page_rows, total = parse_consumidor_gov_page(
                    parsed,
                    segmento=seg_slug,
                    metrica=metrica,
                )
                all_rows.extend(page_rows)
                if not page_rows:
                    break
                offset += len(page_rows)
                echo += 1
                if offset >= total:
                    break
    return all_rows


def create_bcb_http_client(timeout: float = _DEFAULT_TIMEOUT) -> httpx.Client:
    """Cria cliente HTTP seguro com timeout explícito e User-Agent institucional."""
    return httpx.Client(
        timeout=httpx.Timeout(timeout),
        headers={
            "User-Agent": "direitos-br-etl-bcb/1.0 (+https://github.com/vstiago/direitos-br)",
            "Accept": "application/json, text/csv, */*",
        },
    )


__all__ = [
    "ConsumidorGovRawRow",
    "RdrPeriodRef",
    "RdrRawRow",
    "create_bcb_http_client",
    "fetch_consumidor_gov_banking",
    "fetch_rdr_recent_quarters",
    "fetch_sgs_series",
    "iter_sgs_date_blocks",
    "parse_consumidor_gov_page",
    "parse_rdr_csv",
    "parse_sgs_json_rows",
    "select_latest_rdr_quarters",
]
