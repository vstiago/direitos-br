"""Orquestradores públicos do domínio `financeiro`."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from direitos_br.domains.financeiro.models import (
    ConsultarInstituicaoBcbRdrInput,
    ConsultarInstituicaoBcbRdrResult,
    JurosBancariosInput,
    JurosBancariosResult,
    NegativacaoInput,
    NegativacaoResult,
    PixMedBancoInput,
    PixMedBancoResult,
    RotativoConsignadoInput,
    RotativoConsignadoResult,
    SuperendividamentoInput,
    SuperendividamentoResult,
)
from direitos_br.domains.financeiro.params import load_financeiro_params
from direitos_br.domains.financeiro.rules import (
    evaluate_consultar_instituicao_bcb_rdr,
    evaluate_juros_bancarios,
    evaluate_negativacao_spc_serasa,
    evaluate_pix_med_banco,
    evaluate_rotativo_consignado,
    evaluate_superendividamento,
)
from direitos_br.params import load_params


def run_pix_med_banco(
    profile: PixMedBancoInput,
    reference_date: date | None = None,
) -> PixMedBancoResult:
    """Executa a avaliação determinística de Pix MED 2.0, fraude bancária e pacote essencial."""
    f_params = load_financeiro_params(reference_date)
    sm = load_params(reference_date).salario_minimo.valor
    return evaluate_pix_med_banco(profile, f_params, salario_minimo=sm)


def run_rotativo_consignado(
    profile: RotativoConsignadoInput,
    reference_date: date | None = None,
) -> RotativoConsignadoResult:
    """Executa a avaliação determinística de teto 100% do rotativo e margem consignável."""
    f_params = load_financeiro_params(reference_date)
    sm = load_params(reference_date).salario_minimo.valor
    return evaluate_rotativo_consignado(profile, f_params, salario_minimo=sm)


def run_superendividamento(
    profile: SuperendividamentoInput,
    reference_date: date | None = None,
) -> SuperendividamentoResult:
    """Executa a avaliação determinística da Lei nº 14.181/2021 (Superendividamento)."""
    f_params = load_financeiro_params(reference_date)
    sm = load_params(reference_date).salario_minimo.valor
    return evaluate_superendividamento(profile, f_params, salario_minimo=sm)


def run_negativacao_spc_serasa(
    profile: NegativacaoInput,
    reference_date: date | None = None,
) -> NegativacaoResult:
    """Executa a avaliação determinística de negativação e prescrição em cadastros."""
    f_params = load_financeiro_params(reference_date)
    sm = load_params(reference_date).salario_minimo.valor
    return evaluate_negativacao_spc_serasa(profile, f_params, salario_minimo=sm)


def run_juros_bancarios(
    profile: JurosBancariosInput,
    reference_date: date | None = None,
    *,
    data_dir: Path | None = None,
) -> JurosBancariosResult:
    """Audita taxa de juros PF contra a média BCB SGS na data da contratação (Tema 27 STJ)."""
    f_params = load_financeiro_params(reference_date)
    sm = load_params(reference_date).salario_minimo.valor
    return evaluate_juros_bancarios(profile, f_params, salario_minimo=sm, data_dir=data_dir)


def run_consultar_instituicao_bcb_rdr(
    profile: ConsultarInstituicaoBcbRdrInput,
    *,
    data_dir: Path | None = None,
) -> ConsultarInstituicaoBcbRdrResult:
    """Consulta indicadores públicos offline do BCB RDR por nome, apelido ou CNPJ8."""
    return evaluate_consultar_instituicao_bcb_rdr(profile, data_dir=data_dir)


__all__ = [
    "run_consultar_instituicao_bcb_rdr",
    "run_juros_bancarios",
    "run_negativacao_spc_serasa",
    "run_pix_med_banco",
    "run_rotativo_consignado",
    "run_superendividamento",
]
