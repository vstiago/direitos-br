"""Testes de paridade determinística Python x Node.js (`web/engines/consumidor.js`)."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from direitos_br.domains.consumidor import (
    AnacVooInput,
    AnatelTelecomInput,
    AneelEnergiaInput,
    AneelTarifaBrancaInput,
    AnsPlanoSaudeInput,
    CdcInput,
    ProdistCompensacaoInput,
    ProdistEventoInput,
    run_anac_voo,
    run_anatel_telecom,
    run_aneel_energia,
    run_aneel_tarifa_branca,
    run_ans_plano_saude,
    run_cdc,
)

ROOT_DIR = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT_DIR / "web"
ENGINE_JS = WEB_DIR / "engine.js"
CONSUMIDOR_JS = WEB_DIR / "engines" / "consumidor.js"
PARAMS_JSON = WEB_DIR / "data" / "params.json"
CONSUMIDOR_JSON = WEB_DIR / "data" / "consumidor.json"


def _run_consumidor_node_batch(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    node_bin = shutil.which("node")
    assert node_bin is not None, "Node.js precisa estar instalado para validar consumidor.js"

    harness = (
        f"import fs from 'node:fs';\n"
        f"import {{ assertZeroPii }} from {ENGINE_JS.as_uri()!r};\n"
        f"import * as cons from {CONSUMIDOR_JS.as_uri()!r};\n"
        f"const socialBundle = JSON.parse(fs.readFileSync({str(PARAMS_JSON)!r}, 'utf8'));\n"
        f"const consBundle = JSON.parse(fs.readFileSync({str(CONSUMIDOR_JSON)!r}, 'utf8'));\n"
        "const tasks = JSON.parse(fs.readFileSync(0, 'utf8'));\n"
        "const out = tasks.map((t) => {\n"
        "  if (t.kind === 'cdc') {\n"
        "    return cons.evaluateCdc(consBundle, socialBundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'anac') {\n"
        "    return cons.evaluateAnacVoo(consBundle, socialBundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'aneel') {\n"
        "    return cons.evaluateAneelEnergia(consBundle, socialBundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'anatel') {\n"
        "    return cons.evaluateAnatelTelecom(consBundle, socialBundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'ans') {\n"
        "    return cons.evaluateAnsPlanoSaude(consBundle, socialBundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'zero_pii') {\n"
        "    try {\n"
        "      assertZeroPii(t.input);\n"
        "      return { rejected: false };\n"
        "    } catch (err) {\n"
        "      return { rejected: true, message: err.message };\n"
        "    }\n"
        "  }\n"
        "  throw new Error('Tipo de tarefa desconhecido: ' + t.kind);\n"
        "});\n"
        "process.stdout.write(JSON.stringify(out));\n"
    )
    proc = subprocess.run(
        [node_bin, "--input-type=module", "-e", harness],
        input=json.dumps(tasks),
        text=True,
        capture_output=True,
        check=True,
    )
    loaded: list[dict[str, Any]] = json.loads(proc.stdout)
    return loaded


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2026-11-01", "2027-01-15"])
def test_cdc_parity_across_dates_and_cases(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        CdcInput(
            tipo_caso="arrependimento",
            compra_fora_estabelecimento=True,
            dias_desde_recebimento_ou_assinatura=5,
            valor_pago=Decimal("1000.00"),
            valor_frete=Decimal("45.50"),
        ),
        CdcInput(
            tipo_caso="arrependimento",
            compra_fora_estabelecimento=False,
            dias_desde_recebimento_ou_assinatura=2,
            valor_pago=Decimal("500.00"),
        ),
        CdcInput(
            tipo_caso="arrependimento",
            compra_fora_estabelecimento=True,
            dias_desde_recebimento_ou_assinatura=10,
            valor_pago=Decimal("300.00"),
        ),
        CdcInput(
            tipo_caso="vicio_produto",
            bem_duravel=True,
            garantia_contratual_dias=275,
            dias_desde_recebimento_ou_assinatura=40,
            produto_essencial=False,
            dias_em_reparo=35,
            valor_pago=Decimal("35000.00"),
        ),
        CdcInput(
            tipo_caso="vicio_produto",
            bem_duravel=True,
            vicio_oculto=True,
            dias_desde_constatacao_vicio=20,
            dias_em_reparo=10,
            valor_pago=Decimal("2000.00"),
        ),
        CdcInput(
            tipo_caso="vicio_servico",
            bem_duravel=False,
            dias_desde_recebimento_ou_assinatura=15,
            valor_pago=Decimal("800.00"),
        ),
        CdcInput(
            tipo_caso="cobranca_indevida",
            valor_cobrado_indevidamente=Decimal("45000.00"),
            ja_pagou_cobranca_indevida=True,
            engano_justificavel=False,
            servico_nao_solicitado=True,
        ),
        CdcInput(
            tipo_caso="cobranca_indevida",
            valor_cobrado_indevidamente=Decimal("200.00"),
            ja_pagou_cobranca_indevida=True,
            engano_justificavel=True,
        ),
        CdcInput(
            tipo_caso="cobranca_indevida",
            valor_cobrado_indevidamente=Decimal("200.00"),
            ja_pagou_cobranca_indevida=False,
        ),
    ]
    tasks = [
        {"kind": "cdc", "input": c.model_dump(mode="json"), "date": ref_date_str} for c in cases
    ]
    js_results = _run_consumidor_node_batch(tasks)
    for case, js_res in zip(cases, js_results, strict=True):
        py_res = run_cdc(case, reference_date=ref_date).model_dump(mode="json")
        assert js_res == py_res


@pytest.mark.parametrize(
    "ref_date_str",
    ["2026-06-15", "2026-10-25", "2026-10-26", "2026-11-01", "2027-01-15"],
)
def test_anac_parity_including_res813_transition(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        AnacVooInput(
            tipo_ocorrencia="atraso",
            horas_espera=Decimal("1.5"),
            valor_passagem=Decimal("900.00"),
        ),
        AnacVooInput(
            tipo_ocorrencia="atraso",
            horas_espera=Decimal("5.0"),
            necessita_pernoite=True,
            no_domicilio=False,
            valor_passagem=Decimal("1500.00"),
        ),
        AnacVooInput(
            tipo_ocorrencia="atraso",
            horas_espera=Decimal("4.5"),
            necessita_pernoite=True,
            no_domicilio=True,
            forca_maior_ou_clima=True,
            valor_passagem=Decimal("1200.00"),
        ),
        AnacVooInput(
            tipo_ocorrencia="cancelamento",
            horas_espera=Decimal("3.0"),
            fechamento_fronteira_aeroporto=True,
            valor_passagem=Decimal("1100.00"),
        ),
        AnacVooInput(
            tipo_ocorrencia="pretericao",
            tipo_voo="domestico",
            horas_espera=Decimal("4.0"),
            valor_passagem=Decimal("800.00"),
            cotacao_des_brl=Decimal("7.5234"),
        ),
        AnacVooInput(
            tipo_ocorrencia="pretericao",
            tipo_voo="internacional",
            valor_passagem=Decimal("5000.00"),
        ),
        AnacVooInput(
            tipo_ocorrencia="alteracao_programada",
            tipo_voo="domestico",
            horas_aviso_previo_alteracao=Decimal("24.0"),
            minutos_alteracao_horario=45,
            valor_passagem=Decimal("700.00"),
        ),
        AnacVooInput(
            tipo_ocorrencia="desistencia_24h",
            dias_antecedencia_compra=10,
            horas_desde_compra=Decimal("12.0"),
            valor_passagem=Decimal("1000.00"),
        ),
        AnacVooInput(
            tipo_ocorrencia="bagagem_extraviada",
            tipo_voo="internacional",
            dias_bagagem_extraviada=25,
            despesas_emergenciais_bagagem=Decimal("950.00"),
            cotacao_des_brl=Decimal("7.40"),
            fez_declaracao_especial_valor=True,
        ),
        AnacVooInput(
            tipo_ocorrencia="bagagem_avariada",
            dias_desde_recebimento_bagagem=5,
        ),
    ]
    tasks = [
        {"kind": "anac", "input": c.model_dump(mode="json"), "date": ref_date_str} for c in cases
    ]
    js_results = _run_consumidor_node_batch(tasks)
    for case, js_res in zip(cases, js_results, strict=True):
        py_res = run_anac_voo(case, reference_date=ref_date).model_dump(mode="json")
        assert js_res == py_res


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2026-11-01", "2027-01-15"])
def test_aneel_parity_all_occurrences(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        AneelEnergiaInput(
            tipo_ocorrencia="dano_eletrico_pid",
            dias_desde_dano=10,
            equipamento_refrigeracao_ou_medicamento=True,
            valor_estimado_dano=Decimal("3200.00"),
            data_ocorrencia=date(2025, 10, 30),
            ocorreu_em_emergencia_ou_calamidade=True,
        ),
        AneelEnergiaInput(
            tipo_ocorrencia="dano_eletrico_pid",
            dias_desde_dano=200,
            equipamento_refrigeracao_ou_medicamento=False,
            valor_estimado_dano=Decimal("900.00"),
        ),
        AneelEnergiaInput(
            tipo_ocorrencia="dano_eletrico_pid",
            dias_desde_dano=1900,
            valor_estimado_dano=Decimal("500.00"),
        ),
        AneelEnergiaInput(
            tipo_ocorrencia="interrupcao_continuidade",
            zona="urbana",
            horas_sem_energia=Decimal("26.5"),
        ),
        AneelEnergiaInput(
            tipo_ocorrencia="interrupcao_continuidade",
            zona="rural",
            horas_sem_energia=Decimal("30.0"),
            violou_limite_dic_fic_dmic=False,
        ),
        AneelEnergiaInput(
            tipo_ocorrencia="interrupcao_continuidade",
            zona="urbana",
            horas_sem_energia=Decimal("40.0"),
            origem_externa_distribuicao=True,
        ),
        AneelEnergiaInput(tipo_ocorrencia="corte_indevido"),
        AneelEnergiaInput(
            tipo_ocorrencia="religacao_atrasada",
            zona="urbana",
            horas_desde_pedido_religacao=Decimal("30.0"),
        ),
        AneelEnergiaInput(
            tipo_ocorrencia="dano_eletrico_pid",
            dias_desde_dano=15,
            data_ocorrencia=date(2025, 10, 29),
            ocorreu_em_emergencia_ou_calamidade=True,
        ),
        AneelEnergiaInput(
            tipo_ocorrencia="interrupcao_continuidade",
            zona="urbana",
            horas_sem_energia=Decimal("30.0"),
            compensacao_prodist=ProdistCompensacaoInput(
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
                tsee_consumo_ate_80kwh=True,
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
                ],
            ),
        ),
        AneelEnergiaInput(
            tipo_ocorrencia="interrupcao_continuidade",
            zona="rural",
            compensacao_prodist=ProdistCompensacaoInput(
                grupo_tensao="at",
                demanda_contratada_kw=Decimal("100.01"),
                tusd_fio_b_kw=Decimal("0.055"),
                consumo_medio_kwh=Decimal("10.01"),
                tusd_fio_b_kwh=Decimal("0.055"),
                eventos=[
                    ProdistEventoInput(
                        duracao_horas=Decimal("50"),
                        situacao_emergencia=True,
                        data_evento=date(2026, 3, 1),
                    ),
                ],
            ),
        ),
        AneelEnergiaInput(
            tipo_ocorrencia="interrupcao_continuidade",
            zona="urbana",
            compensacao_prodist=ProdistCompensacaoInput(
                fatura_media_brl=Decimal("200.00"),
                dic_apurado_horas=Decimal("600"),
                dic_limite_horas=Decimal("10"),
            ),
        ),
    ]
    tasks = [
        {"kind": "aneel", "input": c.model_dump(mode="json"), "date": ref_date_str} for c in cases
    ]
    js_results = _run_consumidor_node_batch(tasks)
    for case, js_res in zip(cases, js_results, strict=True):
        py_res = run_aneel_energia(case, reference_date=ref_date).model_dump(mode="json")
        assert js_res == py_res


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_anatel_parity_all_occurrences(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        AnatelTelecomInput(
            tipo_ocorrencia="contestacao_fatura",
            servico="combo",
            dias_desde_cobranca=45,
            valor_contestado=Decimal("180.00"),
            ja_pagou_valor_contestado=True,
            dias_sem_resposta_contestacao=35,
        ),
        AnatelTelecomInput(
            tipo_ocorrencia="contestacao_fatura",
            dias_desde_cobranca=10,
            valor_contestado=Decimal("250.00"),
            ja_pagou_valor_contestado=False,
        ),
        AnatelTelecomInput(
            tipo_ocorrencia="contestacao_fatura",
            dias_desde_cobranca=1200,
            valor_contestado=Decimal("100.00"),
        ),
        AnatelTelecomInput(
            tipo_ocorrencia="cancelamento",
            canal_cancelamento="com_atendente",
            em_fidelidade=True,
            meses_fidelidade_total=12,
            meses_restantes_fidelidade=4,
            valor_multa_fidelidade_integral=Decimal("600.00"),
        ),
        AnatelTelecomInput(
            tipo_ocorrencia="cancelamento",
            canal_cancelamento="sem_atendente_digital",
            em_fidelidade=True,
            meses_fidelidade_total=18,
            meses_restantes_fidelidade=6,
            valor_multa_fidelidade_integral=Decimal("900.00"),
            descumprimento_operadora_ou_aumento_indevido=False,
        ),
        AnatelTelecomInput(
            tipo_ocorrencia="interrupcao_servico",
            horas_sem_servico=Decimal("24.0"),
            valor_mensal_plano=Decimal("120.00"),
        ),
        AnatelTelecomInput(
            tipo_ocorrencia="interrupcao_servico",
            horas_sem_servico=Decimal("10.5"),
            valor_mensal_plano=Decimal("99.90"),
        ),
        AnatelTelecomInput(
            tipo_ocorrencia="suspensao_indevida",
            recebeu_aviso_previo_15d=True,
            havia_contestacao_aberta=True,
        ),
    ]
    tasks = [
        {"kind": "anatel", "input": c.model_dump(mode="json"), "date": ref_date_str} for c in cases
    ]
    js_results = _run_consumidor_node_batch(tasks)
    for case, js_res in zip(cases, js_results, strict=True):
        py_res = run_anatel_telecom(case, reference_date=ref_date).model_dump(mode="json")
        assert js_res == py_res


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_ans_parity_all_demands(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        AnsPlanoSaudeInput(
            tipo_demanda="prazo_atendimento",
            categoria_atendimento="urgencia_emergencia",
            dias_uteis_espera=1,
            carencia_cumprida=False,
        ),
        AnsPlanoSaudeInput(
            tipo_demanda="prazo_atendimento",
            categoria_atendimento="consulta_especialidade",
            dias_uteis_espera=18,
            valor_procedimento_ou_reembolso=Decimal("600.00"),
        ),
        AnsPlanoSaudeInput(
            tipo_demanda="negativa_cobertura_rol",
            categoria_atendimento="procedimento_alta_complexidade",
            dias_uteis_sem_resposta_operadora=12,
            valor_procedimento_ou_reembolso=Decimal("25000.00"),
        ),
        AnsPlanoSaudeInput(
            tipo_demanda="negativa_fora_do_rol",
            categoria_atendimento="terapias_multidisciplinares",
            houve_pedido_previo_operadora=True,
        ),
        AnsPlanoSaudeInput(
            tipo_demanda="negativa_fora_do_rol",
            houve_pedido_previo_operadora=False,
        ),
        AnsPlanoSaudeInput(
            tipo_demanda="negativa_fora_do_rol",
            evidencia_cientifica_alto_nivel=False,
            registro_anvisa=False,
        ),
        AnsPlanoSaudeInput(
            tipo_demanda="atraso_autorizacao_ou_reembolso",
            categoria_atendimento="internacao_eletiva",
            dias_uteis_sem_resposta_operadora=8,
            plano_segmentacao_compativel=True,
        ),
        AnsPlanoSaudeInput(
            tipo_demanda="prazo_atendimento",
            plano_segmentacao_compativel=False,
        ),
    ]
    tasks = [
        {"kind": "ans", "input": c.model_dump(mode="json"), "date": ref_date_str} for c in cases
    ]
    js_results = _run_consumidor_node_batch(tasks)
    for case, js_res in zip(cases, js_results, strict=True):
        py_res = run_ans_plano_saude(case, reference_date=ref_date).model_dump(mode="json")
        assert js_res == py_res


@pytest.mark.parametrize(
    "pii_key",
    [
        "cpf",
        "nome",
        "email",
        "telefone",
        "localizador",
        "pnr",
        "localizador_pnr",
        "codigo_reserva",
        "unidade_consumidora",
        "numero_uc",
        "numero_carteirinha",
        "cartao_sus",
        "placa",
    ],
)
def test_consumidor_zero_pii_parity_python_and_js(pii_key: str) -> None:
    payload: dict[str, Any] = {"tipo_caso": "arrependimento", pii_key: "VALOR-SENSIVEL"}
    with pytest.raises(ValidationError):
        CdcInput.model_validate(payload)

    js_res = _run_consumidor_node_batch([{"kind": "zero_pii", "input": payload}])[0]
    assert js_res["rejected"] is True
    assert "zero-PII" in js_res["message"]


def test_pr95_js_direct_zero_pii_scientific_and_cap_parity() -> None:
    node_bin = shutil.which("node")
    assert node_bin is not None
    harness = (
        f"import fs from 'node:fs';\n"
        f"import {{ parseDecimalParts }} from {(WEB_DIR / 'engines' / 'core.js').as_uri()!r};\n"
        f"import {{ calculateProdistCompensation }} from {CONSUMIDOR_JS.as_uri()!r};\n"
        f"import {{ evaluateTarifaSocialEnergia }} from "
        f"{(WEB_DIR / 'engines' / 'familia_social.js').as_uri()!r};\n"
        f"const consBundle = JSON.parse(fs.readFileSync({str(CONSUMIDOR_JSON)!r}, 'utf8'));\n"
        f"const socialBundle = JSON.parse(fs.readFileSync({str(PARAMS_JSON)!r}, 'utf8'));\n"
        "const out = {};\n"
        "out.zero_e = String(parseDecimalParts('0E-7').intVal);\n"
        "const oneE = parseDecimalParts('1E-7');\n"
        "out.one_e = String(oneE.intVal) + ':' + oneE.scale;\n"
        "try { parseDecimalParts('1E19'); out.dos_blocked = false; } "
        "catch (e) { out.dos_blocked = true; }\n"
        "try { calculateProdistCompensation({ cpf: '12345678901' }, consBundle.versions[0]); "
        "out.prodist_pii = false; } catch (e) { out.prodist_pii = true; }\n"
        "try { evaluateTarifaSocialEnergia(socialBundle, { membros: [{ idade: 30 }] }, "
        "'2026-06-15', { cpf: '12345678901' }); out.tsee_pii = false; } "
        "catch (e) { out.tsee_pii = true; }\n"
        "try { calculateProdistCompensation({ eventos: [{ duracao_horas: '30', "
        "situacao_emergencia: true, data_evento: 'bad-date' }] }, consBundle.versions[0]); "
        "out.bad_date = false; } catch (e) { out.bad_date = true; }\n"
        "out.cap_abate = calculateProdistCompensation({ dic_apurado_horas: '600', "
        "dic_limite_horas: '10', eusdb_medio_brl: '10.00', "
        "ja_compensado_na_janela_brl: '50.00' }, consBundle.versions[0]);\n"
        "out.at_sub = calculateProdistCompensation({ grupo_tensao: 'at', "
        "dic_apurado_horas: '0.01', dic_limite_horas: '0.005', eusdb_medio_brl: '0.10', "
        "eventos: [{ duracao_horas: '30', situacao_emergencia: true, "
        "data_evento: '2026-02-01' }] }, consBundle.versions[0]);\n"
        "process.stdout.write(JSON.stringify(out));\n"
    )
    proc = subprocess.run(
        [node_bin, "--input-type=module", "-e", harness],
        text=True,
        capture_output=True,
        check=True,
    )
    res = json.loads(proc.stdout)
    assert res["zero_e"] == "0"
    assert res["one_e"] == "1:7"
    assert res["dos_blocked"] is True
    assert res["prodist_pii"] is True
    assert res["tsee_pii"] is True
    assert res["bad_date"] is True
    assert res["cap_abate"]["compensacao_janela_liquida_brl"] == "130.00"
    assert res["cap_abate"]["teto_18x_atingido"] is True
    assert res["at_sub"]["compensacao_dise_brl"] is None
    assert res["at_sub"]["abaixo_piso_minimo"] is False


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_tarifa_branca_parity_python_and_js(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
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
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("40"),
            tipo_ligacao="trifasico",
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("1.40"),
            tarifa_intermediario_kwh=Decimal("0.90"),
            tarifa_fora_ponta_kwh=Decimal("0.55"),
        ),
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("1800"),
            tipo_ligacao="trifasico",
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("1.40"),
            tarifa_intermediario_kwh=Decimal("0.90"),
            tarifa_fora_ponta_kwh=Decimal("0.55"),
            elegivel_tsee_ou_desconto_social=True,
            possui_geracao_distribuida=True,
        ),
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("200"),
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("0.55"),
            tarifa_intermediario_kwh=Decimal("0.55"),
            tarifa_fora_ponta_kwh=Decimal("0.55"),
            pct_ponta_informado=Decimal("0E-7"),
            pct_inter_informado=Decimal("1E-7"),
        ),
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("200"),
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("1.40"),
            tarifa_intermediario_kwh=Decimal("0.90"),
            tarifa_fora_ponta_kwh=Decimal("0.55"),
            cosip_fixa_brl=Decimal("0.004"),
        ),
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("200"),
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("1.40"),
            tarifa_intermediario_kwh=Decimal("1.50"),
            tarifa_fora_ponta_kwh=Decimal("0.60"),
            icms_aliquota=Decimal("0.18"),
        ),
        AneelTarifaBrancaInput(
            consumo_mensal_kwh=Decimal("200"),
            tarifa_convencional_kwh=Decimal("0.70"),
            tarifa_ponta_kwh=Decimal("0.70"),
            tarifa_intermediario_kwh=Decimal("0.70"),
            tarifa_fora_ponta_kwh=Decimal("0.70"),
            icms_aliquota=Decimal("0"),
        ),
    ]
    node_bin = shutil.which("node")
    assert node_bin is not None
    harness = (
        f"import fs from 'node:fs';\n"
        f"import {{ evaluateAneelTarifaBranca }} from {CONSUMIDOR_JS.as_uri()!r};\n"
        f"const consBundle = JSON.parse(fs.readFileSync({str(CONSUMIDOR_JSON)!r}, 'utf8'));\n"
        "const tasks = JSON.parse(fs.readFileSync(0, 'utf8'));\n"
        "const out = tasks.map((t) => evaluateAneelTarifaBranca(consBundle, t.input, t.date));\n"
        "let piiBlocked = false;\n"
        "try { evaluateAneelTarifaBranca(consBundle, { ...tasks[0].input, cpf: '12345678901' }, "
        "tasks[0].date); } catch (e) { piiBlocked = true; }\n"
        "let badTipo = false;\n"
        "try { evaluateAneelTarifaBranca(consBundle, { ...tasks[0].input, tipo_ligacao: 'x' }, "
        "tasks[0].date); } catch (e) { badTipo = true; }\n"
        "let overConsumo = false;\n"
        "try { evaluateAneelTarifaBranca(consBundle, { ...tasks[0].input, "
        "consumo_mensal_kwh: '1000001' }, tasks[0].date); } catch (e) { overConsumo = true; }\n"
        "process.stdout.write(JSON.stringify({ out, piiBlocked, badTipo, overConsumo }));\n"
    )
    proc = subprocess.run(
        [node_bin, "--input-type=module", "-e", harness],
        input=json.dumps(
            [{"input": c.model_dump(mode="json"), "date": ref_date_str} for c in cases]
        ),
        text=True,
        capture_output=True,
        check=True,
    )
    data = json.loads(proc.stdout)
    assert data["piiBlocked"] is True
    assert data["badTipo"] is True
    assert data["overConsumo"] is True
    for case, js_res in zip(cases, data["out"], strict=True):
        py_res = run_aneel_tarifa_branca(case, reference_date=ref_date).model_dump(mode="json")
        assert js_res == py_res


def test_wbs226_js_bounds_calendar_date_length_cap_and_at_parity() -> None:
    node_bin = shutil.which("node")
    assert node_bin is not None
    harness = (
        f"import fs from 'node:fs';\n"
        f"import {{ parseDecimalParts }} from {(WEB_DIR / 'engines' / 'core.js').as_uri()!r};\n"
        f"import {{ calculateProdistCompensation, evaluateAneelEnergia }} from "
        f"{CONSUMIDOR_JS.as_uri()!r};\n"
        f"const consBundle = JSON.parse(fs.readFileSync({str(CONSUMIDOR_JSON)!r}, 'utf8'));\n"
        f"const socialBundle = JSON.parse(fs.readFileSync({str(PARAMS_JSON)!r}, 'utf8'));\n"
        "const out = {};\n"
        "try { parseDecimalParts('1'.repeat(65)); out.lenBlocked = false; } "
        "catch { out.lenBlocked = true; }\n"
        "try { calculateProdistCompensation({ eventos: [{ duracao_horas: '30', "
        "situacao_emergencia: true, data_evento: '2026-02-31' }] }, consBundle.versions[0]); "
        "out.badCalBlocked = false; } catch { out.badCalBlocked = true; }\n"
        "try { calculateProdistCompensation({ dic_apurado_horas: '9000' }, "
        "consBundle.versions[0]); out.dicCapBlocked = false; } "
        "catch { out.dicCapBlocked = true; }\n"
        "try { calculateProdistCompensation({ fic_apurado: 10001 }, "
        "consBundle.versions[0]); out.ficCapBlocked = false; } "
        "catch { out.ficCapBlocked = true; }\n"
        "try { calculateProdistCompensation({ eventos: [{ duracao_horas: '2500' }] }, "
        "consBundle.versions[0]); out.durCapBlocked = false; } "
        "catch { out.durCapBlocked = true; }\n"
        "out.atNoEusdb = calculateProdistCompensation({ grupo_tensao: 'at', "
        "eventos: [{ duracao_horas: '30', situacao_emergencia: true, "
        "data_evento: '2026-02-01' }] }, consBundle.versions[0]);\n"
        "out.preTrig = evaluateAneelEnergia(consBundle, socialBundle, { "
        "tipo_ocorrencia: 'interrupcao_continuidade', horas_sem_energia: '30', "
        "compensacao_prodist: { eusdb_medio_brl: '60.00', eventos: [{ duracao_horas: '30', "
        "situacao_emergencia: true, data_evento: '2025-12-30' }] } }, '2026-06-15');\n"
        "process.stdout.write(JSON.stringify(out));\n"
    )
    proc = subprocess.run(
        [node_bin, "--input-type=module", "-e", harness],
        text=True,
        capture_output=True,
        check=True,
    )
    res = json.loads(proc.stdout)
    assert res["lenBlocked"] is True
    assert res["badCalBlocked"] is True
    assert res["dicCapBlocked"] is True
    assert res["ficCapBlocked"] is True
    assert res["durCapBlocked"] is True
    assert res["atNoEusdb"]["compensacao_dise_brl"] is None
    assert all(
        "Gatilho emergencial vigente" not in d for d in res["preTrig"]["direitos_aplicaveis"]
    )
