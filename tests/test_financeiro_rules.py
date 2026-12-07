"""Testes unitários, versionamento normativo, CLI e Zero-PII do domínio `financeiro`."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from click.testing import CliRunner
from pydantic import ValidationError

from direitos_br.cli import main
from direitos_br.domains.financeiro import (
    FinanceiroStatus,
    NegativacaoInput,
    PixMedBancoInput,
    RotativoConsignadoInput,
    SuperendividamentoInput,
    list_financeiro_parameter_versions,
    load_financeiro_params,
    run_negativacao_spc_serasa,
    run_pix_med_banco,
    run_rotativo_consignado,
    run_superendividamento,
)


def _assert_no_double_brl(payload: object) -> None:
    assert "R$ R$" not in str(payload)


def test_financeiro_params_version_date_routing() -> None:
    versions = list_financeiro_parameter_versions()
    assert [v.version for v in versions] == ["2026-01", "2026-10", "2027-01"]
    assert versions[0].provisional is False
    assert versions[1].provisional is False
    assert versions[2].provisional is True

    pre_med2 = load_financeiro_params(date(2026, 10, 25))
    assert pre_med2.meta.version == "2026-01"
    assert pre_med2.pix_med.rastreamento_multicamadas_ativo is False
    assert pre_med2.pix_med.prazo_contestacao_recebedor_dias == 30

    pos_med2 = load_financeiro_params(date(2026, 10, 26))
    assert pos_med2.meta.version == "2026-10"
    assert pos_med2.pix_med.rastreamento_multicamadas_ativo is True
    assert pos_med2.pix_med.prazo_contestacao_recebedor_dias == 80

    jan27 = load_financeiro_params(date(2027, 1, 15))
    assert jan27.meta.version == "2027-01"
    assert jan27.meta.provisional is True

    with pytest.raises(ValueError, match="anterior à primeira tabela"):
        load_financeiro_params(date(2025, 12, 31))


def test_pix_med_and_servicos_essenciais() -> None:
    vitima_ok = run_pix_med_banco(
        PixMedBancoInput(
            tipo_ocorrencia="golpe_pix_vitima",
            dias_desde_evento=5,
            valor_afetado=Decimal("1850.50"),
            registrou_bo=True,
            coacao_ou_falha_seguranca_banco=True,
            data_evento=date(2026, 11, 1),
        ),
        reference_date=date(2026, 11, 10),
    )
    assert vitima_ok.status == FinanceiroStatus.DIREITO_CONFIGURADO
    assert vitima_ok.med_elegivel is True
    assert vitima_ok.rastreamento_multicamadas_ativo is True
    assert vitima_ok.prazo_med_dias == 80
    assert vitima_ok.valor_restituicao_estimado == Decimal("1850.50")
    assert vitima_ok.prazos[0].data_limite == date(2027, 1, 20)
    assert vitima_ok.juizado_especial.via_recomendada == "jec_sem_advogado"
    _assert_no_double_brl(vitima_ok.model_dump())

    vitima_contestou = run_pix_med_banco(
        PixMedBancoInput(
            tipo_ocorrencia="golpe_pix_vitima",
            dias_desde_evento=12,
            valor_afetado=Decimal("500.00"),
            contestou_no_banco=True,
        ),
        reference_date=date(2026, 10, 15),
    )
    assert vitima_contestou.status == FinanceiroStatus.PENDENTE_ANALISE_OU_PRAZO
    assert vitima_contestou.rastreamento_multicamadas_ativo is False

    vitima_tardia = run_pix_med_banco(
        PixMedBancoInput(
            tipo_ocorrencia="golpe_pix_vitima",
            dias_desde_evento=95,
            valor_afetado=Decimal("1200.00"),
        ),
        reference_date=date(2026, 11, 10),
    )
    assert vitima_tardia.med_elegivel is False
    assert vitima_tardia.status == FinanceiroStatus.FORA_DO_PRAZO_OU_LIMITE

    recebedor_pre = run_pix_med_banco(
        PixMedBancoInput(
            tipo_ocorrencia="pix_bloqueado_recebedor",
            dias_desde_evento=45,
            valor_afetado=Decimal("900.00"),
        ),
        reference_date=date(2026, 10, 25),
    )
    assert recebedor_pre.prazo_med_dias == 30
    assert recebedor_pre.med_elegivel is False
    assert recebedor_pre.status == FinanceiroStatus.FORA_DO_PRAZO_OU_LIMITE

    recebedor_pos = run_pix_med_banco(
        PixMedBancoInput(
            tipo_ocorrencia="pix_bloqueado_recebedor",
            dias_desde_evento=45,
            valor_afetado=Decimal("900.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert recebedor_pos.prazo_med_dias == 80
    assert recebedor_pos.med_elegivel is True
    assert recebedor_pos.status == FinanceiroStatus.DIREITO_CONFIGURADO

    fraude_banco = run_pix_med_banco(
        PixMedBancoInput(
            tipo_ocorrencia="fraude_conta_cartao",
            valor_afetado=Decimal("4000.00"),
            coacao_ou_falha_seguranca_banco=True,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert fraude_banco.status == FinanceiroStatus.DIREITO_CONFIGURADO
    assert fraude_banco.valor_restituicao_estimado == Decimal("4000.00")

    tarifa_indevida = run_pix_med_banco(
        PixMedBancoInput(
            tipo_ocorrencia="tarifa_pacote_essencial",
            valor_afetado=Decimal("120.00"),
            tarifa_cobrada_em_pacote_essencial=True,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert tarifa_indevida.status == FinanceiroStatus.DIREITO_CONFIGURADO
    assert tarifa_indevida.devolucao_em_dobro is True
    assert tarifa_indevida.valor_restituicao_estimado == Decimal("240.00")

    tarifa_engano = run_pix_med_banco(
        PixMedBancoInput(
            tipo_ocorrencia="tarifa_pacote_essencial",
            valor_afetado=Decimal("120.00"),
            tarifa_cobrada_em_pacote_essencial=True,
            engano_justificavel=True,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert tarifa_engano.devolucao_em_dobro is False
    assert tarifa_engano.valor_restituicao_estimado == Decimal("120.00")


def test_rotativo_100_e_consignado_inss_bpc_clt() -> None:
    rot_excesso_nao_pago = run_rotativo_consignado(
        RotativoConsignadoInput(
            modalidade="rotativo_cartao",
            valor_divida_original=Decimal("1000.00"),
            total_cobrado_com_juros=Decimal("2650.00"),
            ja_pagou_excesso=False,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert rot_excesso_nao_pago.status == FinanceiroStatus.DIREITO_CONFIGURADO
    assert rot_excesso_nao_pago.violacao_teto_detectada is True
    assert rot_excesso_nao_pago.teto_legal_total == Decimal("2000.00")
    assert rot_excesso_nao_pago.excesso_acima_teto == Decimal("650.00")
    assert rot_excesso_nao_pago.devolucao_em_dobro is False
    assert rot_excesso_nao_pago.valor_restituicao_estimado == Decimal("650.00")

    rot_excesso_pago = run_rotativo_consignado(
        RotativoConsignadoInput(
            modalidade="rotativo_cartao",
            valor_divida_original=Decimal("1000.00"),
            total_cobrado_com_juros=Decimal("2650.00"),
            ja_pagou_excesso=True,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert rot_excesso_pago.devolucao_em_dobro is True
    assert rot_excesso_pago.valor_restituicao_estimado == Decimal("1300.00")

    inss_violacao = run_rotativo_consignado(
        RotativoConsignadoInput(
            modalidade="margem_consignavel",
            perfil_consignado="inss_aposentado_pensionista",
            renda_liquida_base=Decimal("2000.00"),
            desconto_emprestimo_atual=Decimal("780.00"),
            desconto_cartao_atual=Decimal("180.00"),
            taxa_juros_mensal_cobrada_pct=Decimal("2.15"),
            dias_desde_concessao_inss=150,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert inss_violacao.limite_emprestimo_mensal == Decimal("700.00")
    assert inss_violacao.limite_cartao_mensal == Decimal("200.00")
    assert inss_violacao.limite_total_mensal == Decimal("900.00")
    assert inss_violacao.excesso_mensal_desconto == Decimal("80.00")
    assert inss_violacao.excede_teto_juros_inss is True
    assert inss_violacao.status == FinanceiroStatus.DIREITO_CONFIGURADO

    inss_bloqueio = run_rotativo_consignado(
        RotativoConsignadoInput(
            modalidade="margem_consignavel",
            perfil_consignado="inss_aposentado_pensionista",
            renda_liquida_base=Decimal("2000.00"),
            dias_desde_concessao_inss=30,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert inss_bloqueio.status == FinanceiroStatus.PENDENTE_ANALISE_OU_PRAZO

    bpc_ok = run_rotativo_consignado(
        RotativoConsignadoInput(
            modalidade="margem_consignavel",
            perfil_consignado="bpc_loas",
            renda_liquida_base=Decimal("1621.00"),
            desconto_emprestimo_atual=Decimal("400.00"),
            dias_desde_concessao_inss=100,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert bpc_ok.limite_emprestimo_mensal == Decimal("486.30")
    assert bpc_ok.limite_cartao_mensal == Decimal("81.05")
    assert bpc_ok.limite_total_mensal == Decimal("567.35")
    assert bpc_ok.margem_disponivel_emprestimo == Decimal("86.30")
    assert bpc_ok.status == FinanceiroStatus.ELEGIVEL_COM_RESSALVAS

    clt_nao_aut = run_rotativo_consignado(
        RotativoConsignadoInput(
            modalidade="margem_consignavel",
            perfil_consignado="clt_privado",
            renda_liquida_base=Decimal("3000.00"),
            desconto_emprestimo_atual=Decimal("300.00"),
            desconto_nao_autorizado=True,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert clt_nao_aut.limite_emprestimo_mensal == Decimal("1050.00")
    assert clt_nao_aut.limite_cartao_mensal == Decimal("150.00")
    assert clt_nao_aut.limite_total_mensal == Decimal("1200.00")
    assert clt_nao_aut.devolucao_em_dobro is True
    assert clt_nao_aut.valor_restituicao_estimado == Decimal("600.00")
    assert any("Crédito do Trabalhador" in d for d in clt_nao_aut.direitos_aplicaveis)


def test_superendividamento_lei_14181() -> None:
    compromete = run_superendividamento(
        SuperendividamentoInput(
            renda_mensal_liquida=Decimal("2500.00"),
            parcelas_dividas_consumo_mensais=Decimal("2100.00"),
            dividas_excluidas_garantia_ou_fiscais=Decimal("400.00"),
            total_dividas_consumo_acumulado=Decimal("24000.00"),
            inclui_emprestimo_consignado=True,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert compromete.status == FinanceiroStatus.DIREITO_CONFIGURADO
    assert compromete.enquadra_superendividamento is True
    assert compromete.compromete_minimo_existencial is True
    assert compromete.minimo_existencial_decreto == Decimal("600.00")
    assert compromete.sobra_apos_parcelas == Decimal("400.00")
    assert compromete.deficit_mensal_minimo_existencial == Decimal("200.00")
    assert compromete.comprometimento_dividas_pct == Decimal("84.00")
    assert compromete.parcela_mensal_maxima_plano_5_anos == Decimal("1900.00")
    assert compromete.parcela_referencia_60x == Decimal("400.00")
    assert any("consignado" in d.lower() for d in compromete.direitos_aplicaveis)
    assert any("excluídas" in r.lower() for r in compromete.ressalvas)

    alerta_30 = run_superendividamento(
        SuperendividamentoInput(
            renda_mensal_liquida=Decimal("3000.00"),
            parcelas_dividas_consumo_mensais=Decimal("1050.00"),
            total_dividas_consumo_acumulado=Decimal("12000.00"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert alerta_30.compromete_minimo_existencial is False
    assert alerta_30.enquadra_superendividamento is True
    assert alerta_30.status == FinanceiroStatus.ELEGIVEL_COM_RESSALVAS

    bloqueado_2anos = run_superendividamento(
        SuperendividamentoInput(
            renda_mensal_liquida=Decimal("2000.00"),
            parcelas_dividas_consumo_mensais=Decimal("1600.00"),
            ja_repactuou_nos_ultimos_2_anos=True,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert bloqueado_2anos.enquadra_superendividamento is False
    assert bloqueado_2anos.status == FinanceiroStatus.FORA_DO_PRAZO_OU_LIMITE


def test_negativacao_sumulas_stj() -> None:
    paga_atrasada = run_negativacao_spc_serasa(
        NegativacaoInput(tipo_ocorrencia="divida_paga_nao_baixada", dias_uteis_apos_quitacao=9),
        reference_date=date(2026, 11, 1),
    )
    assert paga_atrasada.status == FinanceiroStatus.DIREITO_CONFIGURADO
    assert paga_atrasada.direito_exclusao_imediata is True
    assert paga_atrasada.cabimento_dano_moral is True

    paga_no_prazo = run_negativacao_spc_serasa(
        NegativacaoInput(tipo_ocorrencia="divida_paga_nao_baixada", dias_uteis_apos_quitacao=3),
        reference_date=date(2026, 11, 1),
    )
    assert paga_no_prazo.status == FinanceiroStatus.PENDENTE_ANALISE_OU_PRAZO
    assert paga_no_prazo.direito_exclusao_imediata is False

    sem_notif = run_negativacao_spc_serasa(
        NegativacaoInput(
            tipo_ocorrencia="sem_notificacao_previa", recebeu_notificacao_previa=False
        ),
        reference_date=date(2026, 11, 1),
    )
    assert sem_notif.direito_exclusao_imediata is True
    assert sem_notif.cabimento_dano_moral is True

    mais_5a = run_negativacao_spc_serasa(
        NegativacaoInput(
            tipo_ocorrencia="divida_mais_5_anos",
            anos_desde_vencimento_divida=Decimal("5.5"),
        ),
        reference_date=date(2026, 11, 1),
    )
    assert mais_5a.direito_exclusao_imediata is True

    fraude_sumula_385 = run_negativacao_spc_serasa(
        NegativacaoInput(
            tipo_ocorrencia="divida_inexistente_fraude",
            outra_negativacao_legitima_preexistente=True,
            valor_cobrado_ou_pago_indevido=Decimal("350.00"),
            ja_pagou_valor_indevido=True,
        ),
        reference_date=date(2026, 11, 1),
    )
    assert fraude_sumula_385.direito_exclusao_imediata is True
    assert fraude_sumula_385.cabimento_dano_moral is False
    assert fraude_sumula_385.devolucao_em_dobro is True
    assert fraude_sumula_385.valor_restituicao_estimado == Decimal("700.00")
    assert fraude_sumula_385.status == FinanceiroStatus.ELEGIVEL_COM_RESSALVAS


@pytest.mark.parametrize(
    "pii_key",
    [
        "chave_pix",
        "pix",
        "conta_bancaria",
        "numero_conta",
        "agencia",
        "numero_cartao",
        "cartao_credito",
        "cvv",
        "codigo_barras",
        "linha_digitavel",
        "e2e_id",
        "id_transacao",
        "numero_bo",
        "boletim_ocorrencia",
        "senha",
        "token",
    ],
)
def test_financeiro_zero_pii_rejection(pii_key: str) -> None:
    with pytest.raises(ValidationError):
        PixMedBancoInput.model_validate({"tipo_ocorrencia": "golpe_pix_vitima", pii_key: "SECRET"})


def test_financeiro_cli_commands(tmp_path: Path) -> None:
    runner = CliRunner()

    res_params = runner.invoke(main, ["financeiro", "params", "--date", "2026-11-01"])
    assert res_params.exit_code == 0
    assert "2026-10 (MED 2.0 multicamadas)" in res_params.output

    res_pix = runner.invoke(
        main,
        [
            "financeiro",
            "pix-med",
            "--tipo",
            "golpe_pix_vitima",
            "--dias-desde-evento",
            "3",
            "--valor-afetado",
            "1500.00",
            "--falha-seguranca-banco",
            "--date",
            "2026-11-01",
            "--json",
        ],
    )
    assert res_pix.exit_code == 0
    pix_data = json.loads(res_pix.output)
    assert pix_data["status"] == "direito_configurado"
    assert pix_data["rastreamento_multicamadas_ativo"] is True

    res_rot = runner.invoke(
        main,
        [
            "financeiro",
            "rotativo-consignado",
            "--modalidade",
            "rotativo_cartao",
            "--valor-divida-original",
            "1000.00",
            "--total-cobrado",
            "2500.00",
            "--date",
            "2026-11-01",
            "--json",
        ],
    )
    assert res_rot.exit_code == 0
    assert json.loads(res_rot.output)["excesso_acima_teto"] == "500.00"

    res_sup = runner.invoke(
        main,
        [
            "financeiro",
            "superendividamento",
            "--renda-liquida",
            "2200.00",
            "--parcelas-consumo",
            "1800.00",
            "--date",
            "2026-11-01",
        ],
    )
    assert res_sup.exit_code == 0
    assert "Superendividamento" in res_sup.output

    res_neg = runner.invoke(
        main,
        [
            "financeiro",
            "negativacao",
            "--tipo",
            "divida_paga_nao_baixada",
            "--dias-uteis-apos-quitacao",
            "8",
            "--date",
            "2026-11-01",
            "--json",
        ],
    )
    assert res_neg.exit_code == 0
    assert json.loads(res_neg.output)["direito_exclusao_imediata"] is True

    bad_json = tmp_path / "pii_pix.json"
    bad_json.write_text('{"tipo_ocorrencia": "golpe_pix_vitima", "chave_pix": "123"}', "utf-8")
    res_pii = runner.invoke(main, ["financeiro", "pix-med", "--input-json", str(bad_json)])
    assert res_pii.exit_code != 0
