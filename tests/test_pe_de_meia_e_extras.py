"""Testes de Pé-de-Meia (Regular/EJA), Farmácia Popular, ID Jovem, Carteira e Isenção ENEM."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from direitos_br.models import EligibilityStatus, HouseholdProfile, PersonProfile
from direitos_br.params import load_params
from direitos_br.rules.direitos_extras import (
    evaluate_carteira_pessoa_idoso,
    evaluate_farmacia_popular,
    evaluate_id_jovem,
    evaluate_isencao_concursos_enem,
)
from direitos_br.rules.pe_de_meia import evaluate_pe_de_meia


def test_pe_de_meia_regular_and_eja() -> None:
    params = load_params(date(2026, 10, 1))
    profile = HouseholdProfile(
        membros=[
            PersonProfile(idade=42, renda_mensal=Decimal("1000.00")),
            PersonProfile(
                idade=17,
                estudante_ensino_medio_publico=True,
                modalidade_ensino_medio="regular",
                ano_ensino_medio=3,
            ),
            PersonProfile(
                idade=21,
                estudante_ensino_medio_publico=True,
                modalidade_ensino_medio="eja",
                ano_ensino_medio=2,
            ),
        ]
    )
    res = evaluate_pe_de_meia(profile, params)
    assert res.status == EligibilityStatus.ELIGIBLE
    # Regular 3º ano: 200 + 9*200 + 1000 + 200 = 3200
    # EJA 2º ano: 200 + 4*225 + 1000 = 2100 -> Total = 5300
    assert res.valor_anual_estimado == Decimal("5300.00")
    assert res.valor_mensal_estimado == Decimal("441.67")


def test_farmacia_popular_id_jovem_carteira_idoso_and_redome_isencao() -> None:
    params = load_params(date(2026, 10, 1))

    # Família acima de 1/2 SM per capita (2400 / 2 = 1200), mas <= 2 SM total (2400 <= 3242)
    # Sem CadÚnico <= 1/2 SM, mas com doador de medula óssea REDOME
    profile = HouseholdProfile(
        membros=[
            PersonProfile(
                idade=62,
                renda_mensal=Decimal("2400.00"),
                doador_medula_ossea=True,
            ),
            PersonProfile(
                idade=22,
                renda_mensal=Decimal("0.00"),
                pessoa_que_menstrua=True,
            ),
        ],
        cadunico_inscrito=True,
        cadunico_meses_desde_atualizacao=5,
    )

    farm = evaluate_farmacia_popular(profile, params)
    assert farm.status == EligibilityStatus.ELIGIBLE
    assert farm.detalhes["itens_gratuitos"] == 41
    assert farm.detalhes["membros_fraldas_indices"] == [0]
    # Renda per capita 1200 > 218 e não estudante <= 1/2 SM -> sem Dignidade Menstrual
    assert farm.detalhes["membros_dignidade_menstrual_indices"] == []

    idj = evaluate_id_jovem(profile, params)
    assert idj.status == EligibilityStatus.ELIGIBLE
    assert idj.detalhes["membros_elegiveis_indices"] == [1]

    carteira = evaluate_carteira_pessoa_idoso(profile, params)
    assert carteira.status == EligibilityStatus.ELIGIBLE
    assert carteira.detalhes["membros_elegiveis_indices"] == [0]

    isencao = evaluate_isencao_concursos_enem(profile, params)
    assert isencao.status == EligibilityStatus.ELIGIBLE
    assert isencao.detalhes["doadores_medula_indices"] == [0]
