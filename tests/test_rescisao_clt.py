"""Testes do motor de Rescisão Trabalhista CLT (2026/2027, zero-PII)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from direitos_br.models import RescisaoCltInput
from direitos_br.params import load_params
from direitos_br.rules.rescisao_clt import evaluate_rescisao_clt

REF_DATE = date(2026, 10, 15)


def test_rescisao_sem_justa_causa_lei_12506_e_tributacao_separada() -> None:
    params = load_params(REF_DATE)
    res = evaluate_rescisao_clt(
        RescisaoCltInput(
            salario_bruto=Decimal("6000.00"),
            tipo_rescisao="sem_justa_causa",
            aviso_previo="indenizado",
            dias_trabalhados_no_mes=15,
            anos_completos_empresa=5,  # 30 + 15 = 45 dias (1 avo projeção)
            meses_trabalhados_no_ano=6,  # +1 -> 7/12
            ferias_vencidas_periodos=1,
            meses_ferias_proporcionais=4,  # +1 -> 5/12
            saldo_fgts=Decimal("20000.00"),
            adiantamento_13_recebido=Decimal("1000.00"),
        ),
        params,
        REF_DATE,
    )

    assert res.aviso_previo_dias_lei_12506 == 45
    assert res.avos_projecao_aviso == 1
    assert res.saldo_salario == Decimal("3000.00")
    assert res.aviso_previo_indenizado == Decimal("9000.00")
    assert res.decimo_terceiro_avos == 7
    assert res.decimo_terceiro_proporcional == Decimal("3500.00")
    assert res.ferias_vencidas == Decimal("6000.00")
    assert res.terco_ferias_vencidas == Decimal("2000.00")
    assert res.ferias_proporcionais_avos == 5
    assert res.ferias_proporcionais == Decimal("2500.00")
    assert res.terco_ferias_proporcionais == Decimal("833.33")
    assert res.total_proventos_trct == Decimal("26833.33")

    # Saldo (3000) e 13o (3500) têm redução integral Lei 15.270 (IRRF == 0) e férias/aviso isentos
    assert res.inss_sobre_saldo_salario == Decimal("248.60")
    assert res.irrf_sobre_saldo_salario == Decimal("0.00")
    assert res.inss_sobre_decimo_terceiro == Decimal("308.60")
    assert res.irrf_sobre_decimo_terceiro == Decimal("0.00")
    assert res.desconto_adiantamento_13 == Decimal("1000.00")
    assert res.total_descontos_trct == Decimal("1557.20")
    assert res.liquido_rescisao_trct == Decimal("25276.13")

    # FGTS 8% sobre (3000 + 3500 + 9000 = 15500) = 1240.00; multa 40% de 21240 = 8496.00
    assert res.fgts_deposito_rescisao == Decimal("1240.00")
    assert res.fgts_multa_aliquota_percentual == Decimal("40.00")
    assert res.fgts_multa_rescisoria == Decimal("8496.00")
    assert res.fgts_saque_permitido is True
    assert res.fgts_saque_percentual == 100
    assert res.fgts_total_estimado_saque == Decimal("29736.00")
    assert res.total_geral_com_fgts == Decimal("55012.13")
    assert res.direito_seguro_desemprego is True

    # Verifica tributação separada com IRRF > 0 sobre saldo e 13o, mantendo férias/aviso isentos
    alto = evaluate_rescisao_clt(
        RescisaoCltInput(
            salario_bruto=Decimal("16000.00"),
            tipo_rescisao="sem_justa_causa",
            aviso_previo="indenizado",
            dias_trabalhados_no_mes=15,  # saldo = 8.000,00
            anos_completos_empresa=0,  # 30d aviso = 16.000,00; +1 avo
            meses_trabalhados_no_ano=5,  # +1 = 6/12 -> 13o = 8.000,00
            ferias_vencidas_periodos=0,
            meses_ferias_proporcionais=5,  # +1 = 6/12 -> 8.000 + 2.666,67 isentos
        ),
        params,
        REF_DATE,
    )
    assert alto.inss_sobre_saldo_salario == Decimal("921.51")
    assert alto.inss_sobre_decimo_terceiro == Decimal("921.51")
    assert alto.irrf_sobre_saldo_salario == Decimal("1037.85")
    assert alto.irrf_sobre_decimo_terceiro == Decimal("1037.85")


def test_rescisao_lei_12506_teto_90_dias_e_acordo_mutuo() -> None:
    params = load_params(REF_DATE)
    res = evaluate_rescisao_clt(
        RescisaoCltInput(
            salario_bruto=Decimal("4000.00"),
            tipo_rescisao="acordo_mutuo",
            aviso_previo="indenizado",
            dias_trabalhados_no_mes=30,
            anos_completos_empresa=25,  # Teto de 90 dias (3 avos) -> metade indenizada = 45d (6000)
            meses_trabalhados_no_ano=6,  # +3 = 9/12
            meses_ferias_proporcionais=6,  # +3 = 9/12
            saldo_fgts=Decimal("10000.00"),
        ),
        params,
        REF_DATE,
    )

    assert res.aviso_previo_dias_lei_12506 == 90
    assert res.avos_projecao_aviso == 3
    assert res.aviso_previo_indenizado == Decimal("6000.00")
    assert res.decimo_terceiro_avos == 9
    assert res.ferias_proporcionais_avos == 9
    assert res.fgts_multa_aliquota_percentual == Decimal("20.00")
    assert res.fgts_saque_permitido is True
    assert res.fgts_saque_percentual == 80
    assert res.direito_seguro_desemprego is False


def test_rescisao_pedido_demissao_justa_causa_e_termino_prazo() -> None:
    params = load_params(REF_DATE)

    pedido = evaluate_rescisao_clt(
        RescisaoCltInput(
            salario_bruto=Decimal("3000.00"),
            tipo_rescisao="pedido_demissao",
            aviso_previo="nao_cumprido",
            dias_trabalhados_no_mes=10,
            meses_trabalhados_no_ano=5,
            meses_ferias_proporcionais=5,
            saldo_fgts=Decimal("5000.00"),
        ),
        params,
        REF_DATE,
    )
    assert pedido.desconto_aviso_previo == Decimal("3000.00")
    assert pedido.fgts_multa_rescisoria == Decimal("0.00")
    assert pedido.fgts_saque_permitido is False
    assert pedido.direito_seguro_desemprego is False

    jc = evaluate_rescisao_clt(
        RescisaoCltInput(
            salario_bruto=Decimal("3000.00"),
            tipo_rescisao="justa_causa",
            dias_trabalhados_no_mes=10,
            ferias_vencidas_periodos=1,
            meses_trabalhados_no_ano=8,
            meses_ferias_proporcionais=8,
            saldo_fgts=Decimal("5000.00"),
        ),
        params,
        REF_DATE,
    )
    assert jc.decimo_terceiro_avos == 0
    assert jc.decimo_terceiro_proporcional == Decimal("0.00")
    assert jc.ferias_proporcionais_avos == 0
    assert jc.ferias_proporcionais == Decimal("0.00")
    assert jc.ferias_vencidas == Decimal("3000.00")
    assert jc.terco_ferias_vencidas == Decimal("1000.00")
    assert jc.fgts_saque_permitido is False

    prazo = evaluate_rescisao_clt(
        RescisaoCltInput(
            salario_bruto=Decimal("3000.00"),
            tipo_rescisao="termino_contrato_prazo",
            aviso_previo="dispensado",
            dias_trabalhados_no_mes=30,
            meses_trabalhados_no_ano=3,
            meses_ferias_proporcionais=3,
            saldo_fgts=Decimal("1000.00"),
        ),
        params,
        REF_DATE,
    )
    assert prazo.fgts_multa_rescisoria == Decimal("0.00")
    assert prazo.fgts_saque_permitido is True
    assert prazo.fgts_saque_percentual == 100
    assert prazo.direito_seguro_desemprego is False


def test_rescisao_rejeita_pii() -> None:
    with pytest.raises(ValidationError):
        RescisaoCltInput(salario_bruto=Decimal("3000.00"), cpf="12345678900")  # type: ignore[call-arg]
