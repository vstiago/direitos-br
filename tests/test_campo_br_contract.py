"""Contrato de consumo `direitos-br` -> `campo-br` sobre `_site/data/aneel/*`."""

from __future__ import annotations

import gzip
import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
WEB_ANEEL_DIR = REPO_ROOT / "web" / "data" / "aneel"


def test_campo_br_contract_site_build_and_schema(tmp_path: Path) -> None:
    site_dir = tmp_path / "_site"
    subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "build_web_pages.py"),
            "--output-dir",
            str(site_dir),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    site_aneel = site_dir / "data" / "aneel"
    for fname in ("manifest.json", "aneel-tarifas.v1.json.gz"):
        src = WEB_ANEEL_DIR / fname
        dst = site_aneel / fname
        assert dst.is_file(), f"Arquivo ausente em _site: {dst}"
        assert dst.read_bytes() == src.read_bytes(), f"Divergência byte-a-byte em {fname}"

    manifest = json.loads((site_aneel / "manifest.json").read_text(encoding="utf-8"))
    gz_bytes = (site_aneel / manifest["archive_filename"]).read_bytes()
    assert len(gz_bytes) == manifest["archive_bytes"]
    assert hashlib.sha256(gz_bytes).hexdigest() == manifest["archive_sha256"]

    raw_json = gzip.decompress(gz_bytes)
    assert len(raw_json) == manifest["json_bytes"]
    assert hashlib.sha256(raw_json).hexdigest() == manifest["json_sha256"]

    payload = json.loads(raw_json.decode("utf-8"))
    assert payload["schema_version"] == 1
    assert payload["dataset"] == "aneel-tarifas"
    assert payload["scale_energy"] == 100_000
    assert payload["scale_demand"] == 100

    # Irrigação art. 186 / Portaria MME 137/2026 (90/80/70 grupo A vs 73/67/60 grupo B)
    regioes = payload["irrigacao_descontos_art186"]["regioes"]
    assert regioes["ne_mg_seca_jequitinhonha"] == {"grupo_b_pct": 73, "grupo_a_pct": 90}
    assert regioes["n_co_demais_mg"] == {"grupo_b_pct": 67, "grupo_a_pct": 80}
    assert regioes["demais_regioes"] == {"grupo_b_pct": 60, "grupo_a_pct": 70}

    dists = payload["distribuidoras"]
    assert len(dists) == manifest["total_distribuidoras"] >= 90

    # Chaves reais de ponta: `ini` e `fim` (não ponta_ini/ponta_fim)
    ponta_count = 0
    a4_verde_count = 0
    a4_azul_count = 0
    b2_count = 0
    for dist in dists:
        if dist.get("b2") is not None:
            b2_count += 1
        ponta = dist.get("ponta")
        if isinstance(ponta, dict):
            ponta_count += 1
            assert "ini" in ponta and "fim" in ponta
            assert "ponta_ini" not in ponta and "ponta_fim" not in ponta
        a4 = dist.get("a4")
        if isinstance(a4, dict):
            verde = a4.get("verde")
            azul = a4.get("azul")
            if isinstance(verde, dict):
                a4_verde_count += 1
                assert "dem" in verde
                assert isinstance(verde.get("cde"), int) and verde["cde"] > 0
                # Nota M-109: no snapshot live v1, TUSD_FioB em A4 energia (R$/kWh) é 0
                # pois Fio B do Grupo A4 incide sobre demanda (R$/kW); CDE > 0 em energia.
                if verde.get("fio_b") is not None:
                    assert verde["fio_b"] >= 0
            if isinstance(azul, dict):
                a4_azul_count += 1
                assert "dem_p" in azul and "dem_fp" in azul
                if azul.get("fio_b") is not None:
                    assert azul["fio_b"] >= 0

    assert ponta_count >= 1
    assert b2_count >= 1
    assert a4_verde_count >= 1
    assert a4_azul_count >= 1
