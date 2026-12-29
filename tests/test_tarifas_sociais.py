"""Testes regulatórios e de paridade Python x JS para TSEE / Desconto Social (#88)."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from direitos_br.models import EligibilityStatus, HouseholdProfile, PersonProfile
from direitos_br.params import load_params
from direitos_br.rules.tarifas_sociais import evaluate_tarifa_social_energia

ROOT_DIR = Path(__file__).resolve().parents[1]
FAMILIA_JS = ROOT_DIR / "web" / "engines" / "familia_social.js"
PARAMS_JSON = ROOT_DIR / "web" / "data" / "params.json"


def _run_tsee_js(
    profile: HouseholdProfile,
    ref_date_str: str,
    *,
    tarifa_b1_kwh: Decimal | None = None,
    cde_kwh: Decimal | None = None,
) -> dict[str, Any]:
    node_bin = shutil.which("node")
    assert node_bin is not None, "Node.js precisa estar instalado para validar familia_social.js"
    opts: dict[str, str | None] = {
        "tarifa_b1_kwh": str(tarifa_b1_kwh) if tarifa_b1_kwh is not None else None,
        "cde_kwh": str(cde_kwh) if cde_kwh is not None else None,
    }
    harness = (
        f"import fs from 'node:fs';\n"
        f"import {{ evaluateTarifaSocialEnergia }} from {FAMILIA_JS.as_uri()!r};\n"
        f"const bundle = JSON.parse(fs.readFileSync({str(PARAMS_JSON)!r}, 'utf8'));\n"
        "const payload = JSON.parse(fs.readFileSync(0, 'utf8'));\n"
        "const out = evaluateTarifaSocialEnergia("
        "bundle, payload.profile, payload.date, payload.opts);\n"
        "process.stdout.write(JSON.stringify(out));\n"
    )
    proc = subprocess.run(
        [node_bin, "--input-type=module", "-e", harness],
        input=json.dumps(
            {
                "profile": profile.model_dump(mode="json"),
                "date": ref_date_str,
                "opts": opts,
            }
        ),
        text=True,
        capture_output=True,
        check=True,
    )
    result: dict[str, Any] = json.loads(proc.stdout)
    return result


def test_tsee_lei15235_ren1147_icms_and_optional_rates() -> None:
    params = load_params(date(2026, 6, 15))

    # Faixa 1 com tarifa_b1_kwh -> limita em 80 kWh
    f1 = HouseholdProfile(
        membros=[PersonProfile(idade=30, renda_mensal=Decimal("600.00"))],
        indigena_ou_quilombola=True,
        consumo_energia_kwh_mes=100,
    )
    res_f1 = evaluate_tarifa_social_energia(f1, params, tarifa_b1_kwh=Decimal("0.75"))
    assert res_f1.status == EligibilityStatus.ELIGIBLE
    assert res_f1.valor_mensal_estimado == Decimal("60.00")
    assert res_f1.valor_anual_estimado == Decimal("720.00")
    joined = " ".join(res_f1.proximos_passos)
    assert "REN ANEEL nº 1.147/2025" in joined
    assert "ICMS" in joined and "COSIP" in joined

    # Indígena entre 1/2 SM e 1 SM cai para Faixa 2 (Desconto Social CDE até 120 kWh)
    f2 = HouseholdProfile(
        membros=[PersonProfile(idade=35, renda_mensal=Decimal("1200.00"))],
        indigena_ou_quilombola=True,
        consumo_energia_kwh_mes=150,
    )
    res_f2 = evaluate_tarifa_social_energia(f2, params, cde_kwh=Decimal("0.10"))
    assert res_f2.status == EligibilityStatus.ELIGIBLE
    assert res_f2.detalhes["faixa"] == "faixa_2_desconto_social_120kwh"
    assert res_f2.valor_mensal_estimado == Decimal("12.00")
    assert res_f2.valor_anual_estimado == Decimal("144.00")

    with pytest.raises(ValueError, match="negativa"):
        evaluate_tarifa_social_energia(f1, params, tarifa_b1_kwh=Decimal("-0.01"))
    with pytest.raises(ValueError, match="negativa"):
        evaluate_tarifa_social_energia(f2, params, cde_kwh=Decimal("-0.01"))


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2026-11-01", "2027-01-15"])
def test_tsee_python_js_parity(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    params = load_params(ref_date)

    cases: list[tuple[HouseholdProfile, Decimal | None, Decimal | None]] = [
        (
            HouseholdProfile(
                membros=[PersonProfile(idade=30, renda_mensal=Decimal("700.00"))],
                indigena_ou_quilombola=True,
                consumo_energia_kwh_mes=65,
            ),
            Decimal("0.68421"),
            None,
        ),
        (
            HouseholdProfile(
                membros=[PersonProfile(idade=40, renda_mensal=Decimal("1400.00"))],
                indigena_ou_quilombola=True,
                consumo_energia_kwh_mes=110,
            ),
            None,
            Decimal("0.09123"),
        ),
        (
            HouseholdProfile(
                membros=[PersonProfile(idade=40, renda_mensal=Decimal("2000.00"))],
                indigena_ou_quilombola=True,
            ),
            None,
            None,
        ),
        (
            HouseholdProfile(
                membros=[PersonProfile(idade=68, recebe_bpc=True)],
                indigena_ou_quilombola=True,
            ),
            Decimal("0.80"),
            None,
        ),
    ]
    for profile, tarifa_b1, cde in cases:
        py_res = evaluate_tarifa_social_energia(
            profile,
            params,
            tarifa_b1_kwh=tarifa_b1,
            cde_kwh=cde,
        ).model_dump(mode="json")
        js_res = _run_tsee_js(profile, ref_date_str, tarifa_b1_kwh=tarifa_b1, cde_kwh=cde)
        assert js_res == py_res


def test_tsee_nan_consumo_zero_scientific_and_no_cadunico_wording() -> None:
    params = load_params(date(2026, 6, 15))
    f_no_cad = HouseholdProfile(
        membros=[PersonProfile(idade=30, renda_mensal=Decimal("600.00"))],
        indigena_ou_quilombola=True,
        cadunico_inscrito=False,
        consumo_energia_kwh_mes=0,
    )
    res_zero = evaluate_tarifa_social_energia(f_no_cad, params, tarifa_b1_kwh=Decimal("0.75"))
    assert res_zero.status == EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
    assert res_zero.valor_mensal_estimado == Decimal("0.00")
    assert "exige inscrição no CadÚnico" in res_zero.resumo

    f_none_cons = HouseholdProfile(
        membros=[PersonProfile(idade=30, renda_mensal=Decimal("600.00"))],
        consumo_energia_kwh_mes=None,
    )
    res_none = evaluate_tarifa_social_energia(f_none_cons, params, tarifa_b1_kwh=Decimal("1E-7"))
    assert res_none.valor_mensal_estimado == Decimal("0.00")
    assert _run_tsee_js(f_none_cons, "2026-06-15", tarifa_b1_kwh=Decimal("1E-7")) == (
        res_none.model_dump(mode="json")
    )
    assert _run_tsee_js(f_none_cons, "2026-06-15", tarifa_b1_kwh=Decimal("0E-7")) == (
        evaluate_tarifa_social_energia(
            f_none_cons, params, tarifa_b1_kwh=Decimal("0E-7")
        ).model_dump(mode="json")
    )

    with pytest.raises(ValueError, match="finita"):
        evaluate_tarifa_social_energia(f_none_cons, params, tarifa_b1_kwh=Decimal("NaN"))
    with pytest.raises(ValueError, match="finita"):
        evaluate_tarifa_social_energia(f_none_cons, params, cde_kwh=Decimal("Infinity"))
