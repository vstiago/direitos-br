"""Testes determinísticos para Programas Federais com Execução Estadual/Regional."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from direitos_br import (
    CnhSocialInput,
    EligibilityStatus,
    SeguroDefesoInput,
    run_cnh_social,
    run_seguro_defeso,
)


def _assert_no_duplicate_rs(payload: dict[str, Any]) -> None:
    assert "R$ R$" not in str(payload)


def test_cnh_social_never_overclaims_without_open_detran_edict() -> None:
    pending_uf = run_cnh_social(
        CnhSocialInput(
            idade=21,
            renda_familiar_bruta_mensal=Decimal("1500.00"),
            membros_familia=3,
            cadunico_ativo=True,
            edital_detran_uf_aberto=False,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert pending_uf.elegivel_criterio_federal_base is True
    assert pending_uf.depende_edital_detran_uf is True
    assert pending_uf.edital_detran_uf_aberto is False
    assert pending_uf.status == EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
    assert pending_uf.exame_toxicologico_obrigatorio is True
    assert "Detran" in pending_uf.aviso_execucao_estadual
    _assert_no_duplicate_rs(pending_uf.model_dump(mode="json"))

    opened_uf = run_cnh_social(
        CnhSocialInput(
            idade=26,
            renda_familiar_bruta_mensal=Decimal("4863.00"),
            membros_familia=2,
            modalidade_pretendida="adicao_ou_mudanca_categoria",
            cadunico_ativo=True,
            edital_detran_uf_aberto=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert opened_uf.status == EligibilityStatus.ELIGIBLE
    assert opened_uf.limite_familiar_total_cadunico == Decimal("4863.00")
    assert opened_uf.exame_toxicologico_obrigatorio is False


def test_cnh_social_toxicologico_age_literacy_and_cadunico() -> None:
    bad_tox = run_cnh_social(
        CnhSocialInput(
            idade=22,
            renda_familiar_bruta_mensal=Decimal("800.00"),
            membros_familia=2,
            modalidade_pretendida="primeira_habilitacao_a_b",
            apto_exame_toxicologico=False,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert bad_tox.status == EligibilityStatus.INELIGIBLE
    assert any("toxicológico" in m.lower() for m in bad_tox.motivos_inelegibilidade)

    pending_cad = run_cnh_social(
        CnhSocialInput(
            idade=22,
            renda_familiar_bruta_mensal=Decimal("1000.00"),
            membros_familia=2,
            cadunico_ativo=False,
            edital_detran_uf_aberto=True,
        ),
        reference_date=date(2027, 1, 15),
    )
    assert pending_cad.parameter_version == "2027-01"
    assert pending_cad.status == EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
    assert pending_cad.limite_per_capita_cadunico == Decimal("871.50")

    underage = run_cnh_social(
        CnhSocialInput(idade=17),
        reference_date=date(2026, 10, 15),
    )
    assert underage.status == EligibilityStatus.INELIGIBLE

    illiterate = run_cnh_social(
        CnhSocialInput(idade=25, sabe_ler_e_escrever=False),
        reference_date=date(2026, 10, 15),
    )
    assert illiterate.status == EligibilityStatus.INELIGIBLE


def test_seguro_defeso_mte_5_parcel_cap_and_calendar_caveat() -> None:
    pending_cal = run_seguro_defeso(
        SeguroDefesoInput(
            meses_duracao_defeso_estimada=6,
            calendario_defeso_uf_confirmado=False,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert pending_cal.status == EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
    assert pending_cal.elegivel_criterio_federal_base is True
    assert pending_cal.parcelas_estimadas == 5  # Teto da Lei nº 15.399/2026
    assert pending_cal.valor_parcela_mensal == Decimal("1621.00")
    assert pending_cal.valor_total_estimado == Decimal("8105.00")
    assert "MTE" in pending_cal.orgao_gestor
    assert "piracema" in pending_cal.aviso_calendario_regional.lower()
    _assert_no_duplicate_rs(pending_cal.model_dump(mode="json"))

    ok_2027_pensao = run_seguro_defeso(
        SeguroDefesoInput(
            meses_duracao_defeso_estimada=6,
            calendario_defeso_uf_confirmado=True,
            recebe_outro_beneficio_continuado=True,
            beneficio_cumulavel_pensao_ou_acidente=True,
        ),
        reference_date=date(2027, 1, 15),
    )
    assert ok_2027_pensao.parameter_version == "2027-01"
    assert ok_2027_pensao.status == EligibilityStatus.ELIGIBLE
    assert ok_2027_pensao.valor_parcela_mensal == Decimal("1743.00")
    assert ok_2027_pensao.valor_total_estimado == Decimal("8715.00")


def test_seguro_defeso_cadunico_window_and_disqualifications() -> None:
    pending_cad = run_seguro_defeso(
        SeguroDefesoInput(
            cadunico_ativo=False,
            dias_relativos_ao_inicio_defeso=None,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert pending_cad.status == EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
    assert pending_cad.dentro_janela_requerimento is True

    ineligible = run_seguro_defeso(
        SeguroDefesoInput(
            rgp_ativo_homologado_meses=10,
            meses_comprovacao_venda_ou_gps_12m=4,
            dias_relativos_ao_inicio_defeso=95,
            recebe_outro_beneficio_continuado=True,
            beneficio_cumulavel_pensao_ou_acidente=False,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert ineligible.status == EligibilityStatus.INELIGIBLE
    assert ineligible.parcelas_estimadas == 0
    assert ineligible.valor_total_estimado == Decimal("0.00")
    assert len(ineligible.motivos_inelegibilidade) == 4


def test_programas_regionais_zero_pii_rejection() -> None:
    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        CnhSocialInput.model_validate({"idade": 22, "cpf": "12345678900"})

    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        SeguroDefesoInput.model_validate({"nis": "12345678901"})
