"""Testes do cálculo de parcelas, faixas e elegibilidade do Seguro-Desemprego."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from direitos_br.models import EligibilityStatus, SeguroDesempregoInput
from direitos_br.params import load_params
from direitos_br.rules.seguro_desemprego import evaluate_seguro_desemprego


def test_seguro_desemprego_brackets_floor_and_ceiling_2026() -> None:
    params = load_params(date(2026, 10, 1))

    # Faixa 1 abaixo do piso: 1800 * 0.80 = 1440 -> piso 1621.00
    low = evaluate_seguro_desemprego(
        SeguroDesempregoInput(
            media_ultimos_3_salarios=Decimal("1800.00"),
            meses_trabalhados_janela=12,
            numero_solicitacao=1,
        ),
        params,
    )
    assert low.elegivel is True
    assert low.quantidade_parcelas == 4
    assert low.valor_parcela == Decimal("1621.00")
    assert low.valor_total_estimado == Decimal("6484.00")

    # Faixa 1 limite exato 2222.17 * 0.80 = 1777.74
    f1_edge = evaluate_seguro_desemprego(
        SeguroDesempregoInput(
            media_ultimos_3_salarios=Decimal("2222.17"),
            meses_trabalhados_janela=24,
            numero_solicitacao=1,
        ),
        params,
    )
    assert f1_edge.quantidade_parcelas == 5
    assert f1_edge.valor_parcela == Decimal("1777.74")

    # Faixa 2 limite exato 3703.99 -> (3703.99 - 2222.17)*0.50 + 1777.74 = 2518.65
    f2_edge = evaluate_seguro_desemprego(
        SeguroDesempregoInput(
            media_ultimos_3_salarios=Decimal("3703.99"),
            meses_trabalhados_janela=10,
            numero_solicitacao=2,
        ),
        params,
    )
    assert f2_edge.quantidade_parcelas == 3
    assert f2_edge.valor_parcela == Decimal("2518.65")

    # Faixa 3 acima do teto
    high = evaluate_seguro_desemprego(
        SeguroDesempregoInput(
            media_ultimos_3_salarios=Decimal("6000.00"),
            meses_trabalhados_janela=6,
            numero_solicitacao=3,
        ),
        params,
    )
    assert high.quantidade_parcelas == 3
    assert high.valor_parcela == Decimal("2518.65")


def test_seguro_desemprego_domestico_resgatado_disqualifiers_and_pii() -> None:
    params = load_params(date(2026, 10, 1))

    dom = evaluate_seguro_desemprego(
        SeguroDesempregoInput(
            modalidade="domestico",
            media_ultimos_3_salarios=Decimal("3000.00"),
            meses_trabalhados_janela=15,
        ),
        params,
    )
    assert dom.elegivel is True
    assert dom.quantidade_parcelas == 3
    assert dom.valor_parcela == Decimal("1621.00")

    resg = evaluate_seguro_desemprego(
        SeguroDesempregoInput(
            modalidade="resgatado",
            media_ultimos_3_salarios=Decimal("0.00"),
            meses_trabalhados_janela=1,
        ),
        params,
    )
    assert resg.elegivel is True
    assert resg.quantidade_parcelas == 3
    assert resg.valor_parcela == Decimal("1621.00")

    inelig = evaluate_seguro_desemprego(
        SeguroDesempregoInput(
            media_ultimos_3_salarios=Decimal("2500.00"),
            meses_trabalhados_janela=10,
            numero_solicitacao=1,
        ),
        params,
    )
    assert inelig.status == EligibilityStatus.INELIGIBLE
    assert inelig.elegivel is False

    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        SeguroDesempregoInput.model_validate(
            {
                "media_ultimos_3_salarios": "2000.00",
                "meses_trabalhados_janela": 12,
                "cpf": "12345678900",
            }
        )
