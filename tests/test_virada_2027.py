"""Testes de Virada 2027 para calendário .ics offline e orientações anti-desinformação."""

from __future__ import annotations

import json
import subprocess
from datetime import date
from decimal import Decimal
from pathlib import Path

from direitos_br.engine import run_abono_salarial
from direitos_br.models import AbonoSalarialInput, HouseholdProfile, PersonProfile
from direitos_br.params import load_params
from direitos_br.rules.bolsa_familia import evaluate_bolsa_familia
from direitos_br.rules.pe_de_meia import evaluate_pe_de_meia

ROOT_DIR = Path(__file__).resolve().parents[1]


def _count_vevents(ics: str) -> int:
    return ics.count("BEGIN:VEVENT\r\n")


def test_direitos_calendar_2027_ics_rfc5545_and_official_dates() -> None:
    report_tools = ROOT_DIR / "web" / "report-tools.js"
    script = (
        f"import({json.dumps(report_tools.as_uri())}).then((m) => {{\n"
        "  const all = m.buildDireitosCalendar2027Ics({ scope: 'all' });\n"
        "  const inss = m.buildDireitosCalendar2027Ics({ scope: 'inss' });\n"
        "  const incapacidade = m.buildDireitosCalendar2027Ics({ scope: 'incapacidade' });\n"
        "  const bf = m.buildDireitosCalendar2027Ics({ scope: 'bolsa-familia' });\n"
        "  const pdm = m.buildDireitosCalendar2027Ics({ scope: 'pe-de-meia' });\n"
        "  const abonoOnly = m.buildDireitosCalendar2027Ics({ scope: 'abono' });\n"
        "  const fallback = m.buildDireitosCalendar2027Ics({ scope: 'invalido' });\n"
        "  console.log(JSON.stringify({\n"
        "    all, inss, incapacidade, bf, pdm, abonoOnly, fallback,\n"
        "  }));\n"
        "});\n"
    )
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(proc.stdout)
    all_ics: str = payload["all"]
    inss_ics: str = payload["inss"]
    incap_ics: str = payload["incapacidade"]
    bf_ics: str = payload["bf"]
    pdm_ics: str = payload["pdm"]
    abono_ics: str = payload["abonoOnly"]
    fallback_ics: str = payload["fallback"]

    assert all_ics.startswith("BEGIN:VCALENDAR\r\n")
    assert all_ics.endswith("END:VCALENDAR\r\n")
    assert _count_vevents(all_ics) == 17
    assert _count_vevents(inss_ics) == 3
    assert _count_vevents(incap_ics) == 3
    assert _count_vevents(bf_ics) == 4
    assert _count_vevents(pdm_ics) == 3
    assert _count_vevents(abono_ics) == 10
    assert fallback_ics == all_ics
    assert "DTSTART;VALUE=DATE:20270125" in all_ics
    assert "DTSTART;VALUE=DATE:20270205" in all_ics
    assert "DTSTART;VALUE=DATE:20270215" in all_ics
    assert "DTSTART;VALUE=DATE:20270816" in all_ics
    assert "DTSTART;VALUE=DATE:20270222" in all_ics
    assert "DTEND;VALUE=DATE:20270302" in all_ics
    assert "R$ 2.874\\,00" in all_ics
    assert "13º salário federal" in all_ics
    assert "DTSTART;VALUE=DATE:20270125" not in abono_ics
    assert "DTSTART;VALUE=DATE:20270205" not in inss_ics
    assert "DTSTART;VALUE=DATE:20270104" in bf_ics
    assert "DTSTART;VALUE=DATE:20270104" not in pdm_ics
    assert "cpf" not in all_ics.lower()
    assert "nis" not in all_ics.lower()

    report_actions = (ROOT_DIR / "web" / "app" / "report-actions.js").read_text(encoding="utf-8")
    assert "#btn-report-calendar-2027" in report_actions
    assert 'new Set(["bolsa-familia", "inss", "abono", "incapacidade"])' in report_actions


def test_virada_2027_abono_bolsa_familia_and_pe_de_meia_parity() -> None:
    ab_res = run_abono_salarial(
        AbonoSalarialInput(
            anos_cadastro_pis_pasep=6,
            meses_trabalhados_ano_base=12,
            dias_trabalhados_ano_base=360,
            remuneracao_media_mensal_ano_base=Decimal("2874.00"),
        ),
        reference_date=date(2027, 1, 15),
    )
    assert ab_res.elegivel is True
    assert ab_res.valor_abono == Decimal("1743.00")
    assert any("05/02/2027" in p for p in ab_res.proximos_passos)

    profile = HouseholdProfile(
        membros=[
            PersonProfile(idade=35, renda_mensal=Decimal("200.00")),
            PersonProfile(
                idade=17,
                renda_mensal=Decimal("0.00"),
                estudante_ensino_medio_publico=True,
                modalidade_ensino_medio="regular",
                ano_ensino_medio=3,
                frequencia_escolar_adequada=True,
                cpf_regular=True,
            ),
        ],
        cadunico_inscrito=True,
    )
    bf_2027 = evaluate_bolsa_familia(profile, load_params(date(2027, 1, 15)))
    bf_2026 = evaluate_bolsa_familia(profile, load_params(date(2026, 1, 15)))
    assert any("13º salário federal" in p for p in bf_2027.proximos_passos)
    assert any("consignado" in p for p in bf_2027.proximos_passos)
    assert any("Acredita no Primeiro Passo" in p for p in bf_2027.proximos_passos)
    assert any("calendário oficial de 2027" in p for p in bf_2027.proximos_passos)
    assert any("13º salário federal" in p for p in bf_2026.proximos_passos)
    assert not any("calendário oficial de 2027" in p for p in bf_2026.proximos_passos)

    pdm_2027 = evaluate_pe_de_meia(profile, load_params(date(2027, 1, 15)))
    pdm_2026 = evaluate_pe_de_meia(profile, load_params(date(2026, 1, 15)))
    assert any("Portaria MEC nº 169/2026" in p for p in pdm_2027.proximos_passos)
    assert not any("Portaria MEC nº 169/2026" in p for p in pdm_2026.proximos_passos)

    engine_js = ROOT_DIR / "web" / "engine.js"
    params_json = ROOT_DIR / "web" / "data" / "params.json"
    js_profile = json.dumps(profile.model_dump(mode="json"))
    script = (
        "import fs from 'node:fs';\n"
        f"import {{ runCheckup }} from {json.dumps(engine_js.as_uri())};\n"
        f"const bundle = JSON.parse(fs.readFileSync({json.dumps(str(params_json))}, 'utf8'));\n"
        f"const profile = {js_profile};\n"
        "const r2026 = runCheckup(bundle, profile, '2026-01-15').programas;\n"
        "const r2027 = runCheckup(bundle, profile, '2027-01-15').programas;\n"
        "const pick = (arr, id) => arr.find((p) => p.programa_id === id).proximos_passos;\n"
        "console.log(JSON.stringify({\n"
        "  bf2026: pick(r2026, 'bolsa_familia'),\n"
        "  bf2027: pick(r2027, 'bolsa_familia'),\n"
        "  pdm2026: pick(r2026, 'pe_de_meia'),\n"
        "  pdm2027: pick(r2027, 'pe_de_meia'),\n"
        "}));\n"
    )
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        check=True,
    )
    js_out = json.loads(proc.stdout)
    assert js_out["bf2026"] == bf_2026.proximos_passos
    assert js_out["bf2027"] == bf_2027.proximos_passos
    assert js_out["pdm2026"] == pdm_2026.proximos_passos
    assert js_out["pdm2027"] == pdm_2027.proximos_passos
