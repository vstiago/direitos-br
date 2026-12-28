"""Testes unitários e de versionamento do domínio `consumidor` (CDC, ANAC, ANEEL, ANATEL, ANS)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from direitos_br.domains.consumidor import (
    AnacVooInput,
    AnatelTelecomInput,
    AneelEnergiaInput,
    AnsPlanoSaudeInput,
    CdcInput,
    ConsumidorStatus,
    list_consumidor_parameter_versions,
    load_consumidor_params,
    run_anac_voo,
    run_anatel_telecom,
    run_aneel_energia,
    run_ans_plano_saude,
    run_cdc,
)


def _assert_no_double_brl(result: object) -> None:
    dumped = str(result)
    assert "R$ R$" not in dumped


def test_consumidor_params_version_date_routing() -> None:
    versions = list_consumidor_parameter_versions()
    assert [v.version for v in versions] == ["2026-01", "2026-10", "2027-01"]
    assert versions[0].provisional is False
    assert versions[1].provisional is False
    assert versions[2].provisional is True

    pre_813 = load_consumidor_params(date(2026, 6, 15))
    assert pre_813.meta.version == "2026-01"
    assert pre_813.anac.assistencia_comunicacao_ativa is True

    oct_25 = load_consumidor_params(date(2026, 10, 25))
    assert oct_25.meta.version == "2026-01"

    oct_26 = load_consumidor_params(date(2026, 10, 26))
    assert oct_26.meta.version == "2026-10"
    assert oct_26.anac.assistencia_comunicacao_ativa is False
    assert oct_26.anac.reembolso_despesas_excepcional is True

    jan_27 = load_consumidor_params(date(2027, 1, 15))
    assert jan_27.meta.version == "2027-01"
    assert jan_27.meta.provisional is True

    with pytest.raises(ValueError, match="anterior à primeira tabela"):
        load_consumidor_params(date(2025, 12, 31))


def test_cdc_arrependimento_and_jec_routing() -> None:
    ok_res = run_cdc(
        CdcInput(
            tipo_caso="arrependimento",
            compra_fora_estabelecimento=True,
            dias_desde_recebimento_ou_assinatura=5,
            valor_pago=Decimal("1000.00"),
            valor_frete=Decimal("45.50"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert ok_res.status == ConsumidorStatus.DIREITO_CONFIGURADO
    assert ok_res.valor_restituicao_estimado == Decimal("1045.50")
    assert ok_res.juizado_especial.via_recomendada == "jec_sem_advogado"
    assert ok_res.juizado_especial.limite_jec_sem_advogado == Decimal("32420.00")
    assert ok_res.juizado_especial.limite_jec_com_advogado == Decimal("64840.00")
    assert any("49" in c.dispositivo for c in ok_res.citacoes)
    _assert_no_double_brl(ok_res.model_dump())

    expired_res = run_cdc(
        CdcInput(
            tipo_caso="arrependimento",
            compra_fora_estabelecimento=True,
            dias_desde_recebimento_ou_assinatura=9,
            valor_pago=Decimal("500.00"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert expired_res.status == ConsumidorStatus.PRAZO_EXPIRADO_OU_NAO_APLICAVEL
    assert expired_res.valor_restituicao_estimado == Decimal("0.00")

    in_store = run_cdc(
        CdcInput(
            tipo_caso="arrependimento",
            compra_fora_estabelecimento=False,
            dias_desde_recebimento_ou_assinatura=2,
            valor_pago=Decimal("500.00"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert in_store.status == ConsumidorStatus.PRAZO_EXPIRADO_OU_NAO_APLICAVEL

    mid_jec = run_cdc(
        CdcInput(
            tipo_caso="arrependimento",
            compra_fora_estabelecimento=True,
            dias_desde_recebimento_ou_assinatura=2,
            valor_pago=Decimal("40000.00"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert mid_jec.juizado_especial.via_recomendada == "jec_com_advogado"

    high_2027 = run_cdc(
        CdcInput(
            tipo_caso="arrependimento",
            compra_fora_estabelecimento=True,
            dias_desde_recebimento_ou_assinatura=2,
            valor_pago=Decimal("70000.00"),
        ),
        reference_date=date(2027, 1, 15),
    )
    assert high_2027.juizado_especial.salario_minimo_referencia == Decimal("1743.00")
    assert high_2027.juizado_especial.limite_jec_sem_advogado == Decimal("34860.00")
    assert high_2027.juizado_especial.limite_jec_com_advogado == Decimal("69720.00")
    assert high_2027.juizado_especial.via_recomendada == "justica_comum"
    _assert_no_double_brl(high_2027.model_dump())


def test_cdc_vicios_and_cobranca_indevida() -> None:
    reparo_pendente = run_cdc(
        CdcInput(
            tipo_caso="vicio_produto",
            bem_duravel=True,
            dias_desde_recebimento_ou_assinatura=120,
            garantia_contratual_dias=275,
            dias_em_reparo=15,
            valor_pago=Decimal("2500.00"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert reparo_pendente.prazo_garantia_total_dias == 365
    assert reparo_pendente.status == ConsumidorStatus.PENDENTE_PRAZO_FORNECEDOR

    estouro_30d = run_cdc(
        CdcInput(
            tipo_caso="vicio_produto",
            bem_duravel=True,
            dias_desde_recebimento_ou_assinatura=40,
            dias_em_reparo=31,
            valor_pago=Decimal("2500.00"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert estouro_30d.status == ConsumidorStatus.DIREITO_CONFIGURADO
    assert estouro_30d.valor_restituicao_estimado == Decimal("2500.00")

    essencial = run_cdc(
        CdcInput(
            tipo_caso="vicio_produto",
            vicio_oculto=True,
            dias_desde_constatacao_vicio=10,
            produto_essencial=True,
            dias_em_reparo=1,
            valor_pago=Decimal("3200.00"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert essencial.status == ConsumidorStatus.DIREITO_CONFIGURADO

    servico = run_cdc(
        CdcInput(
            tipo_caso="vicio_servico",
            bem_duravel=False,
            dias_desde_recebimento_ou_assinatura=20,
            valor_pago=Decimal("600.00"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert servico.status == ConsumidorStatus.DIREITO_CONFIGURADO
    assert servico.valor_restituicao_estimado == Decimal("600.00")

    dobro = run_cdc(
        CdcInput(
            tipo_caso="cobranca_indevida",
            valor_cobrado_indevidamente=Decimal("180.00"),
            ja_pagou_cobranca_indevida=True,
            engano_justificavel=False,
            servico_nao_solicitado=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert dobro.status == ConsumidorStatus.DIREITO_CONFIGURADO
    assert dobro.devolucao_em_dobro is True
    assert dobro.valor_restituicao_estimado == Decimal("360.00")
    assert any("39" in c.dispositivo for c in dobro.citacoes)

    simples = run_cdc(
        CdcInput(
            tipo_caso="cobranca_indevida",
            valor_cobrado_indevidamente=Decimal("180.00"),
            ja_pagou_cobranca_indevida=True,
            engano_justificavel=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert simples.status == ConsumidorStatus.ELEGIVEL_COM_RESSALVAS
    assert simples.devolucao_em_dobro is False
    assert simples.valor_restituicao_estimado == Decimal("180.00")

    nao_pago = run_cdc(
        CdcInput(
            tipo_caso="cobranca_indevida",
            valor_cobrado_indevidamente=Decimal("180.00"),
            ja_pagou_cobranca_indevida=False,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert nao_pago.status == ConsumidorStatus.DIREITO_CONFIGURADO
    assert nao_pago.devolucao_em_dobro is False
    assert nao_pago.valor_restituicao_estimado == Decimal("0.00")


def test_anac_res400_and_813_2026_transition() -> None:
    pre_813_1h = run_anac_voo(
        AnacVooInput(
            tipo_ocorrencia="atraso",
            horas_espera=Decimal("1.5"),
            valor_passagem=Decimal("900.00"),
        ),
        reference_date=date(2026, 6, 15),
    )
    assert pre_813_1h.versao_regras_anac == "res_400_2016_pre_813"
    assert pre_813_1h.status == ConsumidorStatus.DIREITO_CONFIGURADO
    assert len(pre_813_1h.assistencia_material) == 1
    assert "comunicação" in pre_813_1h.assistencia_material[0].lower()

    pos_813_1h = run_anac_voo(
        AnacVooInput(
            tipo_ocorrencia="atraso",
            horas_espera=Decimal("1.5"),
            valor_passagem=Decimal("900.00"),
        ),
        reference_date=date(2026, 10, 26),
    )
    assert pos_813_1h.versao_regras_anac == "res_400_pos_813_2026"
    assert pos_813_1h.assistencia_material == []
    assert pos_813_1h.status == ConsumidorStatus.PENDENTE_PRAZO_FORNECEDOR

    pos_813_5h_clima = run_anac_voo(
        AnacVooInput(
            tipo_ocorrencia="atraso",
            horas_espera=Decimal("5.0"),
            necessita_pernoite=True,
            no_domicilio=False,
            forca_maior_ou_clima=True,
            valor_passagem=Decimal("1200.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert pos_813_5h_clima.status == ConsumidorStatus.ELEGIVEL_COM_RESSALVAS
    assert len(pos_813_5h_clima.assistencia_material) == 2
    assert len(pos_813_5h_clima.alternativas_disponiveis) == 3
    assert pos_813_5h_clima.reembolso_estimado_brl == Decimal("1200.00")

    pretericao_intl = run_anac_voo(
        AnacVooInput(
            tipo_ocorrencia="pretericao",
            tipo_voo="internacional",
            cotacao_des_brl=Decimal("7.50"),
            valor_passagem=Decimal("4500.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert pretericao_intl.compensacao_pretericao_des == 500
    assert pretericao_intl.compensacao_pretericao_brl == Decimal("3750.00")
    assert pretericao_intl.limite_bagagem_des == 1519

    desistencia = run_anac_voo(
        AnacVooInput(
            tipo_ocorrencia="desistencia_24h",
            horas_desde_compra=Decimal("12.0"),
            dias_antecedencia_compra=10,
            valor_passagem=Decimal("850.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert desistencia.status == ConsumidorStatus.DIREITO_CONFIGURADO
    assert desistencia.reembolso_estimado_brl == Decimal("850.00")

    bag_intl = run_anac_voo(
        AnacVooInput(
            tipo_ocorrencia="bagagem_extraviada",
            tipo_voo="internacional",
            dias_bagagem_extraviada=22,
            despesas_emergenciais_bagagem=Decimal("800.00"),
            cotacao_des_brl=Decimal("7.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert bag_intl.limite_bagagem_des == 1519
    assert bag_intl.limite_bagagem_brl == Decimal("10633.00")
    _assert_no_double_brl(bag_intl.model_dump())


def test_aneel_ren1000_pid_outages_and_reconnection() -> None:
    pid_rapido = run_aneel_energia(
        AneelEnergiaInput(
            tipo_ocorrencia="dano_eletrico_pid",
            dias_desde_dano=12,
            equipamento_refrigeracao_ou_medicamento=True,
            valor_estimado_dano=Decimal("3400.00"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert pid_rapido.status == ConsumidorStatus.DIREITO_CONFIGURADO
    assert pid_rapido.prazo_vistoria_quantidade == 1
    assert pid_rapido.prazo_vistoria_unidade == "dias_uteis"
    assert pid_rapido.prazo_resposta_dias == 15
    assert pid_rapido.prazo_ressarcimento_dias == 20
    _assert_no_double_brl(pid_rapido.model_dump())

    pid_lento = run_aneel_energia(
        AneelEnergiaInput(
            tipo_ocorrencia="dano_eletrico_pid",
            dias_desde_dano=120,
            equipamento_refrigeracao_ou_medicamento=False,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert pid_lento.prazo_vistoria_quantidade == 10
    assert pid_lento.prazo_vistoria_unidade == "dias_corridos"
    assert pid_lento.prazo_resposta_dias == 30

    emerg_urbana = run_aneel_energia(
        AneelEnergiaInput(
            tipo_ocorrencia="interrupcao_continuidade",
            zona="urbana",
            horas_sem_energia=Decimal("26.0"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert emerg_urbana.compensacao_fatura_cabivel is True
    assert emerg_urbana.status == ConsumidorStatus.DIREITO_CONFIGURADO

    externa = run_aneel_energia(
        AneelEnergiaInput(
            tipo_ocorrencia="interrupcao_continuidade",
            zona="urbana",
            horas_sem_energia=Decimal("30.0"),
            origem_externa_distribuicao=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert externa.compensacao_fatura_cabivel is False
    assert externa.status == ConsumidorStatus.PRAZO_EXPIRADO_OU_NAO_APLICAVEL

    corte = run_aneel_energia(
        AneelEnergiaInput(tipo_ocorrencia="corte_indevido"),
        reference_date=date(2026, 10, 15),
    )
    assert corte.prazo_religacao_horas == 4
    assert corte.religacao_gratuita is True
    assert corte.compensacao_fatura_cabivel is True


def test_anatel_novo_rgc_rules() -> None:
    contestacao_nao_paga = run_anatel_telecom(
        AnatelTelecomInput(
            tipo_ocorrencia="contestacao_fatura",
            dias_desde_cobranca=45,
            valor_contestado=Decimal("120.00"),
            ja_pagou_valor_contestado=False,
            dias_sem_resposta_contestacao=35,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert contestacao_nao_paga.status == ConsumidorStatus.DIREITO_CONFIGURADO
    assert contestacao_nao_paga.suspensao_cobranca_valor_contestado is True

    contestacao_paga = run_anatel_telecom(
        AnatelTelecomInput(
            tipo_ocorrencia="contestacao_fatura",
            dias_desde_cobranca=100,
            valor_contestado=Decimal("150.00"),
            ja_pagou_valor_contestado=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert contestacao_paga.devolucao_em_dobro is True
    assert contestacao_paga.valor_restituicao_estimado == Decimal("300.00")

    canc_digital = run_anatel_telecom(
        AnatelTelecomInput(
            tipo_ocorrencia="cancelamento",
            canal_cancelamento="sem_atendente_digital",
            em_fidelidade=True,
            meses_fidelidade_total=12,
            meses_restantes_fidelidade=3,
            valor_multa_fidelidade_integral=Decimal("400.00"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert canc_digital.efeito_cancelamento_imediato is False
    assert canc_digital.prazo_cancelamento_dias_uteis == 2
    assert canc_digital.multa_fidelidade_proporcional == Decimal("100.00")

    canc_falha = run_anatel_telecom(
        AnatelTelecomInput(
            tipo_ocorrencia="cancelamento",
            canal_cancelamento="com_atendente",
            em_fidelidade=True,
            meses_fidelidade_total=12,
            meses_restantes_fidelidade=6,
            valor_multa_fidelidade_integral=Decimal("500.00"),
            descumprimento_operadora_ou_aumento_indevido=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert canc_falha.efeito_cancelamento_imediato is True
    assert canc_falha.multa_fidelidade_proporcional == Decimal("0.00")

    interrupcao = run_anatel_telecom(
        AnatelTelecomInput(
            tipo_ocorrencia="interrupcao_servico",
            horas_sem_servico=Decimal("72.0"),
            valor_mensal_plano=Decimal("100.00"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert interrupcao.desconto_interrupcao_estimado == Decimal("10.00")

    suspensao = run_anatel_telecom(
        AnatelTelecomInput(
            tipo_ocorrencia="suspensao_indevida",
            recebeu_aviso_previo_15d=True,
            havia_contestacao_aberta=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert suspensao.status == ConsumidorStatus.DIREITO_CONFIGURADO
    _assert_no_double_brl(suspensao.model_dump())


@pytest.mark.parametrize(
    "categoria,expected_days,expected_rn623",
    [
        ("urgencia_emergencia", 0, 0),
        ("laboratorio_analises_clinicas", 3, 5),
        ("consulta_basica", 7, 5),
        ("consulta_odontologica", 7, 5),
        ("terapias_multidisciplinares", 10, 5),
        ("exames_diagnostico_terapia_ambulatorial", 10, 5),
        ("hospital_dia", 10, 5),
        ("consulta_especialidade", 14, 5),
        ("procedimento_alta_complexidade", 21, 10),
        ("internacao_eletiva", 21, 10),
    ],
)
def test_ans_rn566_and_rn623_wait_times(
    categoria: str,
    expected_days: int,
    expected_rn623: int,
) -> None:
    res = run_ans_plano_saude(
        AnsPlanoSaudeInput(
            tipo_demanda="prazo_atendimento",
            categoria_atendimento=categoria,  # type: ignore[arg-type]
            dias_uteis_espera=expected_days + 1,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert res.prazo_maximo_atendimento_dias_uteis == expected_days
    assert res.prazo_resposta_rn623_dias_uteis == expected_rn623
    assert res.prazo_atendimento_excedido is True
    assert res.status == ConsumidorStatus.DIREITO_CONFIGURADO


def test_ans_adi7265_extra_rol_criteria() -> None:
    full_adi = run_ans_plano_saude(
        AnsPlanoSaudeInput(
            tipo_demanda="negativa_fora_do_rol",
            categoria_atendimento="procedimento_alta_complexidade",
            valor_procedimento_ou_reembolso=Decimal("25000.00"),
        ),
        reference_date=date(2026, 10, 15),
    )
    assert full_adi.criterios_adi7265_atendidos == 5
    assert full_adi.criterios_adi7265_pendentes == []
    assert full_adi.status == ConsumidorStatus.ELEGIVEL_COM_RESSALVAS
    assert full_adi.juizado_especial.via_recomendada == "jec_sem_advogado"

    missing_adi = run_ans_plano_saude(
        AnsPlanoSaudeInput(
            tipo_demanda="negativa_fora_do_rol",
            evidencia_cientifica_alto_nivel=False,
            registro_anvisa=False,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert missing_adi.criterios_adi7265_atendidos == 3
    assert len(missing_adi.criterios_adi7265_pendentes) == 2
    assert missing_adi.status == ConsumidorStatus.PRAZO_EXPIRADO_OU_NAO_APLICAVEL


@pytest.mark.parametrize(
    "model_cls,base_kwargs,pii_key",
    [
        (CdcInput, {"tipo_caso": "arrependimento"}, "cpf"),
        (AnacVooInput, {"tipo_ocorrencia": "atraso"}, "codigo_reserva"),
        (AnacVooInput, {"tipo_ocorrencia": "atraso"}, "localizador"),
        (AnacVooInput, {"tipo_ocorrencia": "atraso"}, "pnr"),
        (AneelEnergiaInput, {"tipo_ocorrencia": "corte_indevido"}, "unidade_consumidora"),
        (AnatelTelecomInput, {"tipo_ocorrencia": "cancelamento"}, "numero_protocolo"),
        (AnsPlanoSaudeInput, {"tipo_demanda": "prazo_atendimento"}, "numero_carteirinha"),
    ],
)
def test_consumidor_inputs_enforce_zero_pii(
    model_cls: type[
        CdcInput | AnacVooInput | AneelEnergiaInput | AnatelTelecomInput | AnsPlanoSaudeInput
    ],
    base_kwargs: dict[str, object],
    pii_key: str,
) -> None:
    payload = {**base_kwargs, pii_key: "VALOR-PII-SENSIVEL"}
    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        model_cls.model_validate(payload)
