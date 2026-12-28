"""Testes do Abono Salarial PIS/PASEP (tabela 2026 e validações zero-PII)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from direitos_br.models import AbonoSalarialInput, EligibilityStatus
from direitos_br.params import load_params
from direitos_br.rules.abono_salarial import evaluate_abono_salarial


@pytest.mark.parametrize(
    "meses,esperado",
    [
        (1, Decimal("136.00")),
        (2, Decimal("271.00")),
        (3, Decimal("406.00")),
        (4, Decimal("541.00")),
        (6, Decimal("811.00")),
        (12, Decimal("1621.00")),
    ],
)
def test_abono_salarial_exact_2026_table(meses: int, esperado: Decimal) -> None:
    params = load_params(date(2026, 10, 1))
    res = evaluate_abono_salarial(
        AbonoSalarialInput(
            anos_cadastro_pis_pasep=5,
            meses_trabalhados_ano_base=meses,
            dias_trabalhados_ano_base=30,
            remuneracao_media_mensal_ano_base=Decimal("2766.00"),
        ),
        params,
    )
    assert res.status == EligibilityStatus.ELIGIBLE
    assert res.elegivel is True
    assert res.valor_abono == esperado


def test_abono_salarial_disqualifiers_pending_docs_and_pii() -> None:
    params = load_params(date(2026, 10, 1))

    # Acima de 2766.00
    over_income = evaluate_abono_salarial(
        AbonoSalarialInput(
            anos_cadastro_pis_pasep=8,
            meses_trabalhados_ano_base=12,
            remuneracao_media_mensal_ano_base=Decimal("2766.01"),
        ),
        params,
    )
    assert over_income.status == EligibilityStatus.INELIGIBLE
    assert over_income.elegivel is False

    # Menos de 5 anos / menos de 30 dias / empregador PF
    multi_fail = evaluate_abono_salarial(
        AbonoSalarialInput(
            anos_cadastro_pis_pasep=4,
            meses_trabalhados_ano_base=1,
            dias_trabalhados_ano_base=29,
            remuneracao_media_mensal_ano_base=Decimal("1800.00"),
            empregador_pessoa_juridica_contribuinte=False,
        ),
        params,
    )
    assert multi_fail.status == EligibilityStatus.INELIGIBLE
    assert len(multi_fail.motivos_inelegibilidade) == 3

    # Pendente RAIS/eSocial
    pending_docs = evaluate_abono_salarial(
        AbonoSalarialInput(
            anos_cadastro_pis_pasep=6,
            meses_trabalhados_ano_base=6,
            remuneracao_media_mensal_ano_base=Decimal("2000.00"),
            informado_rais_esocial=False,
        ),
        params,
    )
    assert pending_docs.status == EligibilityStatus.ELIGIBLE_PENDING_DOCUMENTATION
    assert pending_docs.valor_abono == Decimal("811.00")

    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        AbonoSalarialInput.model_validate(
            {
                "anos_cadastro_pis_pasep": 5,
                "meses_trabalhados_ano_base": 12,
                "remuneracao_media_mensal_ano_base": "2000.00",
                "pis": "12345678901",
            }
        )
