"""Testes do simulador conservador de Tarifa Branca e aviso Tarifa Hora Certa (#89)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from direitos_br.domains.consumidor import (
    AneelTarifaBrancaCenario,
    AneelTarifaBrancaInput,
    AneelTarifaBrancaParams,
    AneelTarifaBrancaResult,
    run_aneel_tarifa_branca,
)


def test_tarifa_branca_tsee_block_and_hora_certa_tiers() -> None:
    blocked = run_aneel_tarifa_branca(
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("120"),
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("1.40"),
            tarifa_intermediario_kwh=Decimal("0.90"),
            tarifa_fora_ponta_kwh=Decimal("0.55"),
            elegivel_tsee_ou_desconto_social=True,
        ),
        reference_date=date(2026, 6, 15),
    )
    assert blocked.elegivel_tarifa_branca is False
    assert blocked.recomendacao == "bloqueada_baixa_renda"
    assert blocked.cenarios == []
    assert blocked.bloqueio_motivo is not None
    assert blocked.aviso_hora_certa is not None
    assert "excluídas da transição automática" in blocked.aviso_hora_certa

    # Blocker 1: mesmo com 1800 kWh, TSEE/Desconto Social é excluído da transição automática
    blocked_1800 = run_aneel_tarifa_branca(
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("1800"),
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("1.40"),
            tarifa_intermediario_kwh=Decimal("0.90"),
            tarifa_fora_ponta_kwh=Decimal("0.55"),
            elegivel_tsee_ou_desconto_social=True,
        ),
        reference_date=date(2026, 6, 15),
    )
    assert blocked_1800.aviso_hora_certa is not None
    assert "excluídas da transição automática" in blocked_1800.aviso_hora_certa
    assert "2028-04" not in blocked_1800.aviso_hora_certa

    # 3 faixas Tarifa Hora Certa + GD (inclui M-099 fator de conversão/compensação SCEE)
    f1 = run_aneel_tarifa_branca(
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("1800"),
            tipo_ligacao="trifasico",
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("1.40"),
            tarifa_intermediario_kwh=Decimal("0.90"),
            tarifa_fora_ponta_kwh=Decimal("0.55"),
            possui_geracao_distribuida=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert f1.aviso_hora_certa is not None and "2028-04" in f1.aviso_hora_certa
    assert "DOU ainda pendente" in f1.aviso_hora_certa
    assert f1.aviso_geracao_distribuida is not None
    assert "31/12/2045" in f1.aviso_geracao_distribuida
    assert "05/04/2027" in f1.aviso_geracao_distribuida
    assert "fator de conversão/compensação" in f1.aviso_geracao_distribuida

    f2 = run_aneel_tarifa_branca(
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("1000"),
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("1.40"),
            tarifa_intermediario_kwh=Decimal("0.90"),
            tarifa_fora_ponta_kwh=Decimal("0.55"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert f2.aviso_hora_certa is not None and "2029-04" in f2.aviso_hora_certa

    f3 = run_aneel_tarifa_branca(
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("500"),
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("1.40"),
            tarifa_intermediario_kwh=Decimal("0.90"),
            tarifa_fora_ponta_kwh=Decimal("0.55"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert f3.aviso_hora_certa is not None and "2031-04" in f3.aviso_hora_certa


def test_tarifa_branca_scenarios_floor_breakeven_and_taxes() -> None:
    # 3 cenários com tributos ICMS 18% "por dentro" + PIS/COFINS 5% + COSIP 15.00
    res = run_aneel_tarifa_branca(
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("300"),
            tipo_ligacao="bifasico",
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("1.40"),
            tarifa_intermediario_kwh=Decimal("0.90"),
            tarifa_fora_ponta_kwh=Decimal("0.55"),
            pct_ponta_informado=Decimal("10"),
            pct_inter_informado=Decimal("10"),
            icms_aliquota=Decimal("0.18"),
            piscofins_aliquota=Decimal("0.05"),
            cosip_fixa_brl=Decimal("15.00"),
        ),
        reference_date=date(2026, 6, 15),
    )
    assert res.tributos_aplicados is True
    assert res.tributos_divisor == Decimal("0.77")
    assert res.custo_disponibilidade_kwh == 50
    assert res.piso_disponibilidade_aplicado is False
    assert [c.nome for c in res.cenarios] == [
        "conservador_estresse",
        "perfil_informado",
        "otimista",
    ]
    # Break-even com inter=10%: 100*(0.70-0.55) - 10*(0.90-0.55) = 15 - 3.5 = 11.5 / 0.85 = 13.53%
    assert res.pct_ponta_equilibrio_max == Decimal("13.53")
    assert res.recomendacao == "avaliar_com_medicao_horaria"
    # Convencional: 300 * 0.70 = 210 / 0.77 = 272.727... + 15 = 287.73
    assert res.cenarios[0].valor_convencional_brl == Decimal("287.73")

    # Piso custo disponibilidade art. 291 (trifásico 100 kWh > consumo 40 kWh) + sem tributos
    floor_res = run_aneel_tarifa_branca(
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("40"),
            tipo_ligacao="trifasico",
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("1.40"),
            tarifa_intermediario_kwh=Decimal("0.90"),
            tarifa_fora_ponta_kwh=Decimal("0.55"),
        ),
        reference_date=date(2026, 6, 15),
    )
    assert floor_res.piso_disponibilidade_aplicado is True
    assert floor_res.tributos_aplicados is False
    assert floor_res.cenarios[0].consumo_faturado_kwh == Decimal("100")
    assert any("sem tributos" in r for r in floor_res.ressalvas)

    # Guard ponta <= fora ponta
    flat = run_aneel_tarifa_branca(
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("200"),
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("0.55"),
            tarifa_intermediario_kwh=Decimal("0.55"),
            tarifa_fora_ponta_kwh=Decimal("0.55"),
        ),
        reference_date=date(2026, 6, 15),
    )
    assert flat.pct_ponta_equilibrio_max is None
    assert flat.recomendacao == "favoravel_com_cautela"

    # Intermediário já estoura orçamento -> break-even 0.00%
    inter_over = run_aneel_tarifa_branca(
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("200"),
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("1.40"),
            tarifa_intermediario_kwh=Decimal("1.10"),
            tarifa_fora_ponta_kwh=Decimal("0.60"),
            pct_ponta_informado=Decimal("0"),
            pct_inter_informado=Decimal("40"),
        ),
        reference_date=date(2026, 6, 15),
    )
    assert inter_over.pct_ponta_equilibrio_max == Decimal("0.00")


def test_tarifa_branca_validation_zero_pii_and_extra_forbid() -> None:
    for cls in (
        AneelTarifaBrancaInput,
        AneelTarifaBrancaCenario,
        AneelTarifaBrancaResult,
        AneelTarifaBrancaParams,
    ):
        assert cls.model_config.get("extra") == "forbid"
        assert cls.model_json_schema().get("additionalProperties") is False

    base = {
        "consumo_mensal_kwh": "200",
        "tarifa_convencional_kwh": "0.70",
        "tarifa_ponta_kwh": "1.40",
        "tarifa_intermediario_kwh": "0.90",
        "tarifa_fora_ponta_kwh": "0.55",
    }
    with pytest.raises(ValidationError, match="menor que 1"):
        AneelTarifaBrancaInput.model_validate(
            {**base, "icms_aliquota": "0.80", "piscofins_aliquota": "0.20"}
        )
    with pytest.raises(ValidationError, match="finitos"):
        AneelTarifaBrancaInput.model_validate({**base, "tarifa_ponta_kwh": Decimal("NaN")})
    with pytest.raises(ValidationError):
        AneelTarifaBrancaInput.model_validate({**base, "consumo_mensal_kwh": "-1"})
    with pytest.raises(ValidationError):
        AneelTarifaBrancaInput.model_validate({**base, "cpf": "12345678901"})
    with pytest.raises(ValidationError, match="juntos"):
        AneelTarifaBrancaInput.model_validate({**base, "pct_ponta_informado": "10"})
    with pytest.raises(ValidationError, match="100%"):
        AneelTarifaBrancaInput.model_validate(
            {**base, "pct_ponta_informado": "60", "pct_inter_informado": "50"}
        )

    # Notação científica 0E-7 / 1E-7 aceita
    sci = run_aneel_tarifa_branca(
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("200"),
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("1.40"),
            tarifa_intermediario_kwh=Decimal("0.90"),
            tarifa_fora_ponta_kwh=Decimal("0.55"),
            pct_ponta_informado=Decimal("0E-7"),
            pct_inter_informado=Decimal("1E-7"),
        ),
        reference_date=date(2026, 6, 15),
    )
    assert sci.elegivel_tarifa_branca is True


def test_tarifa_branca_pr100_regressions() -> None:
    # Blocker 3 + M-100: cosip sub-centavo -> tributos_aplicados=True e ressalva sem ICMS/PIS
    sub_cosip = run_aneel_tarifa_branca(
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("200"),
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("1.40"),
            tarifa_intermediario_kwh=Decimal("0.90"),
            tarifa_fora_ponta_kwh=Decimal("0.55"),
            cosip_fixa_brl=Decimal("0.004"),
        ),
        reference_date=date(2026, 6, 15),
    )
    assert sub_cosip.tributos_aplicados is True
    assert sub_cosip.cosip_aplicada_brl == Decimal("0.00")
    assert any("sem tributos" in r for r in sub_cosip.ressalvas)

    # M-100: parcial (somente ICMS informado)
    partial_tax = run_aneel_tarifa_branca(
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("200"),
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("1.40"),
            tarifa_intermediario_kwh=Decimal("0.90"),
            tarifa_fora_ponta_kwh=Decimal("0.55"),
            icms_aliquota=Decimal("0.18"),
        ),
        reference_date=date(2026, 6, 15),
    )
    assert any("PIS/COFINS não informada" in r for r in partial_tax.ressalvas)

    # icms_aliquota=0 -> divisor=None, tributos_aplicados=True
    zero_icms = run_aneel_tarifa_branca(
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("200"),
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("1.40"),
            tarifa_intermediario_kwh=Decimal("0.90"),
            tarifa_fora_ponta_kwh=Decimal("0.55"),
            icms_aliquota=Decimal("0"),
        ),
        reference_date=date(2026, 6, 15),
    )
    assert zero_icms.tributos_aplicados is True
    assert zero_icms.tributos_divisor is None

    # M-101: break-even num <= 0 sem pct_inter_informado cita "conservador (15%)"
    cons_over = run_aneel_tarifa_branca(
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("200"),
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("1.40"),
            tarifa_intermediario_kwh=Decimal("1.50"),
            tarifa_fora_ponta_kwh=Decimal("0.60"),
        ),
        reference_date=date(2026, 6, 15),
    )
    assert cons_over.pct_ponta_equilibrio_max == Decimal("0.00")
    assert any("conservador (15%)" in r for r in cons_over.ressalvas)
    assert cons_over.recomendacao == "manter_convencional"

    # Clamp em 100 - inter_ref
    clamped = run_aneel_tarifa_branca(
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("200"),
            tarifa_convencional_kwh=Decimal("1.50"),
            tarifa_ponta_kwh=Decimal("1.20"),
            tarifa_intermediario_kwh=Decimal("0.80"),
            tarifa_fora_ponta_kwh=Decimal("0.50"),
            pct_ponta_informado=Decimal("10"),
            pct_inter_informado=Decimal("20"),
        ),
        reference_date=date(2026, 6, 15),
    )
    assert clamped.pct_ponta_equilibrio_max == Decimal("80.00")

    # Empate exato branca == conv -> vantajosa=False
    tie = run_aneel_tarifa_branca(
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("200"),
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("0.70"),
            tarifa_intermediario_kwh=Decimal("0.70"),
            tarifa_fora_ponta_kwh=Decimal("0.70"),
        ),
        reference_date=date(2026, 6, 15),
    )
    assert all(not c.vantajosa for c in tie.cenarios)
    assert tie.recomendacao == "manter_convencional"
