"""Testes determinísticos e Zero-PII para o Programa Move Brasil (MDIC / BNDES)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from direitos_br.models import EligibilityStatus, MoveBrasilInput
from direitos_br.params import load_params
from direitos_br.rules.move_brasil import AVISO_ANALISE_BANCARIA, evaluate_move_brasil


def test_move_brasil_aplicativos_date_versioning_and_gender_rates() -> None:
    pre_out = load_params(date(2026, 6, 15))
    pos_out = load_params(date(2026, 10, 15))
    provisional_2027 = load_params(date(2027, 1, 15))

    perfil_6m_200k = MoveBrasilInput(
        modalidade="aplicativos_taxistas",
        perfil="motorista_aplicativo",
        meses_atividade_mesma_plataforma_ou_empresa=6,
        corridas_ou_entregas_periodo=120,
        valor_veiculo=Decimal("180000.00"),
        mulher_condutora=True,
    )

    res_mp = evaluate_move_brasil(perfil_6m_200k, pre_out, reference_date=date(2026, 6, 15))
    assert res_mp.parameter_version == "2026-01"
    assert res_mp.status == EligibilityStatus.INELIGIBLE
    assert res_mp.elegivel_habilitacao is False
    assert res_mp.teto_financiamento_referencia == Decimal("150000.00")
    assert res_mp.prazo_max_meses == 72
    assert res_mp.taxa_juros_max_aa_pct == Decimal("11.50")
    assert res_mp.taxa_juros_max_am_pct == Decimal("0.91")
    assert res_mp.aviso_analise_bancaria == AVISO_ANALISE_BANCARIA

    res_lei = evaluate_move_brasil(perfil_6m_200k, pos_out, reference_date=date(2026, 10, 15))
    assert res_lei.parameter_version == "2026-10"
    assert res_lei.status == EligibilityStatus.ELIGIBLE
    assert res_lei.elegivel_habilitacao is True
    assert res_lei.teto_financiamento_referencia == Decimal("200000.00")
    assert res_lei.prazo_max_meses == 84
    assert res_lei.garantia_fundo_nome == "PEAC-FGI (BNDES)"
    assert res_lei.garantia_cobertura_op_pct == Decimal("80.00")
    assert res_lei.prazo_resposta_govbr_dias_uteis == 10
    assert any("10.00%" in a or "10%" in a for a in res_lei.alerts)

    res_2027 = evaluate_move_brasil(
        perfil_6m_200k,
        provisional_2027,
        reference_date=date(2027, 1, 15),
    )
    assert res_2027.parameter_version == "2027-01"
    assert res_2027.teto_financiamento_referencia == Decimal("200000.00")
    assert res_2027.prazo_max_meses == 84

    geral_homem = evaluate_move_brasil(
        MoveBrasilInput(
            modalidade="aplicativos_taxistas",
            perfil="motorista_aplicativo",
            meses_atividade_mesma_plataforma_ou_empresa=12,
            corridas_ou_entregas_periodo=100,
            valor_veiculo=Decimal("120000.00"),
            mulher_condutora=False,
        ),
        pos_out,
        reference_date=date(2026, 10, 15),
    )
    assert geral_homem.taxa_juros_max_aa_pct == Decimal("12.60")
    assert geral_homem.taxa_juros_max_am_pct == Decimal("0.99")


def test_move_brasil_entregadores_caminhoes_and_profile_mismatch() -> None:
    params = load_params(date(2026, 10, 15))

    bike_sem_cnh = evaluate_move_brasil(
        MoveBrasilInput(
            modalidade="entregadores_motoapps",
            perfil="entregador_aplicativo",
            meses_atividade_mesma_plataforma_ou_empresa=6,
            corridas_ou_entregas_periodo=100,
            cnh_compativel=False,
            bicicleta_eletrica_ate_1000w=True,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert bike_sem_cnh.status == EligibilityStatus.ELIGIBLE
    assert bike_sem_cnh.elegivel_habilitacao is True
    assert bike_sem_cnh.prazo_max_meses == 48
    assert bike_sem_cnh.garantia_cobertura_op_pct == Decimal("100.00")
    assert any("dispensada CNH" in item for item in bike_sem_cnh.checklist_documentos)

    entregador_clt = evaluate_move_brasil(
        MoveBrasilInput(
            modalidade="entregadores_motoapps",
            perfil="entregador_clt",
            meses_atividade_mesma_plataforma_ou_empresa=6,
            cnh_compativel=True,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert entregador_clt.status == EligibilityStatus.ELIGIBLE

    caminhoneiro = evaluate_move_brasil(
        MoveBrasilInput(
            modalidade="caminhoes_onibus",
            perfil="caminhoneiro_autonomo",
            valor_veiculo=Decimal("900000.00"),
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert caminhoneiro.status == EligibilityStatus.ELIGIBLE
    assert caminhoneiro.teto_financiamento_referencia == Decimal("50000000.00")
    assert caminhoneiro.prazo_max_meses == 120
    assert caminhoneiro.carencia_max_meses == 12
    assert caminhoneiro.taxa_juros_max_aa_pct == Decimal("11.30")
    assert any("RNTRC" in item for item in caminhoneiro.checklist_documentos)

    mismatch = evaluate_move_brasil(
        MoveBrasilInput(
            modalidade="caminhoes_onibus",
            perfil="taxista",
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert mismatch.status == EligibilityStatus.INELIGIBLE
    assert mismatch.elegivel_habilitacao is False


def test_move_brasil_zero_pii_rejects_identifiers() -> None:
    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        MoveBrasilInput(cnh="12345678900")  # type: ignore[call-arg]
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        MoveBrasilInput(campo_extra="12345")  # type: ignore[call-arg]
