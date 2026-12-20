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

ROOT_DIR = Path(__file__).resolve().parents[1]


def test_direitos_calendar_2027_ics_rfc5545_and_official_dates() -> None:
    report_tools = ROOT_DIR / "web" / "report-tools.js"
    script = (
        f"import({json.dumps(report_tools.as_uri())}).then((m) => {{\n"
        "  const all = m.buildDireitosCalendar2027Ics({ scope: 'all' });\n"
        "  const abonoOnly = m.buildDireitosCalendar2027Ics({ scope: 'abono' });\n"
        "  console.log(JSON.stringify({ all, abonoOnly }));\n"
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
    abono_ics: str = payload["abonoOnly"]

    assert all_ics.startswith("BEGIN:VCALENDAR\r\n")
    assert all_ics.endswith("END:VCALENDAR\r\n")
    assert "DTSTART;VALUE=DATE:20270125" in all_ics
    assert "DTSTART;VALUE=DATE:20270205" in all_ics
    assert "DTSTART;VALUE=DATE:20270215" in all_ics
    assert "DTSTART;VALUE=DATE:20270816" in all_ics
    assert "DTSTART;VALUE=DATE:20270222" in all_ics
    assert "DTEND;VALUE=DATE:20270302" in all_ics
    assert "R$ 2.874\\,00" in all_ics
    assert "13º salário federal" in all_ics
    assert "DTSTART;VALUE=DATE:20270125" not in abono_ics
    assert "cpf" not in all_ics.lower()
    assert "nis" not in all_ics.lower()


def test_virada_2027_abono_and_bolsa_familia_guidance() -> None:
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

    bf_res = evaluate_bolsa_familia(
        HouseholdProfile(
            membros=[PersonProfile(idade=30, renda_mensal=Decimal("200.00"))],
            cadunico_inscrito=True,
        ),
        load_params(date(2027, 1, 15)),
    )
    assert any("13º salário federal" in p for p in bf_res.proximos_passos)
    assert any("consignado" in p for p in bf_res.proximos_passos)
    assert any("Acredita no Primeiro Passo" in p for p in bf_res.proximos_passos)
