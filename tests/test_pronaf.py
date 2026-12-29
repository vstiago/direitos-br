"""Testes de enquadramento e linhas do PRONAF (Plano Safra 2026/2027)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from direitos_br.models import EligibilityStatus, PronafProfile
from direitos_br.params import load_params
from direitos_br.rules.pronaf import evaluate_pronaf


def test_pronaf_b_alimentos_jovem_mulher_and_maquinas() -> None:
    params = load_params(date(2026, 10, 1))
    profile = PronafProfile(
        possui_caf_ativo=True,
        renda_bruta_anual_familiar=Decimal("45000.00"),
        area_modulos_fiscais=Decimal("1.5"),
        empregados_permanentes=0,
        producao_alimentos_cesta_basica_ou_organicos=True,
        aquisicao_maquinas_pequenas=True,
        proponente_mulher=True,
        proponente_idade=24,
        indigena_ou_quilombola=True,
    )
    res = evaluate_pronaf(profile, params)
    assert res.status == EligibilityStatus.ELIGIBLE
    assert res.elegivel_enquadramento_geral is True
    ids = {linha.linha_id: linha for linha in res.linhas_elegiveis}
    assert "pronaf_b" in ids
    assert ids["pronaf_b"].taxa_juros_anual == Decimal("0.50")
    assert ids["pronaf_custeio_alimentos"].taxa_juros_anual == Decimal("2.00")
    assert ids["pronaf_mais_alimentos"].taxa_juros_anual == Decimal("1.50")
    assert "pronaf_jovem" in ids
    assert "pronaf_mulher" in ids
    assert "pronaf_a_ac" in ids


def test_pronaf_pending_caf_ineligible_and_pii() -> None:
    params = load_params(date(2026, 10, 1))

    no_caf = evaluate_pronaf(
        PronafProfile(
            possui_caf_ativo=False,
            renda_bruta_anual_familiar=Decimal("120000.00"),
        ),
        params,
    )
    assert no_caf.status == EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
    assert no_caf.elegivel_enquadramento_geral is True
    assert no_caf.pendencias

    too_big = evaluate_pronaf(
        PronafProfile(
            renda_bruta_anual_familiar=Decimal("550000.00"),
            area_modulos_fiscais=Decimal("5.0"),
            percentual_renda_rural=Decimal("40.0"),
        ),
        params,
    )
    assert too_big.status == EligibilityStatus.INELIGIBLE
    assert too_big.elegivel_enquadramento_geral is False
    assert len(too_big.motivos_inelegibilidade) == 3

    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        PronafProfile.model_validate(
            {
                "renda_bruta_anual_familiar": "50000.00",
                "endereco": "Sítio Boa Esperança",
            }
        )
