"""Testes unitários de Contratos Imobiliários (Lei do Inquilinato e Lei do Distrato)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from direitos_br.engine import run_distrato_imovel, run_inquilinato
from direitos_br.models import DistratoImovelInput, InquilinatoInput

REF_2026_11 = date(2026, 11, 1)

V022_PII_KEYS: tuple[str, ...] = (
    "matricula_imovel",
    "inscricao_imobiliaria",
    "iptu_numero",
    "nome_locador",
    "nome_locatario",
    "nome_fiador",
    "creci",
    "numero_creci",
    "esocial_codigo",
    "codigo_acesso_esocial",
    "numero_dae",
    "nis_empregado",
)


def test_inquilinato_multa_proporcional_e_isencoes() -> None:
    prop = run_inquilinato(
        InquilinatoInput(
            cenario="rescisao_multa_proporcional",
            valor_aluguel=Decimal("2500.00"),
            prazo_contrato_meses=30,
            meses_cumpridos=12,
            multa_contratual_alugueis=Decimal("3.00"),
        ),
        reference_date=REF_2026_11,
    )
    assert prop.meses_restantes == 18
    assert prop.multa_integral_contrato == Decimal("7500.00")
    assert prop.multa_proporcional_devida == Decimal("4500.00")
    assert prop.isento_multa_lei_8245 is False
    assert prop.status == "direito_configurado"
    assert prop.cabe_jec_sem_advogado is True
    assert len(prop.citacoes) >= 1

    transf = run_inquilinato(
        InquilinatoInput(
            cenario="rescisao_multa_proporcional",
            valor_aluguel=Decimal("2500.00"),
            prazo_contrato_meses=30,
            meses_cumpridos=6,
            transferencia_empregador_com_aviso_30d=True,
        ),
        reference_date=REF_2026_11,
    )
    assert transf.isento_multa_lei_8245 is True
    assert transf.multa_proporcional_devida == Decimal("0.00")

    indet = run_inquilinato(
        InquilinatoInput(
            cenario="rescisao_multa_proporcional",
            valor_aluguel=Decimal("2500.00"),
            prazo_contrato_meses=30,
            meses_cumpridos=12,
            contrato_prazo_indeterminado=True,
        ),
        reference_date=REF_2026_11,
    )
    assert indet.meses_restantes == 0
    assert indet.isento_multa_lei_8245 is True
    assert indet.multa_proporcional_devida == Decimal("0.00")


def test_inquilinato_garantias_despesas_e_retomada() -> None:
    abuso = run_inquilinato(
        InquilinatoInput(
            cenario="garantia_caucao",
            valor_aluguel=Decimal("2000.00"),
            numero_garantias_exigidas=2,
            caucao_dinheiro_meses=Decimal("4.00"),
        ),
        reference_date=REF_2026_11,
    )
    assert abuso.teto_caucao_dinheiro == Decimal("6000.00")
    assert abuso.caucao_cobrada == Decimal("8000.00")
    assert abuso.excesso_caucao_dinheiro == Decimal("2000.00")
    assert abuso.garantia_irregular is True
    assert abuso.status == "alerta_irregularidade"

    extraord = run_inquilinato(
        InquilinatoInput(
            cenario="despesas_condominio",
            tipo_despesa="extraordinaria_obra_estrutura_fundo_reserva",
            valor_despesa_questionada=Decimal("1200.00"),
        ),
        reference_date=REF_2026_11,
    )
    assert extraord.responsavel_despesa == "locador"
    assert extraord.status == "alerta_irregularidade"

    iptu_prev = run_inquilinato(
        InquilinatoInput(
            cenario="despesas_condominio",
            tipo_despesa="iptu_previsto_em_contrato",
            valor_despesa_questionada=Decimal("300.00"),
        ),
        reference_date=REF_2026_11,
    )
    assert iptu_prev.responsavel_despesa == "locatario"
    assert iptu_prev.status == "informativo"

    curto = run_inquilinato(
        InquilinatoInput(
            cenario="prazo_retomada_despejo",
            prazo_contrato_meses=12,
            meses_cumpridos=12,
        ),
        reference_date=REF_2026_11,
    )
    assert curto.denuncia_vazia_permitida is False
    assert curto.status == "direito_configurado"

    trinta_m = run_inquilinato(
        InquilinatoInput(
            cenario="prazo_retomada_despejo",
            prazo_contrato_meses=30,
            meses_cumpridos=30,
        ),
        reference_date=REF_2026_11,
    )
    assert trinta_m.denuncia_vazia_permitida is True


def test_distrato_imovel_arrependimento_atraso_e_desistencia() -> None:
    arrep = run_distrato_imovel(
        DistratoImovelInput(
            motivo_rescisao="arrependimento_estande_7d",
            valor_efetivamente_pago=Decimal("50000.00"),
        ),
        reference_date=REF_2026_11,
    )
    assert arrep.valor_a_restituir_estimado == Decimal("50000.00")
    assert arrep.prazo_devolucao_dias == 7
    assert arrep.status == "direito_configurado"

    tol = run_distrato_imovel(
        DistratoImovelInput(
            motivo_rescisao="atraso_obra_construtora",
            valor_efetivamente_pago=Decimal("100000.00"),
            dias_atraso_obra=150,
        ),
        reference_date=REF_2026_11,
    )
    assert tol.status == "tolerancia_em_curso"
    assert tol.dias_atraso_alem_tolerancia == 0
    assert tol.indenizacao_atraso_estimada == Decimal("0.00")

    atraso_desfazer = run_distrato_imovel(
        DistratoImovelInput(
            motivo_rescisao="atraso_obra_construtora",
            valor_efetivamente_pago=Decimal("100000.00"),
            dias_atraso_obra=240,
            opcao_comprador_atraso="desfazer_contrato",
        ),
        reference_date=REF_2026_11,
    )
    assert atraso_desfazer.dias_atraso_alem_tolerancia == 60
    assert atraso_desfazer.indenizacao_atraso_estimada == Decimal("2000.00")
    assert atraso_desfazer.valor_a_restituir_estimado == Decimal("100000.00")
    assert atraso_desfazer.prazo_devolucao_dias == 60

    atraso_manter = run_distrato_imovel(
        DistratoImovelInput(
            motivo_rescisao="atraso_obra_construtora",
            valor_efetivamente_pago=Decimal("100000.00"),
            dias_atraso_obra=240,
            opcao_comprador_atraso="manter_contrato_indenizacao",
        ),
        reference_date=REF_2026_11,
    )
    assert atraso_manter.valor_a_restituir_estimado == Decimal("0.00")
    assert atraso_manter.indenizacao_atraso_estimada == Decimal("2000.00")

    sem_afet = run_distrato_imovel(
        DistratoImovelInput(
            tipo_empreendimento="incorporacao_sem_afetacao",
            motivo_rescisao="desistencia_comprador",
            valor_total_contrato=Decimal("400000.00"),
            valor_efetivamente_pago=Decimal("100000.00"),
            percentual_multa_contratual=Decimal("40.00"),
        ),
        reference_date=REF_2026_11,
    )
    assert sem_afet.teto_retencao_legal_pct == Decimal("25.00")
    assert sem_afet.multa_contratual_excede_teto is True
    assert sem_afet.status == "alerta_abusividade"
    assert sem_afet.multa_retida_teto_legal == Decimal("25000.00")
    assert sem_afet.valor_a_restituir_estimado == Decimal("75000.00")
    assert sem_afet.prazo_devolucao_dias == 180

    com_afet_rev = run_distrato_imovel(
        DistratoImovelInput(
            tipo_empreendimento="incorporacao_com_afetacao",
            motivo_rescisao="desistencia_comprador",
            valor_total_contrato=Decimal("450000.00"),
            valor_efetivamente_pago=Decimal("100000.00"),
            comissao_corretagem_destacada=Decimal("10000.00"),
            percentual_multa_contratual=Decimal("50.00"),
            unidade_revendida=True,
        ),
        reference_date=REF_2026_11,
    )
    assert com_afet_rev.teto_retencao_legal_pct == Decimal("50.00")
    assert com_afet_rev.multa_contratual_excede_teto is False
    assert com_afet_rev.multa_retida_teto_legal == Decimal("50000.00")
    assert com_afet_rev.corretagem_descontada == Decimal("10000.00")
    assert com_afet_rev.valor_a_restituir_estimado == Decimal("40000.00")
    assert com_afet_rev.prazo_devolucao_dias == 30

    lote = run_distrato_imovel(
        DistratoImovelInput(
            tipo_empreendimento="loteamento",
            motivo_rescisao="desistencia_comprador",
            valor_total_contrato=Decimal("150000.00"),
            valor_efetivamente_pago=Decimal("45000.00"),
            percentual_multa_contratual=Decimal("15.00"),
            houve_entrega_chaves_fruicao=True,
            meses_fruicao=6,
        ),
        reference_date=REF_2026_11,
    )
    assert lote.teto_retencao_legal_pct == Decimal("10.00")
    assert lote.multa_contratual_excede_teto is True
    assert lote.multa_retida_teto_legal == Decimal("15000.00")
    assert lote.taxa_fruicao_estimada == Decimal("6750.00")
    assert lote.total_retido_estimado == Decimal("21750.00")
    assert lote.valor_a_restituir_estimado == Decimal("23250.00")
    assert lote.prazo_devolucao_dias == 180


@pytest.mark.parametrize(
    "pii_key",
    V022_PII_KEYS,
)
def test_imobiliario_inputs_reject_v022_pii_keys(pii_key: str) -> None:
    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        InquilinatoInput.model_validate({"valor_aluguel": "2000.00", pii_key: "SENSITIVE"})
    with pytest.raises(ValidationError, match=r"(?i)zero-pii"):
        DistratoImovelInput.model_validate(
            {"valor_efetivamente_pago": "50000.00", pii_key: "SENSITIVE"}
        )
