"""Testes das tabelas normativas versionadas por data e precisão Decimal."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from direitos_br.params import list_parameter_versions, load_params


def test_list_parameter_versions_sorted() -> None:
    versions = list_parameter_versions()
    assert [v.version for v in versions] == ["2026-01", "2026-10", "2027-01"]
    assert versions[0].effective_from == date(2026, 1, 1)
    assert versions[0].provisional is False
    assert versions[1].effective_from == date(2026, 10, 1)
    assert versions[1].provisional is False
    assert versions[2].effective_from == date(2027, 1, 1)
    assert versions[2].provisional is True


def test_load_params_date_routing() -> None:
    pre_oct = load_params(date(2026, 6, 15))
    assert pre_oct.meta.version == "2026-01"
    assert pre_oct.meta.provisional is False
    assert pre_oct.bolsa_familia.brc_por_pessoa == Decimal("142.00")
    assert pre_oct.bolsa_familia.piso_familiar == Decimal("600.00")
    assert pre_oct.bolsa_familia.bpi_menor_7_anos == Decimal("150.00")
    assert pre_oct.bolsa_familia.bvf_7_a_17_gestante_nutriz == Decimal("50.00")

    oct_exact = load_params(date(2026, 10, 1))
    assert oct_exact.meta.version == "2026-10"
    assert oct_exact.meta.provisional is False
    assert oct_exact.bolsa_familia.brc_por_pessoa == Decimal("164.00")
    assert oct_exact.bolsa_familia.piso_familiar == Decimal("691.00")
    assert oct_exact.bolsa_familia.bpi_menor_7_anos == Decimal("173.00")
    assert oct_exact.bolsa_familia.bvf_7_a_17_gestante_nutriz == Decimal("58.00")

    dec_2026 = load_params(date(2026, 12, 5))
    assert dec_2026.meta.version == "2026-10"
    assert dec_2026.meta.provisional is False

    jan_2027 = load_params(date(2027, 1, 1))
    assert jan_2027.meta.version == "2027-01"
    assert jan_2027.meta.provisional is True
    assert jan_2027.salario_minimo.valor == Decimal("1743.00")
    assert jan_2027.abono_salarial.limite_remuneracao_mensal == Decimal("2874.00")
    assert jan_2027.simples_nacional.anexo_3_faixa_6_aliquota == Decimal("0.329")
    assert jan_2027.simples_nacional.anexo_5_faixa_6_aliquota == Decimal("0.304")
    assert jan_2027.inss_aposentadoria.pontos_mulher == 94
    assert jan_2027.inss_aposentadoria.pontos_homem == 104


def test_minimum_wage_2026_exact_decimals() -> None:
    params = load_params(date(2026, 10, 1))
    sm = params.salario_minimo
    assert sm.valor == Decimal("1621.00")
    assert sm.um_quarto == Decimal("405.25")
    assert sm.meio == Decimal("810.50")
    assert sm.dois == Decimal("3242.00")
    assert sm.tres == Decimal("4863.00")
    assert params.inss_aposentadoria.teto == Decimal("8475.55")
    assert params.seguro_desemprego.teto == Decimal("2518.65")
    assert params.abono_salarial.limite_remuneracao_mensal == Decimal("2766.00")


def test_load_params_before_earliest_date_raises() -> None:
    with pytest.raises(ValueError, match="anterior à primeira tabela"):
        load_params(date(2025, 12, 31))


def test_reforma_casa_brasil_and_fgts_params_versioning() -> None:
    jan = load_params(date(2026, 1, 15))
    out = load_params(date(2026, 10, 15))
    prov = load_params(date(2027, 1, 15))

    assert jan.reforma_casa_brasil.faixa_unica is False
    assert jan.reforma_casa_brasil.renda_maxima_mensal == Decimal("9600.00")
    assert jan.reforma_casa_brasil.taxa_mensal_faixa_1_pct == Decimal("1.17")
    assert jan.reforma_casa_brasil.taxa_mensal_faixa_2_pct == Decimal("1.95")
    assert jan.reforma_casa_brasil.valor_credito_max == Decimal("30000.00")

    assert out.reforma_casa_brasil.faixa_unica is True
    assert out.reforma_casa_brasil.renda_maxima_mensal == Decimal("13000.00")
    assert out.reforma_casa_brasil.taxa_mensal_faixa_1_pct == Decimal("0.99")
    assert out.reforma_casa_brasil.valor_credito_max == Decimal("50000.00")
    assert out.reforma_casa_brasil.prazo_max_meses == 72
    assert prov.reforma_casa_brasil.faixa_unica is True

    assert len(out.fgts_saque_aniversario.faixas) == 7
    assert out.fgts_saque_aniversario.carencia_retorno_mes_efetivacao == 25
    assert out.fgts_saque_aniversario.antecipacao_max_parcelas == 5
    assert out.fgts_saque_aniversario.antecipacao_max_parcelas_pos_transicao == 3


def test_wave4_pcd_cnh_social_and_seguro_defeso_params_versioning() -> None:
    jan = load_params(date(2026, 1, 15))
    out = load_params(date(2026, 10, 15))
    prov = load_params(date(2027, 1, 15))

    assert out.passe_livre_pcd.renda_per_capita_max_sm == Decimal("1.00")
    assert out.passe_livre_pcd.max_acompanhantes_cadastrados == 5
    assert out.passe_livre_pcd.prazo_analise_dias == 15

    assert jan.isencao_veiculo_pcd.regime_federal == "ipi_lei_8989"
    assert out.isencao_veiculo_pcd.regime_federal == "ipi_lei_8989"
    assert out.isencao_veiculo_pcd.limite_parcela_beneficio_federal == Decimal("200000.00")
    assert out.isencao_veiculo_pcd.exige_adaptacao_veicular is False
    assert out.isencao_veiculo_pcd.inclui_deficiencia_leve_e_tea_nivel_1 is True

    assert prov.isencao_veiculo_pcd.regime_federal == "reforma_tributaria_lc214"
    assert prov.isencao_veiculo_pcd.limite_parcela_beneficio_federal == Decimal("100000.00")
    assert prov.isencao_veiculo_pcd.teto_imposto_seletivo == Decimal("200000.00")

    assert out.cnh_social.idade_minima_anos == 18
    assert out.cnh_social.exige_toxicologico_primeira_cnh_ab is True
    assert out.cnh_social.execucao_estadual_depende_edital_detran is True

    assert out.seguro_defeso.valor_parcela_sm == Decimal("1.00")
    assert out.seguro_defeso.max_parcelas_anuais == 5
    assert "MTE" in out.seguro_defeso.orgao_gestor


def test_normativa_parity_with_ecobr_core() -> None:
    from ecobr_core.normativa import load_federal_normativa

    for version, ref_date in (
        ("2026-01", date(2026, 1, 15)),
        ("2026-10", date(2026, 10, 15)),
        ("2027-01", date(2027, 1, 15)),
    ):
        local = load_params(ref_date)
        core = load_federal_normativa(version)

        assert local.salario_minimo.valor == core.salario_minimo.valor, version
        assert local.inss_contribuicao.faixa_1_limite == core.inss.piso, version
        assert local.inss_contribuicao.faixa_4_limite == core.inss.teto, version

        assert local.irrf.faixa_1_limite == core.irpf.faixas_mensais[0].limite, version
        assert local.irrf.faixa_2_limite == core.irpf.faixas_mensais[1].limite, version
        assert local.irrf.faixa_3_limite == core.irpf.faixas_mensais[2].limite, version
        assert local.irrf.faixa_4_limite == core.irpf.faixas_mensais[3].limite, version
        assert local.irrf.deducao_por_dependente == core.irpf.deducao_mensal_dependente, version
        assert local.irrf.desconto_simplificado_mensal == core.irpf.desconto_simplificado_mensal, (
            version
        )

        bf_local = local.bolsa_familia
        bf_core = core.cadunico_bolsa_familia
        assert bf_local.limite_entrada_per_capita == bf_core.limite_entrada_per_capita, version
        assert bf_local.brc_por_pessoa == bf_core.brc_por_pessoa, version
        assert bf_local.piso_familiar == bf_core.piso_familiar, version
        assert bf_local.bpi_menor_7_anos == bf_core.bpi_menor_7_anos, version
        assert bf_local.bvf_7_a_17_gestante_nutriz == bf_core.bvf_7_a_17_gestante_nutriz, version
