"""Testes unitários para Auxílio por Incapacidade Temporária, Salário-Maternidade e Pensão."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from direitos_br.models import (
    IncapacidadeTemporariaInput,
    PensaoMorteInput,
    SalarioMaternidadeInput,
)
from direitos_br.params import load_params
from direitos_br.rules.inss_beneficios import (
    evaluate_incapacidade_temporaria,
    evaluate_pensao_morte,
    evaluate_salario_maternidade,
)


def test_incapacidade_temporaria_regras_trava_e_acidente() -> None:
    params = load_params(date(2026, 10, 15))

    # CLT afastamento 45d (15d empresa + 30d INSS), média 4.000 -> 91% = 3.640,00
    clt = evaluate_incapacidade_temporaria(
        IncapacidadeTemporariaInput(
            media_salarios_contribuicao=Decimal("4000.00"),
            dias_afastamento=45,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert clt.elegivel is True
    assert clt.rmi_91_porcento == Decimal("3640.00")
    assert clt.rmi_mensal == Decimal("3640.00")
    assert clt.dias_pagos_empregador == 15
    assert clt.dias_pagos_inss == 30
    assert clt.valor_estimado_inss_periodo == Decimal("3640.00")

    # Trava do art. 29 § 10 (média dos 12 últimos menor que 91%) + MEI dia 1 INSS
    trava = evaluate_incapacidade_temporaria(
        IncapacidadeTemporariaInput(
            media_salarios_contribuicao=Decimal("5000.00"),
            media_ultimos_12_salarios=Decimal("4000.00"),
            categoria_segurado="contribuinte_individual_mei",
            dias_afastamento=30,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert trava.elegivel is True
    assert trava.rmi_91_porcento == Decimal("4550.00")
    assert trava.limitado_media_ultimos_12 is True
    assert trava.rmi_mensal == Decimal("4000.00")
    assert trava.dias_pagos_empregador == 0
    assert trava.dias_pagos_inss == 30

    # Piso mínimo e isenção de carência por acidente
    acid = evaluate_incapacidade_temporaria(
        IncapacidadeTemporariaInput(
            media_salarios_contribuicao=Decimal("1621.00"),
            contribuicoes_carencia_meses=2,
            acidente_ou_doenca_grave_isenta_carencia=True,
            dias_afastamento=10,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert acid.elegivel is True
    assert acid.isento_carencia is True
    assert acid.carencia_exigida_meses == 0
    assert acid.rmi_mensal == Decimal("1621.00")
    assert acid.dias_pagos_empregador == 10
    assert acid.dias_pagos_inss == 0
    assert acid.valor_estimado_inss_periodo == Decimal("0.00")

    # Inelegível por falta de carência comum
    ineleg = evaluate_incapacidade_temporaria(
        IncapacidadeTemporariaInput(
            media_salarios_contribuicao=Decimal("3000.00"),
            contribuicoes_carencia_meses=8,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert ineleg.elegivel is False
    assert ineleg.rmi_mensal == Decimal("0.00")
    assert len(ineleg.motivos_inelegibilidade) == 1


def test_salario_maternidade_clt_adi2110_mei_e_rural() -> None:
    params = load_params(date(2026, 10, 15))

    # CLT acima do teto + Empresa Cidadã 180 dias
    clt_ec = evaluate_salario_maternidade(
        SalarioMaternidadeInput(
            categoria_segurada="empregada_clt",
            remuneracao_ou_media_mensal=Decimal("12000.00"),
            empresa_cidada=True,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert clt_ec.elegivel is True
    assert clt_ec.carencia_exigida_meses == 0
    assert clt_ec.duracao_dias == 180
    assert clt_ec.rmi_mensal == Decimal("12000.00")
    assert clt_ec.valor_total_estimado == Decimal("72000.00")
    assert clt_ec.responsavel_pagamento == "empregador_com_compensacao_inss"

    # MEI pós-ADI 2.110 / IN 188/2025: basta 1 contribuição válida
    mei_1m = evaluate_salario_maternidade(
        SalarioMaternidadeInput(
            categoria_segurada="mei",
            remuneracao_ou_media_mensal=Decimal("1621.00"),
            contribuicoes_meses=1,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert mei_1m.elegivel is True
    assert mei_1m.carencia_exigida_meses == 1
    assert mei_1m.duracao_dias == 120
    assert mei_1m.valor_total_estimado == Decimal("6484.00")
    assert mei_1m.responsavel_pagamento == "inss_direto"

    # Adoção CLT -> pagamento direto pelo INSS; Aborto -> 14 dias
    adocao = evaluate_salario_maternidade(
        SalarioMaternidadeInput(
            categoria_segurada="empregada_clt",
            evento="adocao_guarda",
            remuneracao_ou_media_mensal=Decimal("4000.00"),
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert adocao.responsavel_pagamento == "inss_direto"

    aborto = evaluate_salario_maternidade(
        SalarioMaternidadeInput(
            categoria_segurada="segurada_especial",
            evento="aborto_nao_criminoso",
            contribuicoes_meses=12,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert aborto.elegivel is True
    assert aborto.carencia_exigida_meses == 10
    assert aborto.duracao_dias == 14
    assert aborto.rmi_mensal == Decimal("1621.00")


def test_pensao_morte_cotas_ec103_e_portaria_424_2020() -> None:
    params = load_params(date(2026, 10, 15))

    # Base 5.000 com 1 dependente (cônjuge 45a -> vitalícia): 60% = 3.000,00
    vit = evaluate_pensao_morte(
        PensaoMorteInput(
            valor_aposentadoria_ou_base_instituidor=Decimal("5000.00"),
            numero_dependentes=1,
            idade_conjuge_no_obito=45,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert vit.elegivel is True
    assert vit.cota_percentual == Decimal("60.00")
    assert vit.valor_mensal_total == Decimal("3000.00")
    assert vit.duracao_conjuge_tipo == "vitalicia"
    assert vit.duracao_conjuge_meses is None

    # 3 dependentes + cônjuge 44a (última faixa temporária = 240 meses / 20 anos): 80% = 4.000,00
    d44 = evaluate_pensao_morte(
        PensaoMorteInput(
            valor_aposentadoria_ou_base_instituidor=Decimal("5000.00"),
            numero_dependentes=3,
            idade_conjuge_no_obito=44,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert d44.cota_percentual == Decimal("80.00")
    assert d44.valor_mensal_total == Decimal("4000.00")
    assert d44.duracao_conjuge_tipo == "temporaria"
    assert d44.duracao_conjuge_meses == 240

    # Cota abaixo de 1 SM quando não é única fonte formal vs única fonte = piso
    outra_renda = evaluate_pensao_morte(
        PensaoMorteInput(
            valor_aposentadoria_ou_base_instituidor=Decimal("2000.00"),
            numero_dependentes=1,
            unica_fonte_renda_formal=False,
            idade_conjuge_no_obito=35,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert outra_renda.valor_bruto_cotas == Decimal("1200.00")
    assert outra_renda.valor_mensal_total == Decimal("1200.00")
    assert outra_renda.duracao_conjuge_meses == 180

    # Menos de 24m de união sem acidente -> 4 meses; com PcD grave -> 100%
    curta = evaluate_pensao_morte(
        PensaoMorteInput(
            valor_aposentadoria_ou_base_instituidor=Decimal("4000.00"),
            numero_dependentes=2,
            existe_dependente_invalido_ou_pcd_grave=True,
            meses_casamento_ou_uniao=12,
            idade_conjuge_no_obito=35,
        ),
        params,
        reference_date=date(2026, 10, 15),
    )
    assert curta.cota_percentual == Decimal("100.00")
    assert curta.duracao_conjuge_tipo == "temporaria_4_meses"
    assert curta.duracao_conjuge_meses == 4


def test_inss_beneficios_rejeita_pii() -> None:
    with pytest.raises(ValidationError):
        IncapacidadeTemporariaInput.model_validate(
            {"media_salarios_contribuicao": "3000.00", "cpf": "12345678900"}
        )
    with pytest.raises(ValidationError):
        SalarioMaternidadeInput.model_validate({"nome": "Maria"})
    with pytest.raises(ValidationError):
        PensaoMorteInput.model_validate(
            {"valor_aposentadoria_ou_base_instituidor": "3000.00", "nit": "12345678901"}
        )
