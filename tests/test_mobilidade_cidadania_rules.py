"""Testes unitários e Zero-PII para Mobilidade (ANTT), Trânsito (CTB) e Prioridades/Meia."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from direitos_br.models import (
    OnibusAnttInput,
    PrioridadesMeiaEntradaInput,
    TransitoCtbInput,
)
from direitos_br.params import load_params
from direitos_br.rules.mobilidade_cidadania import (
    evaluate_onibus_antt,
    evaluate_prioridades_meia_entrada,
    evaluate_transito_ctb,
)

V023_PII_KEYS: tuple[str, ...] = (
    "cnh",
    "registro_cnh",
    "ait",
    "auto_infracao",
    "numero_ait",
    "bilhete_onibus",
    "localizador_onibus",
    "numero_cie",
    "numero_ciptea",
    "comprovante_doacao_numero",
)


def test_onibus_antt_gratuidades_cancelamento_atraso_bagagem() -> None:
    ref = date(2026, 11, 1)
    params = load_params(ref)

    idoso_livre = evaluate_onibus_antt(
        OnibusAnttInput(
            cenario="gratuidade_desconto",
            perfil_passageiro="idoso_60_mais",
            idade_anos=67,
            renda_referencia_mensal=Decimal("1621.00"),
            valor_tarifa=Decimal("220.00"),
        ),
        params,
        ref,
    )
    assert idoso_livre.direito_gratuidade_integral is True
    assert idoso_livre.percentual_desconto_aplicavel == Decimal("100.00")
    assert idoso_livre.valor_passagem_estimado == Decimal("0.00")

    idoso_meia = evaluate_onibus_antt(
        OnibusAnttInput(
            cenario="gratuidade_desconto",
            perfil_passageiro="idoso_60_mais",
            idade_anos=67,
            renda_referencia_mensal=Decimal("1621.00"),
            vagas_gratuitas_esgotadas=True,
            valor_tarifa=Decimal("220.00"),
        ),
        params,
        ref,
    )
    assert idoso_meia.direito_gratuidade_integral is False
    assert idoso_meia.direito_desconto_50_pct is True
    assert idoso_meia.valor_passagem_estimado == Decimal("110.00")

    jovem = evaluate_onibus_antt(
        OnibusAnttInput(
            perfil_passageiro="id_jovem",
            idade_anos=21,
            cadunico_ativo=True,
            renda_referencia_mensal=Decimal("2500.00"),
        ),
        params,
        ref,
    )
    assert jovem.direito_gratuidade_integral is True

    pcd_pl = evaluate_onibus_antt(
        OnibusAnttInput(
            perfil_passageiro="pcd_passe_livre",
            cadunico_ativo=True,
            renda_referencia_mensal=Decimal("1621.00"),
        ),
        params,
        ref,
    )
    assert pcd_pl.direito_gratuidade_integral is True

    crianca = evaluate_onibus_antt(
        OnibusAnttInput(perfil_passageiro="crianca_ate_5", idade_anos=4),
        params,
        ref,
    )
    assert crianca.direito_gratuidade_integral is True

    canc_ok = evaluate_onibus_antt(
        OnibusAnttInput(
            cenario="cancelamento_remarcacao",
            valor_tarifa=Decimal("200.00"),
            horas_antes_embarque=Decimal("4.0"),
        ),
        params,
        ref,
    )
    assert canc_ok.pode_cancelar_com_reembolso is True
    assert canc_ok.multa_maxima_pct == Decimal("5.00")
    assert canc_ok.valor_multa_maxima == Decimal("10.00")
    assert canc_ok.valor_reembolso_estimado == Decimal("190.00")
    assert canc_ok.validade_bilhete_meses == 12

    canc_cdc = evaluate_onibus_antt(
        OnibusAnttInput(
            cenario="cancelamento_remarcacao",
            valor_tarifa=Decimal("200.00"),
            horas_antes_embarque=Decimal("4.0"),
            compra_online_ate_7d=True,
        ),
        params,
        ref,
    )
    assert canc_cdc.multa_maxima_pct == Decimal("0.00")
    assert canc_cdc.valor_reembolso_estimado == Decimal("200.00")

    canc_tarde = evaluate_onibus_antt(
        OnibusAnttInput(
            cenario="cancelamento_remarcacao",
            valor_tarifa=Decimal("200.00"),
            horas_antes_embarque=Decimal("1.0"),
        ),
        params,
        ref,
    )
    assert canc_tarde.pode_cancelar_com_reembolso is False
    assert canc_tarde.multa_maxima_pct == Decimal("20.00")
    assert canc_tarde.valor_reembolso_estimado == Decimal("0.00")

    atraso_2h = evaluate_onibus_antt(
        OnibusAnttInput(cenario="atraso_interrupcao", horas_atraso=Decimal("1.5")),
        params,
        ref,
    )
    assert atraso_2h.direito_reacomodacao_ou_reembolso is True
    assert atraso_2h.direito_alimentacao is False

    atraso_pernoite = evaluate_onibus_antt(
        OnibusAnttInput(
            cenario="atraso_interrupcao",
            horas_atraso=Decimal("4.0"),
            pernoite_necessario=True,
        ),
        params,
        ref,
    )
    assert atraso_pernoite.direito_alimentacao is True
    assert atraso_pernoite.direito_hospedagem is True

    bag_parcial = evaluate_onibus_antt(
        OnibusAnttInput(
            cenario="bagagem",
            valor_tarifa=Decimal("200.00"),
            peso_bagageiro_kg=Decimal("36.5"),
            peso_porta_embrulhos_kg=Decimal("6.0"),
            ocorrencia_bagagem="dano_parcial",
            equipamento_locomocao_pcd=True,
        ),
        params,
        ref,
    )
    assert bag_parcial.excesso_bagagem_kg == 6
    assert bag_parcial.valor_excesso_bagagem == Decimal("6.00")
    assert bag_parcial.teto_indenizacao_bagagem_antt == Decimal("876.92")
    assert bag_parcial.valor_indenizacao_referencia == Decimal("876.92")
    assert len(bag_parcial.alertas) >= 2

    bag_decl = evaluate_onibus_antt(
        OnibusAnttInput(
            cenario="bagagem",
            ocorrencia_bagagem="dano_integral_extravio",
            valor_bagagem_declarado=Decimal("5000.00"),
        ),
        params,
        ref,
    )
    assert bag_decl.teto_indenizacao_bagagem_antt == Decimal("2923.08")
    assert bag_decl.valor_indenizacao_referencia == Decimal("5000.00")


def test_transito_ctb_multas_tetos_art267_ppd_ear_decadencia() -> None:
    ref = date(2026, 11, 1)
    params = load_params(ref)

    fator_nao_grav = evaluate_transito_ctb(
        TransitoCtbInput(
            gravidade_infracao="media",
            fator_multiplicador=5,
            sem_outras_infracoes_12m=True,
        ),
        params,
        ref,
    )
    assert fator_nao_grav.fator_multiplicador_aplicado == 1
    assert fator_nao_grav.valor_multa_cheio == Decimal("130.16")
    assert fator_nao_grav.valor_com_desconto_20 == Decimal("104.13")
    assert fator_nao_grav.valor_com_desconto_40_sne == Decimal("78.10")
    assert fator_nao_grav.elegivel_advertencia_obrigatoria_art267 is True
    assert fator_nao_grav.estrategia_recomendada == "conversao_advertencia_art267"

    grav_10x = evaluate_transito_ctb(
        TransitoCtbInput(
            gravidade_infracao="gravissima",
            fator_multiplicador=10,
            infracao_autossuspensiva=True,
            qtd_gravissimas_12m=1,
            pontos_acumulados_12m=14,
        ),
        params,
        ref,
    )
    assert grav_10x.fator_multiplicador_aplicado == 10
    assert grav_10x.valor_multa_cheio == Decimal("2934.70")
    assert grav_10x.teto_pontos_cnh == 20
    assert grav_10x.pontos_apos_infracao == 21
    assert grav_10x.margem_pontos_restante == 0
    assert grav_10x.risco_suspensao_cnh is True
    assert grav_10x.estrategia_recomendada == "defesa_ou_recurso_preservar_cnh"
    assert any("ATENCAO SNE 40%" in a for a in grav_10x.alertas)

    ear_35 = evaluate_transito_ctb(
        TransitoCtbInput(
            gravidade_infracao="grave",
            exerce_atividade_remunerada_ear=True,
            pontos_acumulados_12m=30,
        ),
        params,
        ref,
    )
    assert ear_35.teto_pontos_cnh == 40
    assert ear_35.elegivel_reciclagem_preventiva_ear is True
    assert ear_35.estrategia_recomendada == "reciclagem_preventiva_ear"

    ppd = evaluate_transito_ctb(
        TransitoCtbInput(
            gravidade_infracao="media",
            cnh_provisoria_ppd=True,
            qtd_medias_12m=1,
        ),
        params,
        ref,
    )
    assert ppd.risco_perda_ppd is True

    decad_np = evaluate_transito_ctb(
        TransitoCtbInput(
            gravidade_infracao="grave",
            apresentou_defesa_previa=True,
            dias_expedicao_na=25,
            dias_expedicao_np=370,
        ),
        params,
        ref,
    )
    assert decad_np.prazo_limite_np_dias == 360
    assert decad_np.decadencia_notificacao_autuacao is False
    assert decad_np.decadencia_notificacao_penalidade is True
    assert decad_np.estrategia_recomendada == "arquivamento_decadencia"


def test_prioridades_meia_entrada_superprioridade_cota_e_tramitacao() -> None:
    ref = date(2026, 11, 1)
    params = load_params(ref)

    super80 = evaluate_prioridades_meia_entrada(
        PrioridadesMeiaEntradaInput(
            idade_anos=82,
            doenca_grave_lei_7713=True,
            valor_ingresso_inteira=Decimal("120.00"),
        ),
        params,
        ref,
    )
    assert super80.nivel_prioridade_presencial == "superprioridade_80_mais"
    assert super80.tem_superprioridade_80_mais is True
    assert super80.sujeito_cota_40_pct is False
    assert super80.valor_meia_entrada == Decimal("60.00")
    assert super80.transporte_urbano_gratuito_federal is True
    assert super80.direito_vaga_estacionamento_especial is True
    assert super80.tem_prioridade_processual_judicial is True
    assert super80.tem_prioridade_administrativa_federal is True

    tea_acomp = evaluate_prioridades_meia_entrada(
        PrioridadesMeiaEntradaInput(
            idade_anos=10,
            tea_autismo=True,
            precisa_acompanhante=True,
            valor_ingresso_inteira=Decimal("100.00"),
        ),
        params,
        ref,
    )
    assert tea_acomp.nivel_prioridade_presencial == "prioridade_legal_caput"
    assert tea_acomp.meia_entrada_acompanhante is True
    assert tea_acomp.sujeito_cota_40_pct is True
    assert tea_acomp.valor_total_com_acompanhante == Decimal("100.00")
    assert tea_acomp.tipo_credencial_estacionamento == "PcD / TEA (2% vagas · app CDT)"

    doador_ok = evaluate_prioridades_meia_entrada(
        PrioridadesMeiaEntradaInput(
            idade_anos=25,
            doador_sangue=True,
            dias_desde_doacao_sangue=90,
            estudante_com_cie=True,
        ),
        params,
        ref,
    )
    assert doador_ok.doador_sangue_comprovante_valido is True
    assert doador_ok.nivel_prioridade_presencial == "prioridade_doador_sangue"
    assert doador_ok.elegivel_meia_entrada_federal is True

    doador_exp = evaluate_prioridades_meia_entrada(
        PrioridadesMeiaEntradaInput(
            idade_anos=35,
            doador_sangue=True,
            dias_desde_doacao_sangue=150,
            vitima_violencia_domestica=True,
        ),
        params,
        ref,
    )
    assert doador_exp.doador_sangue_comprovante_valido is False
    assert doador_exp.nivel_prioridade_presencial == "fila_comum"
    assert doador_exp.tem_prioridade_processual_judicial is True
    assert doador_exp.tem_prioridade_administrativa_federal is False


@pytest.mark.parametrize("pii_key", V023_PII_KEYS)
def test_v023_models_reject_pii_and_extra_fields(pii_key: str) -> None:
    payload: dict[str, Any] = {pii_key: "VALOR_SENSIVEL"}
    with pytest.raises(ValidationError):
        OnibusAnttInput(**payload)
    with pytest.raises(ValidationError):
        TransitoCtbInput(**payload)
    with pytest.raises(ValidationError):
        PrioridadesMeiaEntradaInput(**payload)

    with pytest.raises(ValidationError):
        OnibusAnttInput(campo_desconhecido="x")  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        TransitoCtbInput(campo_desconhecido="x")  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        PrioridadesMeiaEntradaInput(campo_desconhecido="x")  # type: ignore[call-arg]
