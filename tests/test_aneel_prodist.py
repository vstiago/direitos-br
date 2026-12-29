"""Testes unitários do motor PRODIST Módulo 8 v14 e correções PID/REN 1.137/2025 (#88)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from direitos_br.domains.consumidor import (
    AneelEnergiaInput,
    AneelEnergiaResult,
    AneelProdistParams,
    ConsumidorStatus,
    ProdistCompensacaoInput,
    ProdistCompensacaoResult,
    ProdistEventoInput,
    load_consumidor_params,
    run_aneel_energia,
)
from direitos_br.domains.consumidor.rules.aneel import calculate_prodist_compensation


def test_prodist_dic_fic_dmic_argmax_and_abatement() -> None:
    params = load_consumidor_params(date(2026, 6, 15))
    # EUSDB = 50.00, BT kei=34, T=730
    # DIC: 20 * 50 * 34 / 730 = 46.575... -> 46.58
    # DMIC: 10 * 50 * 34 / 730 = 23.287... -> 23.29
    # FIC: (6 / 3) * (10 / 730) * 50 * 34 = 46.575... -> 46.58 (DIC empata e vence por ordem)
    res = calculate_prodist_compensation(
        ProdistCompensacaoInput(
            grupo_tensao="bt",
            janela="mensal",
            dic_apurado_horas=Decimal("20"),
            dic_limite_horas=Decimal("10"),
            fic_apurado=6,
            fic_limite=3,
            dmic_apurado_horas=Decimal("10"),
            dmic_limite_horas=Decimal("5"),
            ja_compensado_na_janela_brl=Decimal("10.00"),
            eusdb_medio_brl=Decimal("50.00"),
        ),
        params,
    )
    assert res.modo_eusdb == "direto"
    assert res.eusdb_aproximado is False
    assert res.compensacao_dic_brl == Decimal("46.58")
    assert res.compensacao_fic_brl == Decimal("46.58")
    assert res.compensacao_dmic_brl == Decimal("23.29")
    assert res.indicador_vencedor_janela == "dic"
    assert res.ja_compensado_descontado_brl == Decimal("10.00")
    assert res.compensacao_janela_liquida_brl == Decimal("36.58")
    assert res.total_compensacao_estimada_brl == Decimal("36.58")

    # FIC sem dic_limite_horas não inventa valor
    fic_missing = calculate_prodist_compensation(
        ProdistCompensacaoInput(
            fic_apurado=8,
            fic_limite=2,
            eusdb_medio_brl=Decimal("50.00"),
        ),
        params,
    )
    assert fic_missing.compensacao_fic_brl == Decimal("0.00")
    assert any("dic_limite_horas" in r for r in fic_missing.ressalvas)


def test_prodist_dicri_dise_independent_at_and_vigencia() -> None:
    params = load_consumidor_params(date(2026, 6, 15))
    # Mesmo com janela expurgada, DISE de emergência não é expurgado
    res_bt = calculate_prodist_compensation(
        ProdistCompensacaoInput(
            grupo_tensao="bt",
            janela="trimestral",
            dic_apurado_horas=Decimal("40"),
            dic_limite_horas=Decimal("20"),
            eusdb_medio_brl=Decimal("60.00"),
            expurgo_item_178_180a=True,
            eventos=[
                ProdistEventoInput(
                    duracao_horas=Decimal("18"),
                    dicri_limite_horas=Decimal("13"),
                    dia_critico=True,
                ),
                ProdistEventoInput(
                    duracao_horas=Decimal("30"),
                    situacao_emergencia=True,
                    data_evento=date(2026, 1, 10),
                ),
                ProdistEventoInput(
                    duracao_horas=Decimal("36"),
                    situacao_emergencia=True,
                    data_evento=date(2025, 12, 20),  # pré-31/12/2025
                ),
            ],
        ),
        params,
        zona="urbana",
        reference_date=date(2026, 6, 15),
    )
    assert res_bt.expurgado is False
    assert res_bt.compensacao_dic_brl == Decimal("0.00")
    assert res_bt.compensacao_dicri_brl == Decimal("0.00")
    # DISE: 30 * 60 * 14 / 730 = 34.5205 -> 34.52
    assert res_bt.compensacao_dise_brl == Decimal("34.52")
    assert res_bt.total_compensacao_estimada_brl == Decimal("34.52")
    assert any("30/12/2025" in r and "31/12/2025" in r for r in res_bt.ressalvas)

    # AT: kei_dise_at é None (não fabricado!)
    res_at = calculate_prodist_compensation(
        ProdistCompensacaoInput(
            grupo_tensao="at",
            eusdb_medio_brl=Decimal("1000.00"),
            eventos=[
                ProdistEventoInput(
                    duracao_horas=Decimal("30"),
                    situacao_emergencia=True,
                    data_evento=date(2026, 2, 1),
                )
            ],
        ),
        params,
        zona="urbana",
    )
    assert res_at.compensacao_dise_brl is None
    assert any("kei_dise_at" in r for r in res_at.ressalvas)

    # Origem externa expurga inclusive DISE
    res_ext = calculate_prodist_compensation(
        ProdistCompensacaoInput(
            grupo_tensao="bt",
            eusdb_medio_brl=Decimal("60.00"),
            eventos=[
                ProdistEventoInput(
                    duracao_horas=Decimal("30"),
                    situacao_emergencia=True,
                    data_evento=date(2026, 2, 1),
                )
            ],
        ),
        params,
        origem_externa_distribuicao=True,
    )
    assert res_ext.expurgado is True
    assert res_ext.total_compensacao_estimada_brl == Decimal("0.00")


def test_prodist_eusdb_modes_tsee_floor_and_cap() -> None:
    params = load_consumidor_params(date(2026, 6, 15))

    # Modo calculado_kwh + TSEE <= 80 kWh
    res_kwh = calculate_prodist_compensation(
        ProdistCompensacaoInput(
            consumo_medio_kwh=Decimal("200"),
            tusd_fio_b_kwh=Decimal("0.25"),
            dic_apurado_horas=Decimal("20"),
            dic_limite_horas=Decimal("10"),
            tsee_consumo_ate_80kwh=True,
        ),
        params,
    )
    assert res_kwh.modo_eusdb == "calculado_kwh"
    assert res_kwh.eusdb_medio_utilizado_brl == Decimal("50.00")
    assert any("TSEE <= 80 kWh" in r for r in res_kwh.ressalvas)

    # Modo calculado_a4: 100.01 * 0.055 (5.50055) + 10.01 * 0.055 (0.55055) = 6.0511 -> 6.05
    res_a4 = calculate_prodist_compensation(
        ProdistCompensacaoInput(
            grupo_tensao="mt",
            demanda_contratada_kw=Decimal("100.01"),
            tusd_fio_b_kw=Decimal("0.055"),
            consumo_medio_kwh=Decimal("10.01"),
            tusd_fio_b_kwh=Decimal("0.055"),
        ),
        params,
    )
    assert res_a4.modo_eusdb == "calculado_a4"
    assert res_a4.eusdb_medio_utilizado_brl == Decimal("6.05")

    # Modo estimativa_fatura
    res_est = calculate_prodist_compensation(
        ProdistCompensacaoInput(fatura_media_brl=Decimal("200.00")),
        params,
    )
    assert res_est.modo_eusdb == "estimativa_fatura"
    assert res_est.eusdb_aproximado is True
    assert res_est.eusdb_medio_utilizado_brl == Decimal("60.00")

    # Teto 18x EUSDBmédio
    res_cap = calculate_prodist_compensation(
        ProdistCompensacaoInput(
            dic_apurado_horas=Decimal("600"),
            dic_limite_horas=Decimal("10"),
            eusdb_medio_brl=Decimal("10.00"),
        ),
        params,
    )
    assert res_cap.teto_18x_atingido is True
    assert res_cap.teto_18x_eusdb_brl == Decimal("180.00")
    assert res_cap.compensacao_janela_liquida_brl == Decimal("180.00")

    # Piso mínimo R$ 0,01
    res_floor = calculate_prodist_compensation(
        ProdistCompensacaoInput(
            dic_apurado_horas=Decimal("0.1"),
            dic_limite_horas=Decimal("0.05"),
            eusdb_medio_brl=Decimal("0.50"),
        ),
        params,
    )
    assert res_floor.abaixo_piso_minimo is True
    assert res_floor.total_compensacao_estimada_brl == Decimal("0.00")


def test_pid_collateral_fixes_and_ren1137_cutoff() -> None:
    # Pós-30/10/2025: emergência não isenta PID
    pos = run_aneel_energia(
        AneelEnergiaInput(
            tipo_ocorrencia="dano_eletrico_pid",
            dias_desde_dano=10,
            data_ocorrencia=date(2025, 10, 30),
            ocorreu_em_emergencia_ou_calamidade=True,
        ),
        reference_date=date(2026, 6, 15),
    )
    assert pos.status == ConsumidorStatus.DIREITO_CONFIGURADO
    assert any("art. 602" in p.base_legal for p in pos.prazos)
    assert any("art. 618" in p.base_legal and "IPCA" in p.base_legal for p in pos.prazos)
    assert any("621, VIII" in d and "não isenta" in d for d in pos.direitos_aplicaveis)

    # Pré-30/10/2025
    pre = run_aneel_energia(
        AneelEnergiaInput(
            tipo_ocorrencia="dano_eletrico_pid",
            dias_desde_dano=10,
            data_ocorrencia=date(2025, 10, 29),
            ocorreu_em_emergencia_ou_calamidade=True,
        ),
        reference_date=date(2026, 6, 15),
    )
    assert any("anterior a 30/10/2025" in r for r in pre.ressalvas)


def test_prodist_models_preserve_extra_forbid_and_zero_pii() -> None:
    for cls in (
        AneelEnergiaInput,
        AneelEnergiaResult,
        ProdistCompensacaoInput,
        ProdistEventoInput,
        ProdistCompensacaoResult,
        AneelProdistParams,
    ):
        assert cls.model_config.get("extra") == "forbid"
        assert cls.model_json_schema().get("additionalProperties") is False

    with pytest.raises(ValidationError):
        ProdistCompensacaoInput.model_validate({"campo_inexistente": 1})
    with pytest.raises(ValidationError):
        ProdistEventoInput.model_validate({"duracao_horas": "10", "cpf": "12345678901"})


def test_pr95_blockers_and_minors_regressions() -> None:
    params = load_consumidor_params(date(2026, 6, 15))

    # Blocker 3: teto 18x aplicado ANTES de abater ja_compensado_na_janela_brl
    # eusdb=10, dic=600 -> bruto > 180 -> limitado a 180 -> -50 abatido = 130
    res_cap_abate = calculate_prodist_compensation(
        ProdistCompensacaoInput(
            dic_apurado_horas=Decimal("600"),
            dic_limite_horas=Decimal("10"),
            eusdb_medio_brl=Decimal("10.00"),
            ja_compensado_na_janela_brl=Decimal("50.00"),
        ),
        params,
    )
    assert res_cap_abate.teto_18x_atingido is True
    assert res_cap_abate.ja_compensado_descontado_brl == Decimal("50.00")
    assert res_cap_abate.compensacao_janela_liquida_brl == Decimal("130.00")
    assert res_cap_abate.total_compensacao_estimada_brl == Decimal("130.00")

    # Blocker 4: AT + DISE + sub-centavo NÃO marca abaixo_piso_minimo quando comp_dise é None
    res_at_sub = calculate_prodist_compensation(
        ProdistCompensacaoInput(
            grupo_tensao="at",
            dic_apurado_horas=Decimal("0.01"),
            dic_limite_horas=Decimal("0.005"),
            eusdb_medio_brl=Decimal("0.10"),
            eventos=[
                ProdistEventoInput(
                    duracao_horas=Decimal("30"),
                    situacao_emergencia=True,
                    data_evento=date(2026, 2, 1),
                )
            ],
        ),
        params,
    )
    assert res_at_sub.compensacao_dise_brl is None
    assert res_at_sub.abaixo_piso_minimo is False
    assert any("kei_dise_at" in r for r in res_at_sub.ressalvas)

    # Sub-centavo com ja_compensado > 0 não é classificado como abaixo_piso_minimo
    res_sub_abate = calculate_prodist_compensation(
        ProdistCompensacaoInput(
            dic_apurado_horas=Decimal("0.1"),
            dic_limite_horas=Decimal("0.05"),
            eusdb_medio_brl=Decimal("0.50"),
            ja_compensado_na_janela_brl=Decimal("1.00"),
        ),
        params,
    )
    assert res_sub_abate.abaixo_piso_minimo is False

    # DICRI e DISE sub-centavo acionam abaixo_piso_minimo=True
    res_dicri_sub = calculate_prodist_compensation(
        ProdistCompensacaoInput(
            eusdb_medio_brl=Decimal("0.05"),
            eventos=[
                ProdistEventoInput(
                    duracao_horas=Decimal("1.0"),
                    dicri_limite_horas=Decimal("0.5"),
                    dia_critico=True,
                )
            ],
        ),
        params,
    )
    assert res_dicri_sub.abaixo_piso_minimo is True

    res_dise_sub = calculate_prodist_compensation(
        ProdistCompensacaoInput(
            eusdb_medio_brl=Decimal("0.01"),
            eventos=[
                ProdistEventoInput(
                    duracao_horas=Decimal("25"),
                    situacao_emergencia=True,
                    data_evento=date(2026, 2, 1),
                )
            ],
        ),
        params,
    )
    assert res_dise_sub.abaixo_piso_minimo is True

    # Fronteira DISE 2025-12-30 (não monetiza) vs 2025-12-31 (nota específica item 3.1 vs 3.3)
    res_dec30 = calculate_prodist_compensation(
        ProdistCompensacaoInput(
            eusdb_medio_brl=Decimal("60.00"),
            eventos=[
                ProdistEventoInput(
                    duracao_horas=Decimal("30"),
                    situacao_emergencia=True,
                    data_evento=date(2025, 12, 30),
                )
            ],
        ),
        params,
    )
    assert res_dec30.compensacao_dise_brl == Decimal("0.00")

    res_dec31 = calculate_prodist_compensation(
        ProdistCompensacaoInput(
            eusdb_medio_brl=Decimal("60.00"),
            eventos=[
                ProdistEventoInput(
                    duracao_horas=Decimal("30"),
                    situacao_emergencia=True,
                    data_evento=date(2025, 12, 31),
                )
            ],
        ),
        params,
    )
    assert res_dec31.compensacao_dise_brl is not None and res_dec31.compensacao_dise_brl > 0
    assert any("fronteira 31/12/2025" in r for r in res_dec31.ressalvas)

    # M-064: DISE sem data_evento pede data_evento; PID deriva reference_date - dias_desde_dano
    res_no_date = calculate_prodist_compensation(
        ProdistCompensacaoInput(
            eusdb_medio_brl=Decimal("60.00"),
            eventos=[ProdistEventoInput(duracao_horas=Decimal("30"), situacao_emergencia=True)],
        ),
        params,
    )
    assert any("sem data_evento" in r for r in res_no_date.ressalvas)

    pid_derived_pre = run_aneel_energia(
        AneelEnergiaInput(
            tipo_ocorrencia="dano_eletrico_pid",
            dias_desde_dano=80,
            ocorreu_em_emergencia_ou_calamidade=True,
        ),
        reference_date=date(2026, 1, 10),  # 2026-01-10 - 80d = 2025-10-22 < 2025-10-30
    )
    assert any("anterior a 30/10/2025" in r for r in pid_derived_pre.ressalvas)

    # reference_date=None funciona sem erro
    pid_none_ref = run_aneel_energia(
        AneelEnergiaInput(
            tipo_ocorrencia="dano_eletrico_pid",
            dias_desde_dano=5,
            ocorreu_em_emergencia_ou_calamidade=True,
        ),
        reference_date=None,
    )
    assert any("621, VIII" in d for d in pid_none_ref.direitos_aplicaveis)

    # M-066: resumo não diz "sem violação informada" quando violação ficou abaixo do piso
    out_floor = run_aneel_energia(
        AneelEnergiaInput(
            tipo_ocorrencia="interrupcao_continuidade",
            compensacao_prodist=ProdistCompensacaoInput(
                dic_apurado_horas=Decimal("0.1"),
                dic_limite_horas=Decimal("0.05"),
                eusdb_medio_brl=Decimal("0.50"),
            ),
        ),
        reference_date=date(2026, 6, 15),
    )
    assert "sem violação informada" not in out_floor.resumo

    # M-070: violação puramente normal de DIC não inclui frase do gatilho emergencial 2026
    out_normal = run_aneel_energia(
        AneelEnergiaInput(
            tipo_ocorrencia="interrupcao_continuidade",
            compensacao_prodist=ProdistCompensacaoInput(
                dic_apurado_horas=Decimal("20"),
                dic_limite_horas=Decimal("10"),
                eusdb_medio_brl=Decimal("50.00"),
            ),
        ),
        reference_date=date(2026, 6, 15),
    )
    assert all("Gatilho emergencial vigente" not in d for d in out_normal.direitos_aplicaveis)


def test_wbs226_at_dise_without_eusdb_and_pre_vigencia_trigger() -> None:
    params = load_consumidor_params(date(2026, 6, 15))
    # M-067/M-071: eusdb is None + grupo AT + DISE pós-2025-12-31 -> compensacao_dise_brl=None
    res_at = calculate_prodist_compensation(
        ProdistCompensacaoInput(
            grupo_tensao="at",
            eventos=[
                ProdistEventoInput(
                    duracao_horas=Decimal("30"),
                    situacao_emergencia=True,
                    data_evento=date(2026, 2, 1),
                )
            ],
        ),
        params,
    )
    assert res_at.eusdb_medio_utilizado_brl is None
    assert res_at.compensacao_dise_brl is None
    assert any("kei_dise_at" in r for r in res_at.ressalvas)

    # M-070: horas > 24 com único evento DISE explícito pré-2025-12-31 não cita gatilho 2026
    out_pre = run_aneel_energia(
        AneelEnergiaInput(
            tipo_ocorrencia="interrupcao_continuidade",
            horas_sem_energia=Decimal("30"),
            compensacao_prodist=ProdistCompensacaoInput(
                eusdb_medio_brl=Decimal("60.00"),
                eventos=[
                    ProdistEventoInput(
                        duracao_horas=Decimal("30"),
                        situacao_emergencia=True,
                        data_evento=date(2025, 12, 30),
                    )
                ],
            ),
        ),
        reference_date=date(2026, 6, 15),
    )
    assert all("Gatilho emergencial vigente" not in d for d in out_pre.direitos_aplicaveis)
