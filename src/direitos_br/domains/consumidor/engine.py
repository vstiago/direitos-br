"""Orquestradores públicos do domínio `consumidor`."""

from __future__ import annotations

from datetime import date

from direitos_br.domains.consumidor.models import (
    AnacVooInput,
    AnacVooResult,
    AnatelTelecomInput,
    AnatelTelecomResult,
    AneelEnergiaInput,
    AneelEnergiaResult,
    AneelTarifaBrancaInput,
    AneelTarifaBrancaResult,
    AnsPlanoSaudeInput,
    AnsPlanoSaudeResult,
    CdcInput,
    CdcResult,
)
from direitos_br.domains.consumidor.params import load_consumidor_params
from direitos_br.domains.consumidor.rules import (
    evaluate_anac_voo,
    evaluate_anatel_telecom,
    evaluate_aneel_energia,
    evaluate_aneel_tarifa_branca,
    evaluate_ans_plano_saude,
    evaluate_cdc,
)
from direitos_br.params import load_params


def run_cdc(
    profile: CdcInput,
    reference_date: date | None = None,
) -> CdcResult:
    """Executa a avaliação determinística do CDC (arts. 18, 20, 26, 39, 42, 49 e 50)."""
    c_params = load_consumidor_params(reference_date)
    sm = load_params(reference_date).salario_minimo.valor
    return evaluate_cdc(profile, c_params, salario_minimo=sm)


def run_anac_voo(
    profile: AnacVooInput,
    reference_date: date | None = None,
) -> AnacVooResult:
    """Executa a avaliação determinística de direitos do passageiro aéreo (ANAC Res. 400)."""
    c_params = load_consumidor_params(reference_date)
    sm = load_params(reference_date).salario_minimo.valor
    return evaluate_anac_voo(profile, c_params, salario_minimo=sm)


def run_aneel_energia(
    profile: AneelEnergiaInput,
    reference_date: date | None = None,
) -> AneelEnergiaResult:
    """Executa a avaliação determinística de energia elétrica (ANEEL REN 1.000/2021)."""
    c_params = load_consumidor_params(reference_date)
    sm = load_params(reference_date).salario_minimo.valor
    return evaluate_aneel_energia(
        profile,
        c_params,
        salario_minimo=sm,
        reference_date=reference_date,
    )


def run_anatel_telecom(
    profile: AnatelTelecomInput,
    reference_date: date | None = None,
) -> AnatelTelecomResult:
    """Executa a avaliação determinística de telecomunicações (Novo RGC Anatel)."""
    c_params = load_consumidor_params(reference_date)
    sm = load_params(reference_date).salario_minimo.valor
    return evaluate_anatel_telecom(profile, c_params, salario_minimo=sm)


def run_ans_plano_saude(
    profile: AnsPlanoSaudeInput,
    reference_date: date | None = None,
) -> AnsPlanoSaudeResult:
    """Executa a avaliação determinística de planos de saúde (ANS RN 566/623 e ADI 7.265)."""
    c_params = load_consumidor_params(reference_date)
    sm = load_params(reference_date).salario_minimo.valor
    return evaluate_ans_plano_saude(profile, c_params, salario_minimo=sm)


def run_aneel_tarifa_branca(
    profile: AneelTarifaBrancaInput,
    reference_date: date | None = None,
) -> AneelTarifaBrancaResult:
    """Executa a simulação conservadora de Tarifa Branca e aviso Tarifa Hora Certa."""
    c_params = load_consumidor_params(reference_date)
    return evaluate_aneel_tarifa_branca(profile, c_params)


__all__ = [
    "run_anac_voo",
    "run_anatel_telecom",
    "run_aneel_energia",
    "run_aneel_tarifa_branca",
    "run_ans_plano_saude",
    "run_cdc",
]
