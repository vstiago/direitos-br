"""Testes das regras de transição e gerais de aposentadoria do INSS (2026 e 2027)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from direitos_br.models import InssProfile
from direitos_br.params import load_params
from direitos_br.rules.inss_aposentadoria import evaluate_inss_retirement


def test_inss_pontos_2026_vs_2027_and_progressive_age() -> None:
    params_2026 = load_params(date(2026, 10, 1))
    params_2027 = load_params(date(2027, 1, 1))

    # Mulher 63 anos + 30 anos contribuição = 93 pontos exatos
    # Em 2026 atende 93 pontos; em 2027 passa a exigir 94 pontos (mas já atende Idade Urbana 62)
    mulher_93 = InssProfile(
        sexo="F",
        idade_anos=63,
        tempo_contribuicao_anos=Decimal("30.0"),
        media_salarial_desde_1994=Decimal("5000.00"),
    )
    res_26 = evaluate_inss_retirement(mulher_93, params_2026)
    regras_26 = {r.regra_id: r for r in res_26.regras}
    assert regras_26["transicao_pontos"].elegivel is True
    assert regras_26["transicao_idade_progressiva"].elegivel is True
    assert regras_26["aposentadoria_idade_urbana"].elegivel is True
    # 60% + 15 * 2% = 90% de 5000 = 4500.00
    assert regras_26["transicao_pontos"].rmi_estimada == Decimal("4500.00")

    res_27 = evaluate_inss_retirement(mulher_93, params_2027)
    regras_27 = {r.regra_id: r for r in res_27.regras}
    assert res_27.provisional is True
    assert regras_27["transicao_pontos"].elegivel is False

    # Professora com 55 anos + 25 anos = 80 pts; com 58 anos + 30 = 88 pts (elegível em 2026!)
    prof_2026 = InssProfile(
        sexo="F",
        idade_anos=58,
        tempo_contribuicao_anos=Decimal("30.0"),
        professor_educacao_basica=True,
    )
    res_prof = evaluate_inss_retirement(prof_2026, params_2026)
    assert {r.regra_id: r for r in res_prof.regras}["transicao_pontos"].elegivel is True


def test_inss_pedagio_50_100_rural_ceiling_and_pii() -> None:
    params_2026 = load_params(date(2026, 10, 1))

    # Homem 60 anos, tinha 34 anos em 13/11/2019 (faltava 1 ano):
    # Pedágio 50% exige 35.5 anos; Pedágio 100% exige 36 anos (e dá 100% da média limitada ao teto)
    homem = InssProfile(
        sexo="M",
        idade_anos=60,
        tempo_contribuicao_anos=Decimal("36.0"),
        tempo_contribuicao_ate_2019_11_anos=Decimal("34.0"),
        media_salarial_desde_1994=Decimal("10000.00"),
    )
    res_h = evaluate_inss_retirement(homem, params_2026)
    regras_h = {r.regra_id: r for r in res_h.regras}
    assert regras_h["transicao_pedagio_50"].elegivel is True
    assert regras_h["transicao_pedagio_100"].elegivel is True
    # Média 10000 -> clamped ao teto 2026 de 8475.55
    assert regras_h["transicao_pedagio_100"].rmi_estimada == Decimal("8475.55")
    assert res_h.melhor_rmi_estimada == Decimal("8475.55")

    # Trabalhadora rural 55 anos e 15 anos rurais
    rural = InssProfile(
        sexo="F",
        idade_anos=55,
        tempo_contribuicao_anos=Decimal("15.0"),
        carencia_meses=180,
        filiado_antes_reforma_2019=False,
        trabalhador_rural_segurado_especial=True,
    )
    res_r = evaluate_inss_retirement(rural, params_2026)
    regras_r = {r.regra_id: r for r in res_r.regras}
    assert regras_r["aposentadoria_idade_rural"].elegivel is True
    assert regras_r["aposentadoria_idade_rural"].rmi_estimada == Decimal("1621.00")

    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        InssProfile.model_validate(
            {
                "sexo": "F",
                "idade_anos": 60,
                "tempo_contribuicao_anos": "30.0",
                "nit": "12345678901",
            }
        )
