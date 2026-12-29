"""Orquestrador ETL `etl.aneel.build`: compila `aneel-tarifas.v1.json.gz` e `manifest.json`."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from etl.aneel.schema import (
    ANEEL_ALLOWED_HOSTS,
    ARCHIVE_FILENAME,
    BANDEIRAS_REF,
    COMPONENTES_PACKAGE_ID,
    DATASET_NAME,
    DEFAULT_FIO_B_TUSD_DEN,
    DEFAULT_FIO_B_TUSD_NUM,
    DEFAULT_MAX_ARCHIVE_BYTES,
    DEFAULT_MAX_MISSING_B1_RATIO,
    DEFAULT_MEDIAN_B1_TOTAL_MAX,
    DEFAULT_MEDIAN_B1_TOTAL_MIN,
    DEFAULT_MIN_DISTRIBUIDORAS,
    IRRIGACAO_DESCONTOS_ART186,
    JSON_FILENAME,
    PDD_PACKAGE_ID,
    SCALE_DEMAND,
    SCALE_ENERGY,
    SCHEMA_VERSION,
    TARIFAS_PACKAGE_ID,
    TOP_20_CONCESSIONARIAS,
    PostoPontaEntry,
    canonical_json_bytes,
    classify_unit,
    compute_median_int,
    compute_semantic_sha256,
    encode_demand_to_int_checked,
    encode_energy_to_int_checked,
    load_postos_ponta,
    normalize_text,
    parse_iso_or_br_date,
)
from etl.aneel.sources import (
    ComponenteRow,
    ParseStats,
    SchemaInspector,
    TarifaRow,
    classify_component,
    download_file_safe,
    fetch_ckan_resources,
    parse_componentes_file,
    parse_pdd_ufs,
    parse_tarifas_file,
    select_componentes_resources,
    select_pdd_resource,
    select_tarifas_resource,
)

_REH_NUM_YEAR_RE = re.compile(r"(\d[\d.]*)\s*/\s*(\d{4})")


def _reh_sort_key(reh: str) -> tuple[int, int, str]:
    match = _REH_NUM_YEAR_RE.search(reh)
    if not match:
        return (0, 0, reh)
    num = int(match.group(1).replace(".", ""))
    year = int(match.group(2))
    return (year, num, reh)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1_048_576), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _agent_key(cnpj: str | None, sigla: str) -> str:
    if cnpj is not None:
        return cnpj
    return f"SIGLA:{normalize_text(sigla)}"


def _is_demand_unit(unit: str) -> bool:
    return classify_unit(unit) in {"demand_kw", "demand_mw"}


def _posto_bucket(posto: str) -> str:
    norm = normalize_text(posto)
    if norm == "PONTA":
        return "p"
    if norm == "INTERMEDIARIO":
        return "i"
    if "FORA" in norm and "PONTA" in norm:
        return "fp"
    return "na"


def _modalidade_bucket(modalidade: str) -> str | None:
    norm = normalize_text(modalidade)
    if "CONVENCIONAL" in norm:
        return "conv"
    if "BRANCA" in norm:
        return "branca"
    if "VERDE" in norm:
        return "verde"
    if "AZUL" in norm:
        return "azul"
    return None


def _class_priority(subgrupo: str, classe: str, subclasse: str, detalhe: str) -> int:
    score = 0
    if subgrupo == "B1":
        if classe == "RESIDENCIAL":
            score += 40
        elif not classe:
            score += 10
        if subclasse == "RESIDENCIAL":
            score += 40
        elif subclasse == "NAO SE APLICA":
            score += 20
        elif not subclasse:
            score += 10
        elif "BAIXA RENDA" in subclasse:
            score -= 100
    elif subgrupo == "B2":
        if "RURAL" in classe:
            score += 40
        elif not classe:
            score += 10
        if subclasse == "RURAL":
            score += 40
        elif "AGROPECUARIA" in subclasse:
            score += 30
        elif subclasse == "NAO SE APLICA":
            score += 20
        elif not subclasse:
            score += 10
        elif any(tok in subclasse for tok in ("IRRIG", "AQUIC", "SERVICO PUBLICO")):
            score -= 50
    elif subgrupo == "A4":
        if classe == "NAO SE APLICA":
            score += 40
        elif not classe:
            score += 20
        elif any(tok in classe for tok in ("RURAL", "IRRIG", "SERVICO PUBLICO")):
            score -= 50
        if subclasse == "NAO SE APLICA":
            score += 40
        elif not subclasse:
            score += 20
        else:
            score -= 20

    if detalhe == "NAO SE APLICA":
        score += 20
    elif not detalhe:
        score += 10
    else:
        score -= 20
    return score


@dataclass
class _TarifaChoice:
    priority: int
    value_tusd: int
    value_te: int


@dataclass
class _CompAccumulator:
    """Acumula componentes Fio B e CDE por (posto, prioridade) evitando dupla contagem."""

    priority: int
    fio_b_values: dict[str, int] = field(default_factory=dict)
    cde_tusd_exact: dict[str, int] = field(default_factory=dict)
    cde_tusd_variant: dict[str, int] = field(default_factory=dict)
    cde_te_exact: dict[str, int] = field(default_factory=dict)
    cde_te_variant: dict[str, int] = field(default_factory=dict)

    def add(self, family: str, token: str, is_exact: bool, encoded: int) -> None:
        if family == "FIO_B":
            self.fio_b_values[token] = encoded
        elif family == "CDE_TUSD":
            target = self.cde_tusd_exact if is_exact else self.cde_tusd_variant
            target[token] = encoded
        elif family == "CDE_TE":
            target = self.cde_te_exact if is_exact else self.cde_te_variant
            target[token] = encoded

    def fio_b_total(self) -> int | None:
        if not self.fio_b_values:
            return None
        return sum(self.fio_b_values.values())

    def cde_total(self) -> int | None:
        # Soma estritamente rótulos exatos (TUSD_CDE / TE_CDE) para evitar dupla contagem
        # entre variantes sobrepostas (ex.: ESCASSEZ vs. ESCASSEZ_HIDRICA vs. COVID).
        if not self.cde_tusd_exact and not self.cde_te_exact:
            return None
        return sum(self.cde_tusd_exact.values()) + sum(self.cde_te_exact.values())


DEFAULT_MAX_PRORROGADA_DAYS = 540


def _select_effective_window(
    rows: Sequence[TarifaRow],
    as_of: date,
    *,
    max_prorrogada_days: int = DEFAULT_MAX_PRORROGADA_DAYS,
) -> tuple[date, date | None, str, bool] | None:
    """Seleciona vigência ativa para `as_of`, ou prorrogada recente (<= `max_prorrogada_days`)."""
    candidates = [r for r in rows if r.inicio <= as_of]
    if not candidates:
        return None
    active = [r for r in candidates if r.fim is None or r.fim >= as_of]
    pool = active if active else candidates
    prorrogada = not bool(active)
    best = max(pool, key=lambda r: (r.inicio, _reh_sort_key(r.reh)))
    if prorrogada and (best.fim is None or (as_of - best.fim).days > max_prorrogada_days):
        return None
    return best.inicio, best.fim, best.reh, prorrogada


def _select_component_window(
    rows: Sequence[ComponenteRow],
    *,
    target_inicio: date,
    target_reh: str,
) -> tuple[list[ComponenteRow], bool]:
    """Seleciona somente componentes da mesma janela `vigencia_ini`/`reh` (sem cruzar anos)."""
    if not rows:
        return [], False
    exact = [
        r for r in rows if r.inicio == target_inicio and (not target_reh or r.reh == target_reh)
    ]
    if exact:
        return exact, False
    same_start = [r for r in rows if r.inicio == target_inicio]
    if same_start:
        return same_start, False
    return [], True


def _index_postos_ponta(
    entries: Sequence[PostoPontaEntry],
) -> tuple[dict[str, PostoPontaEntry], dict[str, PostoPontaEntry]]:
    by_cnpj: dict[str, PostoPontaEntry] = {}
    by_alias: dict[str, PostoPontaEntry] = {}
    for entry in entries:
        if entry.cnpj is not None:
            by_cnpj[entry.cnpj] = entry
        for alias in (*entry.aliases, entry.slug):
            norm = normalize_text(alias)
            if norm:
                by_alias[norm] = entry
    return by_cnpj, by_alias


def _match_posto_ponta(
    cnpj: str | None,
    sigla: str,
    by_cnpj: dict[str, PostoPontaEntry],
    by_alias: dict[str, PostoPontaEntry],
) -> dict[str, Any] | None:
    entry: PostoPontaEntry | None = None
    if cnpj is not None and cnpj in by_cnpj:
        entry = by_cnpj[cnpj]
    else:
        sigla_norm = normalize_text(sigla)
        if sigla_norm in by_alias:
            entry = by_alias[sigla_norm]
    if entry is None or not entry.has_valid_ponta or entry.status == "divergencia_a_confirmar":
        return None
    return {
        "ini": entry.ponta_ini,
        "fim": entry.ponta_fim,
        "inter_antes_min": entry.inter_antes_min,
        "inter_depois_min": entry.inter_depois_min,
        "status": entry.status,
    }


def _put_tarifa(
    store: dict[str, _TarifaChoice],
    key: str,
    priority: int,
    tusd: int,
    te: int,
) -> None:
    prev = store.get(key)
    if prev is None or priority > prev.priority:
        store[key] = _TarifaChoice(priority=priority, value_tusd=tusd, value_te=te)


def _pick_comp_bucket(
    buckets: dict[tuple[str, str, str], _CompAccumulator],
    subgrupo: str,
    modalidade: str,
    posto_order: Sequence[str],
) -> _CompAccumulator | None:
    for posto in posto_order:
        acc = buckets.get((subgrupo, modalidade, posto))
        if acc is not None:
            return acc
    return None


def _compile_distribuidora(
    *,
    key: str,
    cnpj: str | None,
    sigla: str,
    tarifa_rows: Sequence[TarifaRow],
    comp_rows: Sequence[ComponenteRow],
    as_of: date,
    ufs_by_cnpj: dict[str, set[str]],
    ufs_by_sigla: dict[str, set[str]],
    ponta_by_cnpj: dict[str, PostoPontaEntry],
    ponta_by_alias: dict[str, PostoPontaEntry],
    fio_b_matched: set[str],
    cde_matched: set[str],
    cde_ignored: set[str],
) -> tuple[dict[str, Any] | None, int, bool]:
    rounding_count = 0
    window = _select_effective_window(tarifa_rows, as_of)
    if window is None:
        return None, 0, False
    vig_ini, vig_fim, reh, prorrogada = window
    selected_tarifas = [r for r in tarifa_rows if r.inicio == vig_ini and r.reh == reh]
    if not selected_tarifas:
        selected_tarifas = [r for r in tarifa_rows if r.inicio == vig_ini]

    energy_store: dict[str, _TarifaChoice] = {}
    demand_store: dict[str, _TarifaChoice] = {}

    for row in selected_tarifas:
        mod = _modalidade_bucket(row.modalidade)
        if mod is None:
            continue
        posto = _posto_bucket(row.posto)
        priority = _class_priority(row.subgrupo, row.classe, row.subclasse, row.detalhe)
        if _is_demand_unit(row.unidade):
            dem_tusd, r1 = encode_demand_to_int_checked(row.tusd, row.unidade)
            dem_te, r2 = encode_demand_to_int_checked(row.te, row.unidade)
            rounding_count += int(r1) + int(r2)
            _put_tarifa(demand_store, f"{row.subgrupo}:{mod}:{posto}", priority, dem_tusd, dem_te)
        else:
            en_tusd, r1 = encode_energy_to_int_checked(row.tusd, row.unidade)
            en_te, r2 = encode_energy_to_int_checked(row.te, row.unidade)
            rounding_count += int(r1) + int(r2)
            _put_tarifa(energy_store, f"{row.subgrupo}:{mod}:{posto}", priority, en_tusd, en_te)

    selected_comps, comp_mismatch = _select_component_window(
        comp_rows,
        target_inicio=vig_ini,
        target_reh=reh,
    )
    comp_buckets: dict[tuple[str, str, str], _CompAccumulator] = {}
    for crow in selected_comps:
        if _is_demand_unit(crow.unidade):
            continue
        mod = _modalidade_bucket(crow.modalidade)
        if mod is None:
            continue
        family, token, is_exact = classify_component(crow.componente_raw)
        if family is None or token is None:
            continue
        if family == "FIO_B":
            fio_b_matched.add(crow.componente_raw)
        elif is_exact:
            cde_matched.add(crow.componente_raw)
        else:
            cde_ignored.add(crow.componente_raw)
        posto = _posto_bucket(crow.posto)
        priority = _class_priority(crow.subgrupo, crow.classe, crow.subclasse, crow.detalhe)
        bucket_key = (crow.subgrupo, mod, posto)
        acc = comp_buckets.get(bucket_key)
        if acc is None or priority > acc.priority:
            acc = _CompAccumulator(priority=priority)
            comp_buckets[bucket_key] = acc
        if priority < acc.priority:
            continue
        encoded_comp, rounded = encode_energy_to_int_checked(crow.valor, crow.unidade)
        rounding_count += int(rounded)
        acc.add(family, token, is_exact, encoded_comp)

    def _pair(choice: _TarifaChoice | None) -> dict[str, int] | None:
        if choice is None:
            return None
        return {"tusd": choice.value_tusd, "te": choice.value_te}

    def _bt_block(sub: str) -> dict[str, Any] | None:
        conv = _pair(energy_store.get(f"{sub}:conv:na"))
        branca_p = _pair(energy_store.get(f"{sub}:branca:p"))
        branca_i = _pair(energy_store.get(f"{sub}:branca:i"))
        branca_fp = _pair(energy_store.get(f"{sub}:branca:fp"))
        branca = (
            {"p": branca_p, "i": branca_i, "fp": branca_fp}
            if any(x is not None for x in (branca_p, branca_i, branca_fp))
            else None
        )
        comp_acc = _pick_comp_bucket(comp_buckets, sub, "conv", ("na", "fp", "p"))
        fio_b = comp_acc.fio_b_total() if comp_acc is not None else None
        cde = comp_acc.cde_total() if comp_acc is not None else None
        if conv is None and branca is None and fio_b is None and cde is None:
            return None
        return {
            "conv": conv,
            "branca": branca,
            "fio_b": fio_b,
            "cde": cde,
        }

    verde_dem_choice = demand_store.get("A4:verde:na") or demand_store.get("A4:verde:fp")
    verde_p = _pair(energy_store.get("A4:verde:p"))
    verde_fp = _pair(energy_store.get("A4:verde:fp"))
    verde_comp = _pick_comp_bucket(comp_buckets, "A4", "verde", ("fp", "na", "p"))
    verde = (
        {
            "dem": verde_dem_choice.value_tusd if verde_dem_choice is not None else None,
            "p": verde_p,
            "fp": verde_fp,
            "fio_b": verde_comp.fio_b_total() if verde_comp is not None else None,
            "cde": verde_comp.cde_total() if verde_comp is not None else None,
        }
        if any(x is not None for x in (verde_dem_choice, verde_p, verde_fp, verde_comp))
        else None
    )

    azul_dem_p = demand_store.get("A4:azul:p")
    azul_dem_fp = demand_store.get("A4:azul:fp")
    azul_p = _pair(energy_store.get("A4:azul:p"))
    azul_fp = _pair(energy_store.get("A4:azul:fp"))
    azul_comp = _pick_comp_bucket(comp_buckets, "A4", "azul", ("fp", "na", "p"))
    azul = (
        {
            "dem_p": azul_dem_p.value_tusd if azul_dem_p is not None else None,
            "dem_fp": azul_dem_fp.value_tusd if azul_dem_fp is not None else None,
            "p": azul_p,
            "fp": azul_fp,
            "fio_b": azul_comp.fio_b_total() if azul_comp is not None else None,
            "cde": azul_comp.cde_total() if azul_comp is not None else None,
        }
        if any(x is not None for x in (azul_dem_p, azul_dem_fp, azul_p, azul_fp, azul_comp))
        else None
    )

    a4 = {"verde": verde, "azul": azul} if (verde is not None or azul is not None) else None
    b1 = _bt_block("B1")
    b2 = _bt_block("B2")
    if b1 is None and b2 is None and a4 is None:
        return None, rounding_count, comp_mismatch

    sigla_norm = normalize_text(sigla)
    ufs_set: set[str] = set()
    if cnpj is not None and cnpj in ufs_by_cnpj:
        ufs_set.update(ufs_by_cnpj[cnpj])
    if not ufs_set and sigla_norm in ufs_by_sigla:
        ufs_set.update(ufs_by_sigla[sigla_norm])

    ponta = _match_posto_ponta(cnpj, sigla, ponta_by_cnpj, ponta_by_alias)

    return (
        {
            "id": key,
            "sigla": sigla,
            "cnpj": cnpj,
            "ufs": sorted(ufs_set),
            "reh": reh or None,
            "vigencia_ini": vig_ini.isoformat(),
            "vigencia_fim": vig_fim.isoformat() if vig_fim is not None else None,
            "prorrogada": prorrogada,
            "b1": b1,
            "b2": b2,
            "a4": a4,
            "ponta": ponta,
        },
        rounding_count,
        comp_mismatch,
    )


def _check_non_negative(dist_id: str, obj: Any, path: str = "") -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            _check_non_negative(dist_id, v, f"{path}.{k}" if path else str(k))
    elif isinstance(obj, int) and not isinstance(obj, bool) and obj < 0:
        raise RuntimeError(f"Circuit breaker: valor negativo em {dist_id} ({path}={obj}).")


def _check_fio_b_ratio(dist_id: str, label: str, fio_b: Any, tusd: Any) -> None:
    if (
        isinstance(fio_b, int)
        and isinstance(tusd, int)
        and tusd >= 0
        and fio_b * DEFAULT_FIO_B_TUSD_DEN > tusd * DEFAULT_FIO_B_TUSD_NUM
    ):
        raise RuntimeError(
            f"Circuit breaker: fio_b > tusd (+1%) em {dist_id} ({label}: fio_b={fio_b}, "
            f"tusd={tusd})."
        )


def validate_circuit_breakers(
    distribuidoras: Sequence[dict[str, Any]],
    *,
    archive_bytes: int,
    min_distribuidoras: int = DEFAULT_MIN_DISTRIBUIDORAS,
    max_archive_bytes: int = DEFAULT_MAX_ARCHIVE_BYTES,
    max_missing_b1_ratio: Decimal = DEFAULT_MAX_MISSING_B1_RATIO,
    require_top_concessionarias: bool = True,
    top_concessionarias: Sequence[tuple[str, tuple[str, ...]]] = TOP_20_CONCESSIONARIAS,
    median_b1_total_min: int = DEFAULT_MEDIAN_B1_TOTAL_MIN,
    median_b1_total_max: int = DEFAULT_MEDIAN_B1_TOTAL_MAX,
) -> None:
    """Valida limites de integridade, cobertura, escala e tamanho antes de publicar snapshot."""
    total = len(distribuidoras)
    if total < min_distribuidoras:
        raise RuntimeError(
            f"Circuit breaker: total de distribuidoras abaixo do mínimo "
            f"({total} < {min_distribuidoras})."
        )

    if archive_bytes > max_archive_bytes:
        raise RuntimeError(
            f"Circuit breaker: arquivo compactado excede teto "
            f"({archive_bytes} > {max_archive_bytes} bytes)."
        )

    if require_top_concessionarias:
        present_siglas = {normalize_text(str(d.get("sigla", ""))) for d in distribuidoras}
        missing_groups: list[str] = []
        hints: list[str] = []
        for group_name, aliases in top_concessionarias:
            if not any(normalize_text(alias) in present_siglas for alias in aliases):
                missing_groups.append(group_name)
                prefix = normalize_text(group_name.split("_", 1)[0])
                near = sorted(
                    s
                    for s in present_siglas
                    if prefix and len(s) >= 2 and (prefix in s or s in prefix)
                )
                if near:
                    hints.append(f"{group_name} ~ {near[:10]}")
        if missing_groups:
            missing_list = ", ".join(missing_groups)
            hint_msg = f" | candidatos próximos: {'; '.join(hints)}" if hints else ""
            raise RuntimeError(
                f"Circuit breaker: concessionárias obrigatórias ausentes: {missing_list} "
                f"(total={total}, archive_bytes={archive_bytes}){hint_msg}."
            )

    missing_b1_conv = 0
    missing_b1_fio_b = 0
    for dist in distribuidoras:
        dist_id = str(dist.get("id", "?"))
        for sub_key in ("b1", "b2", "a4"):
            _check_non_negative(dist_id, dist.get(sub_key), sub_key)

        b1 = dist.get("b1")
        conv = b1.get("conv") if isinstance(b1, dict) else None
        fio_b = b1.get("fio_b") if isinstance(b1, dict) else None
        if not isinstance(conv, dict):
            missing_b1_conv += 1
        else:
            b1_tusd = conv.get("tusd")
            b1_te = conv.get("te")
            if not isinstance(b1_tusd, int) or b1_tusd <= 0:
                raise RuntimeError(
                    f"Circuit breaker: b1.conv.tusd deve ser > 0 em {dist_id} ({b1_tusd!r})."
                )
            if not isinstance(b1_te, int) or b1_te <= 0:
                raise RuntimeError(
                    f"Circuit breaker: b1.conv.te deve ser > 0 em {dist_id} ({b1_te!r})."
                )
            _check_fio_b_ratio(dist_id, "b1.conv", fio_b, b1_tusd)
        if fio_b is None:
            missing_b1_fio_b += 1

        b2 = dist.get("b2")
        if isinstance(b2, dict) and isinstance(b2.get("conv"), dict):
            _check_fio_b_ratio(dist_id, "b2.conv", b2.get("fio_b"), b2["conv"].get("tusd"))

        a4 = dist.get("a4")
        if isinstance(a4, dict):
            for mod_name in ("verde", "azul"):
                mod = a4.get(mod_name)
                if isinstance(mod, dict) and isinstance(mod.get("fp"), dict):
                    _check_fio_b_ratio(
                        dist_id, f"a4.{mod_name}.fp", mod.get("fio_b"), mod["fp"].get("tusd")
                    )

    if total > 0:
        if Decimal(missing_b1_conv) > max_missing_b1_ratio * Decimal(total):
            raise RuntimeError(
                f"Circuit breaker: b1.conv ausente em {missing_b1_conv}/{total} "
                f"(limite {max_missing_b1_ratio:.2%})."
            )
        if Decimal(missing_b1_fio_b) > max_missing_b1_ratio * Decimal(total):
            raise RuntimeError(
                f"Circuit breaker: b1.fio_b ausente em {missing_b1_fio_b}/{total} "
                f"(limite {max_missing_b1_ratio:.2%})."
            )

    resumo = _compute_resumo_nacional(distribuidoras)
    b1_total_med = resumo.get("b1_total_mediana")
    if isinstance(b1_total_med, int) and not (
        median_b1_total_min <= b1_total_med <= median_b1_total_max
    ):
        raise RuntimeError(
            f"Circuit breaker: mediana nacional b1_total fora da faixa de sanidade "
            f"({b1_total_med} fora de [{median_b1_total_min}, {median_b1_total_max}])."
        )


def _compute_resumo_nacional(distribuidoras: Sequence[dict[str, Any]]) -> dict[str, int | None]:
    tusds: list[int] = []
    tes: list[int] = []
    totals: list[int] = []
    fio_bs: list[int] = []
    cdes: list[int] = []
    for dist in distribuidoras:
        b1 = dist.get("b1")
        if not isinstance(b1, dict):
            continue
        conv = b1.get("conv")
        if isinstance(conv, dict):
            tusd = conv.get("tusd")
            te = conv.get("te")
            if isinstance(tusd, int) and isinstance(te, int):
                tusds.append(tusd)
                tes.append(te)
                totals.append(tusd + te)
        fio_b = b1.get("fio_b")
        if isinstance(fio_b, int):
            fio_bs.append(fio_b)
        cde = b1.get("cde")
        if isinstance(cde, int):
            cdes.append(cde)

    return {
        "b1_tusd_mediana": compute_median_int(tusds),
        "b1_te_mediana": compute_median_int(tes),
        "b1_total_mediana": compute_median_int(totals),
        "b1_fio_b_mediana": compute_median_int(fio_bs),
        "b1_cde_mediana": compute_median_int(cdes),
    }


def build_aneel_snapshot(
    *,
    output_dir: Path,
    snapshot_tag: str,
    as_of: date | None = None,
    postos_ponta_path: Path = Path("etl/aneel/postos_ponta.json"),
    tarifas_csv: Path | None = None,
    componentes_inputs: Sequence[Path] | None = None,
    indqual_csv: Path | None = None,
    pdd_csv: Path | None = None,
    inspect_schema: bool = False,
    min_distribuidoras: int = DEFAULT_MIN_DISTRIBUIDORAS,
    max_archive_bytes: int = DEFAULT_MAX_ARCHIVE_BYTES,
    max_missing_b1_ratio: Decimal = DEFAULT_MAX_MISSING_B1_RATIO,
    require_top_concessionarias: bool = True,
    generated_at: str | None = None,
    allowed_hosts: tuple[str, ...] = ANEEL_ALLOWED_HOSTS,
) -> dict[str, Any]:
    """Executa ETL completo e grava `aneel-tarifas.v1.json.gz` e `manifest.json`."""
    resolved_as_of = as_of or datetime.now(tz=UTC).date()
    built_at = (
        generated_at
        if generated_at is not None
        else datetime.now(tz=UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    ponta_entries = load_postos_ponta(postos_ponta_path)
    ponta_by_cnpj, ponta_by_alias = _index_postos_ponta(ponta_entries)
    postos_ponta_sha256 = _sha256_file(postos_ponta_path)

    inspector = SchemaInspector() if inspect_schema else None
    source_meta: dict[str, Any] = {
        "license": "ODbL",
        "tarifas_package_id": TARIFAS_PACKAGE_ID,
        "componentes_package_id": COMPONENTES_PACKAGE_ID,
        "pdd_package_id": PDD_PACKAGE_ID,
        "postos_ponta_sha256": postos_ponta_sha256,
    }

    with tempfile.TemporaryDirectory(prefix="direitos-br-etl-aneel-") as tmp_str:
        tmp_dir = Path(tmp_str)

        if tarifas_csv is not None:
            resolved_tarifas = tarifas_csv
            source_meta["tarifas_origin"] = tarifas_csv.name
            source_meta["tarifas_format"] = tarifas_csv.suffix.lstrip(".").upper() or "CSV"
            source_meta["tarifas_sha256"] = _sha256_file(tarifas_csv)
        else:
            t_resources = fetch_ckan_resources(TARIFAS_PACKAGE_ID, allowed_hosts=allowed_hosts)
            t_res = select_tarifas_resource(t_resources)
            ext = ".parquet" if t_res.format == "PARQUET" else ".csv"
            resolved_tarifas = tmp_dir / f"tarifas{ext}"
            source_meta["tarifas_sha256"] = download_file_safe(
                t_res.url,
                resolved_tarifas,
                allowed_hosts=allowed_hosts,
            )
            source_meta["tarifas_origin"] = t_res.url
            source_meta["tarifas_resource_id"] = t_res.resource_id
            source_meta["tarifas_format"] = t_res.format
            source_meta["tarifas_last_modified"] = (
                t_res.last_modified.isoformat() if t_res.last_modified else None
            )

        resolved_componentes: list[Path] = []
        if componentes_inputs:
            resolved_componentes = list(componentes_inputs)
            source_meta["componentes_sources"] = [
                {
                    "origin": p.name,
                    "format": p.suffix.lstrip(".").upper() or "CSV",
                    "sha256": _sha256_file(p),
                }
                for p in resolved_componentes
            ]
        else:
            c_resources = fetch_ckan_resources(COMPONENTES_PACKAGE_ID, allowed_hosts=allowed_hosts)
            selected_comp = select_componentes_resources(c_resources, as_of=resolved_as_of)
            comp_records: list[dict[str, Any]] = []
            for year, c_res in selected_comp:
                ext = ".parquet" if c_res.format == "PARQUET" else ".csv"
                dest = tmp_dir / f"componentes-{year}{ext}"
                sha = download_file_safe(c_res.url, dest, allowed_hosts=allowed_hosts)
                resolved_componentes.append(dest)
                comp_records.append(
                    {
                        "year": year,
                        "resource_id": c_res.resource_id,
                        "origin": c_res.url,
                        "format": c_res.format,
                        "last_modified": (
                            c_res.last_modified.isoformat() if c_res.last_modified else None
                        ),
                        "sha256": sha,
                    }
                )
            source_meta["componentes_sources"] = comp_records

        resolved_pdd: Path | None = None
        local_uf_input = pdd_csv if pdd_csv is not None else indqual_csv
        if local_uf_input is not None:
            resolved_pdd = local_uf_input
            source_meta["pdd_origin"] = local_uf_input.name
            source_meta["pdd_sha256"] = _sha256_file(local_uf_input)
        elif tarifas_csv is None:
            pdd_resources = fetch_ckan_resources(PDD_PACKAGE_ID, allowed_hosts=allowed_hosts)
            pdd_res = select_pdd_resource(pdd_resources)
            if pdd_res is not None:
                ext = ".parquet" if pdd_res.format == "PARQUET" else ".csv"
                resolved_pdd = tmp_dir / f"pdd{ext}"
                source_meta["pdd_sha256"] = download_file_safe(
                    pdd_res.url,
                    resolved_pdd,
                    allowed_hosts=allowed_hosts,
                )
                source_meta["pdd_origin"] = pdd_res.url
                source_meta["pdd_resource_id"] = pdd_res.resource_id
                source_meta["pdd_format"] = pdd_res.format
                source_meta["pdd_last_modified"] = (
                    pdd_res.last_modified.isoformat() if pdd_res.last_modified else None
                )

        parse_stats = ParseStats()
        tarifas_by_agent: dict[str, list[TarifaRow]] = {}
        agent_meta: dict[str, tuple[str | None, str]] = {}
        for trow in parse_tarifas_file(resolved_tarifas, inspector=inspector, stats=parse_stats):
            key = _agent_key(trow.cnpj, trow.sigla)
            tarifas_by_agent.setdefault(key, []).append(trow)
            if key not in agent_meta:
                agent_meta[key] = (trow.cnpj, trow.sigla)

        comps_by_agent: dict[str, list[ComponenteRow]] = {}
        for comp_path in resolved_componentes:
            for crow in parse_componentes_file(comp_path, inspector=inspector, stats=parse_stats):
                key = _agent_key(crow.cnpj, crow.sigla)
                comps_by_agent.setdefault(key, []).append(crow)

        ufs_by_cnpj: dict[str, set[str]] = {}
        ufs_by_sigla: dict[str, set[str]] = {}
        if resolved_pdd is not None:
            ufs_by_cnpj, ufs_by_sigla = parse_pdd_ufs(
                resolved_pdd, inspector=inspector, stats=parse_stats
            )

        if inspector is not None:
            report_path = output_dir / "schema-report.json"
            report_path.write_text(
                json.dumps(inspector.to_dict(), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

        fio_b_matched: set[str] = set()
        cde_matched: set[str] = set()
        cde_ignored: set[str] = set()
        rounding_applied_count = 0
        component_window_mismatch_count = 0
        dropped_extinct_count = 0
        distribuidoras: list[dict[str, Any]] = []
        for key in sorted(tarifas_by_agent.keys()):
            cnpj, sigla = agent_meta[key]
            compiled, dist_roundings, comp_mismatch = _compile_distribuidora(
                key=key,
                cnpj=cnpj,
                sigla=sigla,
                tarifa_rows=tarifas_by_agent[key],
                comp_rows=comps_by_agent.get(key, ()),
                as_of=resolved_as_of,
                ufs_by_cnpj=ufs_by_cnpj,
                ufs_by_sigla=ufs_by_sigla,
                ponta_by_cnpj=ponta_by_cnpj,
                ponta_by_alias=ponta_by_alias,
                fio_b_matched=fio_b_matched,
                cde_matched=cde_matched,
                cde_ignored=cde_ignored,
            )
            rounding_applied_count += dist_roundings
            if comp_mismatch:
                component_window_mismatch_count += 1
            if compiled is not None:
                distribuidoras.append(compiled)
            else:
                dropped_extinct_count += 1

        source_meta["fio_b_components_matched"] = sorted(fio_b_matched)
        source_meta["cde_components_matched"] = sorted(cde_matched)
        source_meta["cde_components_ignored"] = sorted(cde_ignored)
        source_meta["rounding_applied_count"] = rounding_applied_count
        source_meta["component_window_mismatch_count"] = component_window_mismatch_count
        source_meta["dropped_invalid_value_count"] = parse_stats.dropped_invalid_value_count
        source_meta["dropped_unknown_unit_count"] = parse_stats.dropped_unknown_unit_count
        source_meta["dropped_pii_count"] = parse_stats.dropped_pii_count
        source_meta["dropped_extinct_count"] = dropped_extinct_count
        source_meta["cnpj_leading_zero_recovered_count"] = (
            parse_stats.cnpj_leading_zero_recovered_count
        )
        source_meta["componentes_has_acessante_col"] = parse_stats.componentes_has_acessante_col

        payload: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "dataset": DATASET_NAME,
            "snapshot_tag": snapshot_tag,
            "as_of": resolved_as_of.isoformat(),
            "generated_at": built_at,
            "scale_energy": SCALE_ENERGY,
            "scale_demand": SCALE_DEMAND,
            "sources": source_meta,
            "bandeiras_ref": dict(BANDEIRAS_REF),
            "irrigacao_descontos_art186": IRRIGACAO_DESCONTOS_ART186,
            "resumo_nacional": _compute_resumo_nacional(distribuidoras),
            "distribuidoras": distribuidoras,
        }

        json_bytes_raw = canonical_json_bytes(payload)
        json_sha256 = _sha256_bytes(json_bytes_raw)
        semantic_sha256 = compute_semantic_sha256(payload)

        tmp_gz = tmp_dir / f"{ARCHIVE_FILENAME}.tmp"
        with (
            tmp_gz.open("wb") as raw_gz,
            gzip.GzipFile(
                filename=JSON_FILENAME,
                mode="wb",
                fileobj=raw_gz,
                compresslevel=9,
                mtime=0,
            ) as gz_fh,
        ):
            gz_fh.write(json_bytes_raw)

        archive_bytes = tmp_gz.stat().st_size
        com_ufs = sum(1 for d in distribuidoras if d.get("ufs"))
        com_b1_fio_b = sum(
            1
            for d in distribuidoras
            if isinstance(d.get("b1"), dict) and d["b1"].get("fio_b") is not None
        )
        com_b1_cde = sum(
            1
            for d in distribuidoras
            if isinstance(d.get("b1"), dict) and d["b1"].get("cde") is not None
        )
        print(
            f"[etl-aneel] resumo pré-breaker: total={len(distribuidoras)}, "
            f"archive_bytes={archive_bytes}, com_ufs={com_ufs}, "
            f"com_b1_fio_b={com_b1_fio_b}, com_b1_cde={com_b1_cde}"
        )
        if inspector is not None:
            report_dict = inspector.to_dict()
            report_dict["present_siglas"] = sorted(
                {str(d.get("sigla", "")) for d in distribuidoras if d.get("sigla")}
            )
            report_dict["missing_b1_fio_b"] = [
                {
                    "sigla": d.get("sigla"),
                    "vigencia_ini": d.get("vigencia_ini"),
                    "vigencia_fim": d.get("vigencia_fim"),
                    "prorrogada": d.get("prorrogada"),
                }
                for d in distribuidoras
                if not (isinstance(d.get("b1"), dict) and d["b1"].get("fio_b") is not None)
            ][:50]
            report_dict["counts_diag"] = {
                "dropped_extinct_count": dropped_extinct_count,
                "cnpj_leading_zero_recovered_count": parse_stats.cnpj_leading_zero_recovered_count,
                "dropped_pii_count": parse_stats.dropped_pii_count,
                "component_window_mismatch_count": component_window_mismatch_count,
            }
            (output_dir / "schema-report.json").write_text(
                json.dumps(report_dict, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        validate_circuit_breakers(
            distribuidoras,
            archive_bytes=archive_bytes,
            min_distribuidoras=min_distribuidoras,
            max_archive_bytes=max_archive_bytes,
            max_missing_b1_ratio=max_missing_b1_ratio,
            require_top_concessionarias=require_top_concessionarias,
        )

        archive_path = output_dir / ARCHIVE_FILENAME
        os.replace(tmp_gz, archive_path)
        archive_sha256 = _sha256_file(archive_path)

        counts = {
            "distribuidoras": len(distribuidoras),
            "com_b1_conv": sum(
                1 for d in distribuidoras if isinstance(d.get("b1"), dict) and d["b1"].get("conv")
            ),
            "com_b1_fio_b": sum(
                1
                for d in distribuidoras
                if isinstance(d.get("b1"), dict) and d["b1"].get("fio_b") is not None
            ),
            "com_b1_cde": sum(
                1
                for d in distribuidoras
                if isinstance(d.get("b1"), dict) and d["b1"].get("cde") is not None
            ),
            "com_b2": sum(1 for d in distribuidoras if d.get("b2") is not None),
            "com_a4": sum(1 for d in distribuidoras if d.get("a4") is not None),
            "com_ponta": sum(1 for d in distribuidoras if d.get("ponta") is not None),
            "com_ufs": sum(1 for d in distribuidoras if bool(d.get("ufs"))),
            "prorrogadas": sum(1 for d in distribuidoras if d.get("prorrogada") is True),
        }

        manifest: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "dataset": DATASET_NAME,
            "snapshot_tag": snapshot_tag,
            "as_of": resolved_as_of.isoformat(),
            "generated_at": built_at,
            "built_at_utc": built_at,
            "json_filename": JSON_FILENAME,
            "archive_filename": ARCHIVE_FILENAME,
            "json_bytes": len(json_bytes_raw),
            "archive_bytes": archive_bytes,
            "json_sha256": json_sha256,
            "archive_sha256": archive_sha256,
            "semantic_sha256": semantic_sha256,
            "total_distribuidoras": len(distribuidoras),
            "scale_energy": SCALE_ENERGY,
            "scale_demand": SCALE_DEMAND,
            "license": "ODbL",
            "counts": counts,
            "sources": source_meta,
        }
        manifest_path = output_dir / "manifest.json"
        tmp_manifest = output_dir / ".manifest.json.tmp"
        tmp_manifest.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp_manifest, manifest_path)
        return manifest


def _parse_as_of(raw: str) -> date:
    parsed = parse_iso_or_br_date(raw)
    if parsed is None:
        raise argparse.ArgumentTypeError(f"Data --as-of inválida (use YYYY-MM-DD): {raw!r}")
    return parsed


def _parse_decimal_arg(raw: str) -> Decimal:
    try:
        dec = Decimal(raw)
    except Exception as exc:
        raise argparse.ArgumentTypeError(f"Decimal inválido: {raw!r}") from exc
    if not dec.is_finite() or dec < Decimal("0"):
        raise argparse.ArgumentTypeError(f"Valor deve ser decimal finito >= 0: {raw!r}")
    return dec


def main(argv: Sequence[str] | None = None) -> int:
    """Ponto de entrada CLI `python -m etl.aneel.build`."""
    parser = argparse.ArgumentParser(
        prog="python -m etl.aneel.build",
        description="Compila tarifas homologadas da ANEEL em `aneel-tarifas.v1.json.gz`.",
    )
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--snapshot-tag",
        default=f"data-aneel-{datetime.now(tz=UTC).strftime('%Y-%m')}",
    )
    parser.add_argument("--as-of", type=_parse_as_of, default=None)
    parser.add_argument(
        "--postos-ponta",
        type=Path,
        default=Path("etl/aneel/postos_ponta.json"),
    )
    parser.add_argument("--tarifas-csv", type=Path, default=None)
    parser.add_argument("--componentes-inputs", type=Path, nargs="+", default=None)
    parser.add_argument("--pdd-csv", type=Path, default=None)
    parser.add_argument("--indqual-csv", type=Path, default=None)
    parser.add_argument("--inspect-schema", action="store_true")
    parser.add_argument("--min-distribuidoras", type=int, default=DEFAULT_MIN_DISTRIBUIDORAS)
    parser.add_argument("--max-archive-bytes", type=int, default=DEFAULT_MAX_ARCHIVE_BYTES)
    parser.add_argument(
        "--max-missing-b1-ratio",
        type=_parse_decimal_arg,
        default=DEFAULT_MAX_MISSING_B1_RATIO,
    )
    parser.add_argument("--skip-top-check", action="store_true")
    args = parser.parse_args(list(argv) if argv is not None else None)

    manifest = build_aneel_snapshot(
        output_dir=args.output_dir,
        snapshot_tag=args.snapshot_tag,
        as_of=args.as_of,
        postos_ponta_path=args.postos_ponta,
        tarifas_csv=args.tarifas_csv,
        componentes_inputs=args.componentes_inputs,
        pdd_csv=args.pdd_csv,
        indqual_csv=args.indqual_csv,
        inspect_schema=args.inspect_schema,
        min_distribuidoras=args.min_distribuidoras,
        max_archive_bytes=args.max_archive_bytes,
        max_missing_b1_ratio=args.max_missing_b1_ratio,
        require_top_concessionarias=not args.skip_top_check,
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
