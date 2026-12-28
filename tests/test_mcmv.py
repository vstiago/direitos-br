"""Testes determinísticos do módulo Minha Casa, Minha Vida (2026/2027)."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal

import pytest
from click.testing import CliRunner
from pydantic import ValidationError

from direitos_br.cli import main as cli_main
from direitos_br.engine import run_mcmv
from direitos_br.models import EligibilityStatus, McmvInput


def test_mcmv_portaria_333_version_switch_urban_and_rural() -> None:
    # Renda de R$ 3.000/mês: Faixa 2 antes da Portaria 333/2026 (2026-01), Faixa 1 após (2026-10)
    perfil_3000 = McmvInput(
        area="urbana",
        regiao="nordeste",
        renda_familiar_bruta_mensal=Decimal("3000.00"),
        valor_imovel=Decimal("200000.00"),
        valor_entrada_e_fgts=Decimal("20000.00"),
    )
    res_pre = run_mcmv(perfil_3000, reference_date=date(2026, 6, 15))
    res_pos = run_mcmv(perfil_3000, reference_date=date(2026, 10, 15))
    res_2027 = run_mcmv(perfil_3000, reference_date=date(2027, 1, 15))

    assert res_pre.versao_parametros == "2026-01"
    assert res_pre.faixa == "faixa_2"
    assert res_pos.versao_parametros == "2026-10"
    assert res_pos.faixa == "faixa_1"
    assert res_2027.versao_parametros == "2027-01"
    assert res_2027.provisional is True
    assert res_2027.faixa == "faixa_1"

    # Renda de R$ 12.500/mês e imóvel R$ 550 mil: inelegível em 2026-01, Faixa 4 em 2026-10
    perfil_f4 = McmvInput(
        area="urbana",
        regiao="sudeste",
        renda_familiar_bruta_mensal=Decimal("12500.00"),
        valor_imovel=Decimal("550000.00"),
        valor_entrada_e_fgts=Decimal("110000.00"),
        prazo_meses=420,
    )
    assert (
        run_mcmv(perfil_f4, reference_date=date(2026, 6, 15)).status == EligibilityStatus.INELIGIBLE
    )
    pos_f4 = run_mcmv(perfil_f4, reference_date=date(2026, 10, 15))
    assert pos_f4.status == EligibilityStatus.ELIGIBLE
    assert pos_f4.faixa == "faixa_4"
    assert pos_f4.taxa_juros_anual_simulacao == Decimal("10.00")
    assert pos_f4.subsidio_maximo_regiao == Decimal("0.00")

    # Rural R$ 48.000/ano: Rural 2 em 2026-01 (teto 40 mil), Rural 1 em 2026-10 (teto 50 mil)
    perfil_rural = McmvInput(
        area="rural",
        regiao="sul",
        renda_familiar_bruta_anual=Decimal("48000.00"),
        valor_imovel=Decimal("180000.00"),
        valor_entrada_e_fgts=Decimal("0.00"),
    )
    assert run_mcmv(perfil_rural, reference_date=date(2026, 6, 15)).faixa == "rural_2"
    assert run_mcmv(perfil_rural, reference_date=date(2026, 10, 15)).faixa == "rural_1"


def test_mcmv_excluded_benefits_and_bf_bpc_exemption() -> None:
    # R$ 3.400 com R$ 700 de Bolsa Família/BPC incluídos -> líquida R$ 2.700 (Faixa 1)
    inp = McmvInput(
        area="urbana",
        regiao="norte",
        renda_familiar_bruta_mensal=Decimal("3400.00"),
        valor_beneficios_excluidos_mensal=Decimal("700.00"),
        possui_bolsa_familia_ou_bpc=True,
        valor_imovel=Decimal("190000.00"),
        valor_entrada_e_fgts=Decimal("0.00"),
    )
    res = run_mcmv(inp, reference_date=date(2026, 10, 15))
    assert res.status == EligibilityStatus.ELIGIBLE
    assert res.faixa == "faixa_1"
    assert res.renda_considerada_mensal == Decimal("2700.00")
    assert res.subsidio_maximo_regiao == Decimal("65000.00")
    assert res.isencao_parcelas_faixa_1_subsidiada is True
    assert res.primeira_parcela_sac == Decimal("0.00")
    assert res.parcela_price == Decimal("0.00")
    assert res.cabe_na_renda_30 is True
    assert any("Lei nº 14.620/2023" in a for a in res.alertas)
    assert any("100% de isenção" in a for a in res.alertas)

    # Na Faixa 2 ou sem primeiro_imovel=True não há isenção de parcelas na Faixa 1
    f2 = McmvInput(
        area="urbana",
        regiao="sudeste",
        renda_familiar_bruta_mensal=Decimal("4000.00"),
        possui_bolsa_familia_ou_bpc=True,
        valor_imovel=Decimal("200000.00"),
        valor_entrada_e_fgts=Decimal("40000.00"),
    )
    res_f2 = run_mcmv(f2, reference_date=date(2026, 10, 15))
    assert res_f2.faixa == "faixa_2"
    assert res_f2.isencao_parcelas_faixa_1_subsidiada is False
    assert res_f2.subsidio_maximo_regiao == Decimal("55000.00")


def test_mcmv_rates_subsidies_installments_and_alerts() -> None:
    # Faixa 2 Nordeste cotista FGTS: taxa 4.75% a 6.50%, ponto médio 5.625%
    inp = McmvInput(
        area="urbana",
        regiao="nordeste",
        renda_familiar_bruta_mensal=Decimal("4500.00"),
        cotista_fgts_36_meses=True,
        valor_imovel=Decimal("240000.00"),
        valor_entrada_e_fgts=Decimal("20000.00"),
        prazo_meses=360,
    )
    res = run_mcmv(inp, reference_date=date(2026, 10, 15))
    assert res.status == EligibilityStatus.ELIGIBLE
    assert res.taxa_juros_anual_min == Decimal("4.75")
    assert res.taxa_juros_anual_max == Decimal("6.50")
    assert res.taxa_juros_anual_simulacao == Decimal("5.625")
    assert res.subsidio_maximo_regiao == Decimal("55000.00")
    assert res.valor_financiado_base == Decimal("220000.00")
    assert res.primeira_parcela_sac is not None
    assert res.parcela_price is not None
    assert res.primeira_parcela_sac > res.parcela_price
    assert res.parcela_maxima_renda_30 == Decimal("1350.00")
    assert res.cabe_na_renda_30 is True
    # 220k > 80% de 240k (192k) e imóvel entre 210k e 275k gera ambos os alertas
    assert any("80% do imóvel" in a for a in res.alertas)
    assert any("porte populacional" in a for a in res.alertas)

    # Parcela acima de 30% da renda em prazo curto (24 meses) deve sinalizar cabe_na_renda_30=False
    curto = inp.model_copy(update={"prazo_meses": 24, "valor_imovel": Decimal("200000.00")})
    res_curto = run_mcmv(curto, reference_date=date(2026, 10, 15))
    assert res_curto.cabe_na_renda_30 is False
    assert any("30% da renda" in a for a in res_curto.alertas)


def test_mcmv_rejects_property_over_cap_second_home_and_pii() -> None:
    over_cap = McmvInput(
        area="urbana",
        regiao="sudeste",
        renda_familiar_bruta_mensal=Decimal("2800.00"),
        valor_imovel=Decimal("320000.00"),
        valor_entrada_e_fgts=Decimal("50000.00"),
    )
    res_over = run_mcmv(over_cap, reference_date=date(2026, 10, 15))
    assert res_over.status == EligibilityStatus.INELIGIBLE
    assert res_over.imovel_dentro_teto is False
    assert res_over.parcela_price is None

    second_home = McmvInput(
        area="urbana",
        regiao="sul",
        renda_familiar_bruta_mensal=Decimal("2800.00"),
        valor_imovel=Decimal("180000.00"),
        primeiro_imovel=False,
    )
    res_second = run_mcmv(second_home, reference_date=date(2026, 10, 15))
    assert res_second.status == EligibilityStatus.INELIGIBLE
    assert res_second.isencao_parcelas_faixa_1_subsidiada is False
    assert any("não possua imóvel" in m for m in res_second.motivos_inelegibilidade)

    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        McmvInput.model_validate({"renda_familiar_bruta_mensal": "2500.00", "cpf": "12345678900"})


def test_mcmv_cli_command_json_and_text() -> None:
    runner = CliRunner()
    res_json = runner.invoke(
        cli_main,
        [
            "mcmv",
            "--regiao",
            "nordeste",
            "--renda",
            "2800",
            "--imovel",
            "200000",
            "--entrada",
            "20000",
            "--cotista",
            "--date",
            "2026-10-15",
            "--json",
        ],
    )
    assert res_json.exit_code == 0, res_json.output
    parsed = json.loads(res_json.output)
    assert parsed["faixa"] == "faixa_1"
    assert parsed["taxa_juros_anual_simulacao"] == "4.00"
    assert parsed["subsidio_maximo_regiao"] == "55000.00"

    res_txt = runner.invoke(
        cli_main,
        ["mcmv", "--bf-bpc", "--imovel", "180000", "--date", "2026-10-15"],
    )
    assert res_txt.exit_code == 0, res_txt.output
    assert "ELIGIBLE" in res_txt.output
    assert "Faixa 1" in res_txt.output
