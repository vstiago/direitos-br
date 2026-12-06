"""Testes determinísticos e Zero-PII para ProUni, FIES / FIES Social e Pé-de-Meia Licenciaturas."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from direitos_br.models import (
    EligibilityStatus,
    PeDeMeiaLicenciaturasInput,
    ProuniFiesInput,
)
from direitos_br.params import load_params
from direitos_br.rules.educacao_superior import (
    evaluate_pe_de_meia_licenciaturas,
    evaluate_prouni_fies,
)


def test_prouni_100_e_fies_social_cadunico_2026() -> None:
    params = load_params(date(2026, 10, 15))
    res = evaluate_prouni_fies(
        ProuniFiesInput(
            renda_familiar_bruta_mensal=Decimal("1500.00"),
            numero_membros_familia=3,
            media_enem=Decimal("680.00"),
            nota_redacao=Decimal("760.00"),
            ano_enem=2025,
            perfil_escolar_prouni="escola_publica_integral",
            curso_licenciatura_ou_pedagogia=True,
            cadunico_ativo=True,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )

    assert res.renda_per_capita == Decimal("500.00")
    assert res.prouni_status == EligibilityStatus.ELIGIBLE
    assert res.prouni_bolsa_tipo == "integral_100"
    assert res.prouni_bolsa_percentual == 100
    assert res.fies_status == EligibilityStatus.ELIGIBLE
    assert res.fies_modalidade == "fies_social"
    assert res.fies_financiamento_ate_100 is True
    assert res.fies_dispensa_comprovacao_cpsa is True
    assert res.elegivel_pe_de_meia_licenciaturas_indicativo is True


def test_fies_social_pendente_cadunico_abaixo_1_sm() -> None:
    params = load_params(date(2026, 6, 15))
    res = evaluate_prouni_fies(
        ProuniFiesInput(
            renda_familiar_bruta_mensal=Decimal("1200.00"),
            numero_membros_familia=2,
            media_enem=Decimal("520.00"),
            nota_redacao=Decimal("540.00"),
            ano_enem=2025,
            cadunico_ativo=False,
        ),
        params,
        reference_date=date(2026, 6, 15),
    )

    assert res.renda_per_capita == Decimal("600.00")
    assert res.prouni_status == EligibilityStatus.ELIGIBLE
    assert res.prouni_bolsa_percentual == 100
    assert res.fies_status == EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
    assert res.fies_modalidade == "fies_social"
    assert res.fies_financiamento_ate_100 is True


def test_prouni_parcial_50_combinado_com_fies_regular() -> None:
    params = load_params(date(2026, 10, 15))
    res = evaluate_prouni_fies(
        ProuniFiesInput(
            renda_familiar_bruta_mensal=Decimal("6000.00"),
            numero_membros_familia=2,
            media_enem=Decimal("590.00"),
            nota_redacao=Decimal("600.00"),
            ano_enem=2024,
            perfil_escolar_prouni="particular_bolsa_integral",
        ),
        params,
        reference_date=date(2026, 10, 15),
    )

    assert res.renda_per_capita == Decimal("3000.00")
    assert res.prouni_status == EligibilityStatus.ELIGIBLE
    assert res.prouni_bolsa_tipo == "parcial_50"
    assert res.prouni_bolsa_percentual == 50
    assert res.fies_status == EligibilityStatus.ELIGIBLE
    assert res.fies_modalidade == "fies_regular"
    assert res.pode_combinar_prouni_parcial_com_fies is True


def test_prouni_professor_rede_publica_e_inelegibilidades() -> None:
    params = load_params(date(2026, 10, 15))
    prof = evaluate_prouni_fies(
        ProuniFiesInput(
            renda_familiar_bruta_mensal=Decimal("18000.00"),
            numero_membros_familia=1,
            media_enem=Decimal("500.00"),
            nota_redacao=Decimal("500.00"),
            ano_enem=2025,
            perfil_escolar_prouni="professor_rede_publica",
            curso_licenciatura_ou_pedagogia=True,
            possui_diploma_superior=True,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert prof.prouni_status == EligibilityStatus.ELIGIBLE
    assert prof.prouni_dispensa_renda_professor is True
    assert prof.prouni_bolsa_percentual == 100
    assert prof.fies_status == EligibilityStatus.INELIGIBLE

    treineiro = evaluate_prouni_fies(
        ProuniFiesInput(
            renda_familiar_bruta_mensal=Decimal("1000.00"),
            numero_membros_familia=2,
            media_enem=Decimal("440.00"),
            nota_redacao=Decimal("0.00"),
            ano_enem=2021,
            participou_como_treineiro=True,
            possui_contrato_fies_em_aberto=True,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert treineiro.prouni_status == EligibilityStatus.INELIGIBLE
    assert treineiro.fies_status == EligibilityStatus.INELIGIBLE
    assert len(treineiro.prouni_motivos) >= 4
    assert len(treineiro.fies_motivos) >= 4


def test_pe_de_meia_licenciaturas_calculo_exato_e_restricoes() -> None:
    params = load_params(date(2026, 10, 15))
    ok = evaluate_pe_de_meia_licenciaturas(
        PeDeMeiaLicenciaturasInput(
            media_enem=Decimal("690.50"),
            nota_redacao=Decimal("800.00"),
            forma_ingresso="sisu",
            curso_licenciatura_presencial=True,
            duracao_curso_meses=60,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )

    assert ok.status == EligibilityStatus.ELIGIBLE
    assert ok.elegivel is True
    assert ok.meses_beneficio_considerados == 48
    assert ok.bolsa_mensal_saque_livre == Decimal("700.00")
    assert ok.poupanca_mensal_retida == Decimal("350.00")
    assert ok.total_mensal == Decimal("1050.00")
    assert ok.total_saque_livre_curso == Decimal("33600.00")
    assert ok.total_poupanca_acumulada_curso == Decimal("16800.00")
    assert ok.total_acumulado_curso == Decimal("50400.00")
    assert ok.prazo_ingresso_rede_publica_anos == 5

    ead = evaluate_pe_de_meia_licenciaturas(
        PeDeMeiaLicenciaturasInput(
            media_enem=Decimal("640.00"),
            nota_redacao=Decimal("600.00"),
            forma_ingresso="outro",
            curso_licenciatura_presencial=False,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert ead.status == EligibilityStatus.INELIGIBLE
    assert ead.elegivel is False
    assert ead.total_acumulado_curso == Decimal("0.00")
    assert len(ead.motivos_inelegibilidade) == 3


def test_educacao_superior_rejeita_pii() -> None:
    with pytest.raises(ValidationError):
        ProuniFiesInput.model_validate(
            {
                "renda_familiar_bruta_mensal": "2000.00",
                "numero_membros_familia": 2,
                "media_enem": "600.00",
                "cpf": "12345678900",
            }
        )
    with pytest.raises(ValidationError):
        PeDeMeiaLicenciaturasInput.model_validate(
            {
                "media_enem": "680.00",
                "email": "estudante@example.com",
            }
        )
