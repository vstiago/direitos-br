"""Testes determinísticos para Direitos PcD (Passe Livre Digital e Isenção de Veículo)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from direitos_br import (
    EligibilityStatus,
    IsencaoVeiculoPcdInput,
    PasseLivrePcdInput,
    run_isencao_veiculo_pcd,
    run_passe_livre_pcd,
)


def _assert_no_duplicate_rs(payload: dict[str, Any]) -> None:
    serialized = str(payload)
    assert "R$ R$" not in serialized


def test_passe_livre_pcd_eligible_and_2027_sm_scaling() -> None:
    res_2026 = run_passe_livre_pcd(
        PasseLivrePcdInput(
            possui_deficiencia_pcd=True,
            registro_referencia_pcd=True,
            cadunico_ativo=True,
            renda_familiar_bruta_mensal=Decimal("3242.00"),
            membros_familia=2,
            modal_viagem="rodoviario",
        ),
        reference_date=date(2026, 10, 15),
    )
    assert res_2026.parameter_version == "2026-10"
    assert res_2026.status == EligibilityStatus.ELIGIBLE
    assert res_2026.elegivel_beneficio is True
    assert res_2026.renda_per_capita_estimada == Decimal("1621.00")
    assert res_2026.limite_renda_per_capita == Decimal("1621.00")
    assert res_2026.vagas_gratuitas_min_por_veiculo == 2
    assert res_2026.antecedencia_minima_reserva_horas == 3
    assert res_2026.prazo_analise_dias == 15
    assert res_2026.portal_solicitacao == "https://passelivre.antt.gov.br"
    _assert_no_duplicate_rs(res_2026.model_dump(mode="json"))

    # Renda de R$ 1.743,00 para 1 pessoa: inelegível em 2026-10, elegível no scaffold 2027-01
    res_2026_over = run_passe_livre_pcd(
        PasseLivrePcdInput(
            renda_familiar_bruta_mensal=Decimal("1743.00"),
            membros_familia=1,
            cadunico_ativo=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert res_2026_over.status == EligibilityStatus.INELIGIBLE

    res_2027_ok = run_passe_livre_pcd(
        PasseLivrePcdInput(
            renda_familiar_bruta_mensal=Decimal("1743.00"),
            membros_familia=1,
            cadunico_ativo=True,
        ),
        reference_date=date(2027, 1, 15),
    )
    assert res_2027_ok.parameter_version == "2027-01"
    assert res_2027_ok.provisional is True
    assert res_2027_ok.status == EligibilityStatus.ELIGIBLE
    assert res_2027_ok.limite_renda_per_capita == Decimal("1743.00")


def test_passe_livre_pcd_inss_api_companions_and_statuses() -> None:
    # Comprovação via API de renda INSS mesmo sem CadÚnico ativo + acompanhante sem atestado CFM
    pending_cfm = run_passe_livre_pcd(
        PasseLivrePcdInput(
            cadunico_ativo=False,
            consta_api_renda_inss_ate_1sm=True,
            renda_familiar_bruta_mensal=Decimal("1500.00"),
            membros_familia=1,
            precisa_acompanhante=True,
            atestado_acompanhante_medico_cfm=False,
            acompanhantes_cadastrados=6,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert pending_cfm.status == EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
    assert pending_cfm.comprovacao_renda_via_cadunico_ou_inss is True
    assert pending_cfm.acompanhante_direito_habilitado is False
    assert any("5 acompanhantes" in a for a in pending_cfm.alerts)

    pending_cad = run_passe_livre_pcd(
        PasseLivrePcdInput(
            cadunico_ativo=False,
            consta_api_renda_inss_ate_1sm=False,
            renda_familiar_bruta_mensal=Decimal("1200.00"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert pending_cad.status == EligibilityStatus.ELIGIBLE_PENDING_CADUNICO

    pending_reg = run_passe_livre_pcd(
        PasseLivrePcdInput(
            registro_referencia_pcd=False,
            renda_familiar_bruta_mensal=Decimal("1200.00"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert pending_reg.status == EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION

    already = run_passe_livre_pcd(
        PasseLivrePcdInput(
            ja_possui_passe_livre_ativo=True,
            modal_viagem="ferroviario",
            renda_familiar_bruta_mensal=Decimal("1200.00"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert already.status == EligibilityStatus.ALREADY_RECEIVING

    non_pcd = run_passe_livre_pcd(
        PasseLivrePcdInput(possui_deficiencia_pcd=False),
        reference_date=date(2026, 10, 15),
    )
    assert non_pcd.status == EligibilityStatus.INELIGIBLE


def test_isencao_veiculo_pcd_2026_vs_2027_transition_and_uf_separation() -> None:
    inp = IsencaoVeiculoPcdInput(
        tipo_deficiencia="fisica",
        preco_publico_veiculo=Decimal("140000.00"),
        financiamento_bancario=True,
        potencia_cv=116,
    )
    res_2026 = run_isencao_veiculo_pcd(inp, reference_date=date(2026, 10, 15))
    assert res_2026.regime_federal == "ipi_lei_8989"
    assert res_2026.status == EligibilityStatus.ELIGIBLE
    assert res_2026.parcela_base_beneficio_federal_isenta == Decimal("140000.00")
    assert res_2026.parcela_excedente_tributada_cbs_ibs == Decimal("0.00")
    assert res_2026.elegivel_isencao_imposto_seletivo is False
    assert res_2026.elegivel_isencao_iof is True
    assert res_2026.icms_referencia_enquadramento == "fora_do_teto_nacional"
    assert "depende" in res_2026.aviso_estadual_icms_ipva.lower() or (
        "dependem da legislação" in res_2026.aviso_estadual_icms_ipva.lower()
    )
    _assert_no_duplicate_rs(res_2026.model_dump(mode="json"))

    res_2027 = run_isencao_veiculo_pcd(inp, reference_date=date(2027, 1, 15))
    assert res_2027.regime_federal == "reforma_tributaria_lc214"
    assert res_2027.provisional is True
    assert res_2027.limite_parcela_beneficio_federal == Decimal("100000.00")
    assert res_2027.parcela_base_beneficio_federal_isenta == Decimal("100000.00")
    assert res_2027.parcela_excedente_tributada_cbs_ibs == Decimal("40000.00")
    assert res_2027.elegivel_isencao_imposto_seletivo is True
    assert res_2027.elegivel_isencao_iof is True
    _assert_no_duplicate_rs(res_2027.model_dump(mode="json"))


def test_isencao_veiculo_pcd_adaptation_adis_carencia_iof_and_icms_refs() -> None:
    # Desconto do custo de adaptação no teto de R$ 200k + TEA nível 1 (STF ADIs 7779/7790)
    res_adapt = run_isencao_veiculo_pcd(
        IsencaoVeiculoPcdInput(
            tipo_deficiencia="tea",
            grau_leve_ou_tea_nivel_1=True,
            preco_publico_veiculo=Decimal("215000.00"),
            custo_adaptacao_veicular=Decimal("20000.00"),
            financiamento_bancario=True,
            potencia_cv=110,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert res_adapt.status == EligibilityStatus.ELIGIBLE
    assert res_adapt.preco_veiculo_considerado == Decimal("195000.00")
    assert res_adapt.elegivel_isencao_iof is False  # IOF exclusivo para deficiência física
    assert any("7.779" in a for a in res_adapt.alerts)
    assert any("adaptação veicular" in a.lower() for a in res_adapt.alerts)

    # Carência de 3 anos bloqueada vs. exceção por perda total/furto
    blocked = run_isencao_veiculo_pcd(
        IsencaoVeiculoPcdInput(
            preco_publico_veiculo=Decimal("95000.00"),
            meses_desde_ultima_aquisicao_com_isencao=24,
            teve_perda_total_ou_furto_veiculo_anterior=False,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert blocked.status == EligibilityStatus.INELIGIBLE
    assert blocked.icms_referencia_enquadramento == "isencao_parcial_ate_70k"

    exc = run_isencao_veiculo_pcd(
        IsencaoVeiculoPcdInput(
            tipo_deficiencia="visual_monocular",
            preco_publico_veiculo=Decimal("69000.00"),
            meses_desde_ultima_aquisicao_com_isencao=24,
            teve_perda_total_ou_furto_veiculo_anterior=True,
            possui_laudo_medico_pcd=False,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert exc.status == EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
    assert exc.icms_referencia_enquadramento == "isencao_total_ate_70k"
    assert "visual_monocular" in exc.aviso_estadual_icms_ipva

    # IOF bloqueado por potência > 127 cv ou uso prévio na vida
    high_cv = run_isencao_veiculo_pcd(
        IsencaoVeiculoPcdInput(
            preco_publico_veiculo=Decimal("150000.00"),
            financiamento_bancario=True,
            potencia_cv=150,
            tipo_deficiencia="auditiva",
        ),
        reference_date=date(2026, 10, 15),
    )
    assert high_cv.elegivel_isencao_iof is False
    assert "auditiva" in high_cv.aviso_estadual_icms_ipva

    used_iof = run_isencao_veiculo_pcd(
        IsencaoVeiculoPcdInput(
            preco_publico_veiculo=Decimal("150000.00"),
            financiamento_bancario=True,
            potencia_cv=110,
            ja_utilizou_isencao_iof=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert used_iof.elegivel_isencao_iof is False
    assert any("1 vez na vida" in a for a in used_iof.alerts)


def test_direitos_pcd_zero_pii_rejection() -> None:
    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        PasseLivrePcdInput.model_validate({"cpf": "12345678900"})

    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        IsencaoVeiculoPcdInput.model_validate({"preco_publico_veiculo": "120000.00", "nome": "Ana"})
