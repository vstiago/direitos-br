"""Testes determinísticos e Zero-PII para o Programa Acredita (Primeiro Passo e ProCred 360)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from direitos_br.models import AcreditaInput, EligibilityStatus
from direitos_br.params import load_params
from direitos_br.rules.acredita import AVISO_ANALISE_BANCARIA, evaluate_acredita


def test_acredita_primeiro_passo_cadunico_tracks_and_ages() -> None:
    params = load_params(date(2026, 10, 15))

    elegivel_bf = evaluate_acredita(
        AcreditaInput(
            perfil_empreendedor="informal_pf",
            idade=29,
            cadunico_ativo=True,
            cadunico_atualizado_24m=True,
            beneficiario_bolsa_familia=True,
            mulher_empreendedora=True,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert elegivel_bf.primeiro_passo_status == EligibilityStatus.ELIGIBLE
    assert elegivel_bf.primeiro_passo_valor_min == Decimal("500.00")
    assert elegivel_bf.primeiro_passo_valor_max == Decimal("21000.00")
    assert elegivel_bf.primeiro_passo_garantia_fgo_max_pct == Decimal("100.00")
    assert elegivel_bf.procred360_status == EligibilityStatus.INELIGIBLE
    assert elegivel_bf.linha_recomendada == "primeiro_passo"
    assert elegivel_bf.aviso_analise_bancaria == AVISO_ANALISE_BANCARIA
    assert any("Bolsa Família" in a for a in elegivel_bf.alerts)

    jovem_qualificacao = evaluate_acredita(
        AcreditaInput(
            perfil_empreendedor="informal_pf",
            idade=17,
            cadunico_ativo=True,
            cadunico_atualizado_24m=True,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert (
        jovem_qualificacao.primeiro_passo_status == EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
    )
    assert jovem_qualificacao.primeiro_passo_valor_max == Decimal("0.00")

    cad_desatualizado = evaluate_acredita(
        AcreditaInput(
            perfil_empreendedor="mei",
            idade=35,
            faturamento_bruto_anual_anterior=Decimal("40000.00"),
            cadunico_ativo=True,
            cadunico_atualizado_24m=False,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert cad_desatualizado.primeiro_passo_status == EligibilityStatus.ELIGIBLE_PENDING_CADUNICO
    assert cad_desatualizado.procred360_status == EligibilityStatus.ELIGIBLE
    assert cad_desatualizado.linha_recomendada == "procred_360"

    fora_idade = evaluate_acredita(
        AcreditaInput(
            perfil_empreendedor="informal_pf",
            idade=68,
            cadunico_ativo=True,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert fora_idade.primeiro_passo_status == EligibilityStatus.INELIGIBLE


def test_acredita_procred360_geral_mulher_e_teto_150k() -> None:
    params = load_params(date(2026, 10, 15))

    mei_geral = evaluate_acredita(
        AcreditaInput(
            perfil_empreendedor="mei",
            idade=32,
            faturamento_bruto_anual_anterior=Decimal("60000.00"),
            taxa_selic_referencia_aa_pct=Decimal("14.75"),
            cadunico_ativo=False,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert mei_geral.procred360_status == EligibilityStatus.ELIGIBLE
    assert mei_geral.procred360_percentual_faturamento_pct == Decimal("30.00")
    assert mei_geral.procred360_limite_credito_estimado == Decimal("18000.00")
    assert mei_geral.procred360_taxa_max_estimada_aa_pct == Decimal("19.75")
    assert mei_geral.procred360_prazo_max_meses == 48
    assert mei_geral.procred360_carencia_max_meses == 6
    assert mei_geral.linha_recomendada == "procred_360"

    me_mulher_teto = evaluate_acredita(
        AcreditaInput(
            perfil_empreendedor="microempresa",
            idade=40,
            faturamento_bruto_anual_anterior=Decimal("360000.00"),
            empresa_liderada_por_mulher=True,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert me_mulher_teto.procred360_status == EligibilityStatus.ELIGIBLE
    assert me_mulher_teto.procred360_percentual_faturamento_pct == Decimal("50.00")
    assert me_mulher_teto.procred360_limite_credito_estimado == Decimal("150000.00")

    ambas = evaluate_acredita(
        AcreditaInput(
            perfil_empreendedor="mei",
            idade=28,
            faturamento_bruto_anual_anterior=Decimal("50000.00"),
            cadunico_ativo=True,
            cadunico_atualizado_24m=True,
            mulher_empreendedora=True,
            agricultor_familiar_ou_tradicional=True,
            pessoa_com_deficiencia=True,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert ambas.linha_recomendada == "ambas"
    assert ambas.procred360_limite_credito_estimado == Decimal("25000.00")
    assert len(ambas.prioridades) >= 3

    epp = evaluate_acredita(
        AcreditaInput(
            perfil_empreendedor="epp_ou_maior",
            idade=45,
            faturamento_bruto_anual_anterior=Decimal("500000.00"),
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert epp.procred360_status == EligibilityStatus.INELIGIBLE
    assert epp.linha_recomendada == "pronampe_alternativo"


def test_acredita_zero_pii_rejects_identifiers() -> None:
    with pytest.raises(ValidationError, match=r"(?i)zero-pii") as exc_info:
        AcreditaInput(cnpj="12345678000199")  # type: ignore[call-arg]
    assert "<chave-omitida>" in str(exc_info.value)
