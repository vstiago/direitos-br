"""Testes unitários do comparativo FGTS Saque-Aniversário vs. Saque-Rescisão."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from direitos_br import FgtsSaqueAniversarioInput, run_fgts_saque_aniversario


@pytest.mark.parametrize(
    ("saldo", "faixa_esperada", "aliquota_esperada", "saque_esperado"),
    [
        (Decimal("500.00"), 1, Decimal("50.00"), Decimal("250.00")),
        (Decimal("500.01"), 2, Decimal("40.00"), Decimal("250.00")),
        (Decimal("1000.00"), 2, Decimal("40.00"), Decimal("450.00")),
        (Decimal("5000.00"), 3, Decimal("30.00"), Decimal("1650.00")),
        (Decimal("10000.00"), 4, Decimal("20.00"), Decimal("2650.00")),
        (Decimal("10000.01"), 5, Decimal("15.00"), Decimal("2650.00")),
        (Decimal("15000.00"), 5, Decimal("15.00"), Decimal("3400.00")),
        (Decimal("20000.00"), 6, Decimal("10.00"), Decimal("3900.00")),
        (Decimal("30000.00"), 7, Decimal("5.00"), Decimal("4400.00")),
    ],
)
def test_fgts_sete_faixas_lei_8036_exatas(
    saldo: Decimal,
    faixa_esperada: int,
    aliquota_esperada: Decimal,
    saque_esperado: Decimal,
) -> None:
    res = run_fgts_saque_aniversario(
        FgtsSaqueAniversarioInput(saldo_fgts_total=saldo, mes_aniversario=10),
        reference_date=date(2026, 10, 15),
    )
    assert res.faixa_indice == faixa_esperada
    assert res.aliquota_faixa_pct == aliquota_esperada
    assert res.valor_saque_aniversario_anual == saque_esperado
    assert res.em_janela_saque_na_data_referencia is True


def test_fgts_janela_virada_de_ano_novembro_e_dezembro() -> None:
    res_nov = run_fgts_saque_aniversario(
        FgtsSaqueAniversarioInput(saldo_fgts_total=Decimal("8000.00"), mes_aniversario=11),
        reference_date=date(2027, 1, 15),
    )
    assert res_nov.mes_fim_janela == 1
    assert res_nov.mes_fim_janela_nome == "Janeiro"
    assert res_nov.em_janela_saque_na_data_referencia is True
    assert "ano seguinte" in res_nov.janela_saque_descricao

    res_dez = run_fgts_saque_aniversario(
        FgtsSaqueAniversarioInput(saldo_fgts_total=Decimal("8000.00"), mes_aniversario=12),
        reference_date=date(2026, 10, 15),
    )
    assert res_dez.mes_fim_janela == 2
    assert res_dez.em_janela_saque_na_data_referencia is False


def test_fgts_comparativo_cenarios_rescisao() -> None:
    res_sjc = run_fgts_saque_aniversario(
        FgtsSaqueAniversarioInput(
            saldo_fgts_total=Decimal("10000.00"),
            cenario_demissao="sem_justa_causa",
        ),
        reference_date=date(2026, 10, 15),
    )
    assert res_sjc.multa_rescisoria_pct == Decimal("40.00")
    assert res_sjc.valor_multa_rescisoria == Decimal("4000.00")
    assert res_sjc.total_no_saque_rescisao == Decimal("14000.00")
    assert res_sjc.total_no_saque_aniversario == Decimal("4000.00")
    assert res_sjc.saldo_retido_na_demissao == Decimal("10000.00")
    assert res_sjc.diferenca_imediata_demissao == Decimal("10000.00")

    res_acordo = run_fgts_saque_aniversario(
        FgtsSaqueAniversarioInput(
            saldo_fgts_total=Decimal("10000.00"),
            cenario_demissao="acordo_mutuo",
        ),
        reference_date=date(2026, 10, 15),
    )
    assert res_acordo.multa_rescisoria_pct == Decimal("20.00")
    assert res_acordo.valor_multa_rescisoria == Decimal("2000.00")
    assert res_acordo.total_no_saque_rescisao == Decimal("9600.00")
    assert res_acordo.total_no_saque_aniversario == Decimal("2000.00")
    assert res_acordo.diferenca_imediata_demissao == Decimal("7600.00")

    res_ped = run_fgts_saque_aniversario(
        FgtsSaqueAniversarioInput(
            saldo_fgts_total=Decimal("10000.00"),
            cenario_demissao="pedido_demissao",
        ),
        reference_date=date(2026, 10, 15),
    )
    assert res_ped.total_no_saque_rescisao == Decimal("0.00")
    assert res_ped.total_no_saque_aniversario == Decimal("0.00")
    assert res_ped.diferenca_imediata_demissao == Decimal("0.00")


def test_fgts_retorno_25_meses_antecipacao_e_transicao_ccfgts_2027() -> None:
    res_2026 = run_fgts_saque_aniversario(
        FgtsSaqueAniversarioInput(
            saldo_fgts_total=Decimal("25000.00"),
            mes_aniversario=11,
            possui_antecipacao_ativa=True,
            valor_bloqueado_antecipacao=Decimal("8000.00"),
            dias_desde_adesao_saque_aniversario=60,
            simular_retorno_saque_rescisao=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert res_2026.data_efetivacao_retorno_rescisao == date(2028, 11, 1)
    assert res_2026.carencia_retorno_mes_efetivacao == 25
    assert res_2026.retorno_bloqueado_por_antecipacao is True
    assert res_2026.saldo_livre_sem_bloqueio_antecipacao == Decimal("17000.00")
    assert res_2026.elegivel_antecipacao_na_data is False
    assert res_2026.antecipacao_max_parcelas_vigente == 5
    assert "23/12/2025" in res_2026.nota_mp_1331_2025

    res_transicao = run_fgts_saque_aniversario(
        FgtsSaqueAniversarioInput(
            saldo_fgts_total=Decimal("12000.00"),
            dias_desde_adesao_saque_aniversario=90,
        ),
        reference_date=date(2027, 4, 1),
    )
    assert res_transicao.data_efetivacao_retorno_rescisao == date(2029, 5, 1)
    assert res_transicao.elegivel_antecipacao_na_data is True
    assert res_transicao.antecipacao_max_parcelas_vigente == 3
    assert res_transicao.antecipacao_valor_min_parcela == Decimal("100.00")
    assert res_transicao.antecipacao_valor_max_parcela == Decimal("500.00")


def test_fgts_rejeita_zero_pii() -> None:
    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        FgtsSaqueAniversarioInput.model_validate({"nis": "12345678900"})
