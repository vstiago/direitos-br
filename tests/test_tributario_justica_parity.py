"""Testes de paridade determinística Python x Node.js (`tributario.js` e `justica.js`)."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from direitos_br.domains.justica import (
    GratuidadeAcessoInput,
    PensaoAlimenticiaInput,
    run_gratuidade_acesso,
    run_pensao_alimenticia,
)
from direitos_br.domains.tributario import (
    CashbackReformaInput,
    IrDoencaGraveInput,
    IrpfAnualInput,
    run_cashback_reforma,
    run_ir_doenca_grave,
    run_irpf_anual,
)

ROOT_DIR = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT_DIR / "web"
ENGINE_JS = WEB_DIR / "engine.js"
TRIBUTARIO_JS = WEB_DIR / "engines" / "tributario.js"
JUSTICA_JS = WEB_DIR / "engines" / "justica.js"
TRIBUTARIO_JSON = WEB_DIR / "data" / "tributario.json"
JUSTICA_JSON = WEB_DIR / "data" / "justica.json"


def _run_tj_node_batch(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    node_bin = shutil.which("node")
    assert node_bin is not None, "Node.js precisa estar instalado para validar parity JS."

    harness = (
        f"import fs from 'node:fs';\n"
        f"import {{ assertZeroPii }} from {ENGINE_JS.as_uri()!r};\n"
        f"import * as trib from {TRIBUTARIO_JS.as_uri()!r};\n"
        f"import * as just from {JUSTICA_JS.as_uri()!r};\n"
        f"const tribBundle = JSON.parse(fs.readFileSync({str(TRIBUTARIO_JSON)!r}, 'utf8'));\n"
        f"const justBundle = JSON.parse(fs.readFileSync({str(JUSTICA_JSON)!r}, 'utf8'));\n"
        "const tasks = JSON.parse(fs.readFileSync(0, 'utf8'));\n"
        "const out = tasks.map((t) => {\n"
        "  if (t.kind === 'ir_doenca_grave') {\n"
        "    return trib.evaluateIrDoencaGrave(t.input, tribBundle, t.date);\n"
        "  }\n"
        "  if (t.kind === 'irpf_anual') {\n"
        "    return trib.evaluateIrpfAnual(t.input, tribBundle, t.date);\n"
        "  }\n"
        "  if (t.kind === 'cashback_reforma') {\n"
        "    return trib.evaluateCashbackReforma(t.input, tribBundle, t.date);\n"
        "  }\n"
        "  if (t.kind === 'gratuidade_acesso') {\n"
        "    return just.evaluateGratuidadeAcesso(t.input, justBundle, t.date);\n"
        "  }\n"
        "  if (t.kind === 'pensao_alimenticia') {\n"
        "    return just.evaluatePensaoAlimenticia(t.input, justBundle, t.date);\n"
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


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-11-01", "2027-01-15"])
def test_tributario_python_js_parity(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)

    dg_cases = [
        IrDoencaGraveInput(
            condicao_medica="neoplasia_maligna",
            tipo_rendimento="aposentadoria_inss_rpps",
            possui_laudo_medico_oficial=True,
            ir_retido_mensal_medio=Decimal("657.89"),
            meses_desde_diagnostico_com_ir=72,
        ),
        IrDoencaGraveInput(
            condicao_medica="cardiopatia_grave",
            tipo_rendimento="misto_aposentadoria_e_ativa",
            possui_laudo_medico_oficial=False,
            possui_laudo_medico_particular=True,
            doenca_em_remissao_sem_sintomas=True,
            ir_retido_mensal_medio=Decimal("2500.55"),
            meses_desde_diagnostico_com_ir=48,
        ),
        IrDoencaGraveInput(
            condicao_medica="fibrose_cistica",
            tipo_rendimento="salario_ativa",
            ir_retido_mensal_medio=Decimal("800.00"),
        ),
        IrDoencaGraveInput(condicao_medica="outra_nao_listada"),
    ]
    irpf_cases = [
        IrpfAnualInput(rendimentos_tributaveis_anuais=Decimal("58123.45")),
        IrpfAnualInput(
            rendimentos_tributaveis_anuais=Decimal("73456.78"),
            irrf_retido_ou_carne_leao_anual=Decimal("1200.00"),
        ),
        IrpfAnualInput(
            rendimentos_tributaveis_anuais=Decimal("125432.10"),
            contribuicao_previdencia_oficial=Decimal("11800.50"),
            numero_dependentes=2,
            despesas_medicas_anuais=Decimal("18450.25"),
            despesas_educacao_anuais=Decimal("9000.00"),
            qtd_pessoas_educacao=2,
            contribuicao_pgbl_anual=Decimal("16000.00"),
            pensao_alimenticia_judicial_anual=Decimal("4200.00"),
            irrf_retido_ou_carne_leao_anual=Decimal("9500.00"),
        ),
        IrpfAnualInput(
            rendimentos_tributaveis_anuais=Decimal("110000.00"),
            outros_rendimentos_isentos_ou_exclusivos_anuais=Decimal("550000.00"),
            aposentado_65_mais=True,
            contribuicao_pgbl_anual=Decimal("5000.00"),
        ),
    ]
    cb_cases = [
        CashbackReformaInput(
            inscrito_cadunico=True,
            renda_familiar_mensal=Decimal("1621.00"),
            membros_familia=3,
            gasto_mensal_energia=Decimal("153.47"),
            gasto_mensal_agua_esgoto=Decimal("87.33"),
            gasto_mensal_gas_botijao_ou_canalizado=Decimal("112.90"),
            gasto_mensal_telecom=Decimal("79.99"),
            gasto_mensal_demais_itens_tributados=Decimal("432.15"),
        ),
        CashbackReformaInput(
            inscrito_cadunico=False,
            renda_familiar_mensal=Decimal("4000.00"),
            membros_familia=2,
        ),
    ]

    tasks: list[dict[str, Any]] = (
        [
            {"kind": "ir_doenca_grave", "date": ref_date_str, "input": c.model_dump(mode="json")}
            for c in dg_cases
        ]
        + [
            {"kind": "irpf_anual", "date": ref_date_str, "input": c.model_dump(mode="json")}
            for c in irpf_cases
        ]
        + [
            {"kind": "cashback_reforma", "date": ref_date_str, "input": c.model_dump(mode="json")}
            for c in cb_cases
        ]
    )
    out = _run_tj_node_batch(tasks)
    n1 = len(dg_cases)
    n2 = len(irpf_cases)

    for case, js_res in zip(dg_cases, out[:n1], strict=True):
        py_res = run_ir_doenca_grave(case, reference_date=ref_date).model_dump(mode="json")
        for key in (
            "versao_parametros",
            "status",
            "no_rol_taxativo",
            "isencao_aplicavel",
            "isencao_parcial_apenas_inatividade",
            "via_administrativa_pronta",
            "via_judicial_dispensa_laudo_oficial",
            "meses_restituiveis",
            "economia_anual_estimada",
            "restituicao_retroativa_estimada",
            "cabe_jef",
            "teto_jef",
        ):
            assert js_res[key] == py_res[key]

    for case_ir, js_res in zip(irpf_cases, out[n1 : n1 + n2], strict=True):
        py_res = run_irpf_anual(case_ir, reference_date=ref_date).model_dump(mode="json")
        for key in (
            "versao_parametros",
            "status",
            "desconto_simplificado",
            "base_simplificada",
            "imposto_tabela_simplificado",
            "reducao_lei_15270_simplificado",
            "imposto_devido_simplificado",
            "saldo_simplificado",
            "deducao_dependentes",
            "deducao_educacao_aproveitada",
            "deducao_pgbl_aproveitada",
            "total_deducoes_legais",
            "base_completa",
            "imposto_tabela_completa",
            "reducao_lei_15270_completa",
            "imposto_devido_completa",
            "saldo_completo",
            "modelo_mais_vantajoso",
            "economia_escolha",
            "aliquota_efetiva_melhor_pct",
            "alerta_altas_rendas",
        ):
            assert js_res[key] == py_res[key], (
                f"Divergência irpf_anual {key}: {js_res[key]} != {py_res[key]}"
            )

    for case_cb, js_res in zip(cb_cases, out[n1 + n2 :], strict=True):
        py_res = run_cashback_reforma(case_cb, reference_date=ref_date).model_dump(mode="json")
        for key in (
            "versao_parametros",
            "status",
            "criterios_elegiveis",
            "cashback_cbs_ativo_na_data",
            "cashback_ibs_ativo_na_data",
            "renda_per_capita",
            "limite_renda_per_capita",
            "gasto_essenciais",
            "cashback_mensal_fase_2027_cbs",
            "cashback_mensal_fase_plena_cbs_ibs",
            "cashback_anual_fase_2027_cbs",
            "cashback_anual_fase_plena_cbs_ibs",
            "cashback_mensal_vigente_na_data",
        ):
            assert js_res[key] == py_res[key]


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-11-01", "2027-01-15"])
def test_justica_and_new_pii_python_js_parity(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)

    grat_cases = [
        GratuidadeAcessoInput(
            tipo_causa="federal_inss_caixa_rfb",
            valor_causa=Decimal("42500.50"),
            renda_familiar_mensal=Decimal("3450.25"),
            gastos_saude_ou_extraordinarios_mensais=Decimal("325.00"),
            membros_familia=3,
        ),
        GratuidadeAcessoInput(
            tipo_causa="saude_sus_federal",
            valor_causa=Decimal("90000.00"),
            renda_familiar_mensal=Decimal("6000.00"),
            membros_familia=4,
        ),
        GratuidadeAcessoInput(
            tipo_causa="trabalhista_clt",
            renda_familiar_mensal=Decimal("2950.00"),
        ),
        GratuidadeAcessoInput(
            tipo_causa="civel_consumidor_particular",
            valor_causa=Decimal("18500.00"),
            renda_familiar_mensal=Decimal("5200.00"),
            membros_familia=2,
            demanda_pericia_complexa=False,
        ),
        GratuidadeAcessoInput(
            tipo_causa="familia_pensao_guarda",
            recebe_bolsa_familia_ou_bpc=True,
        ),
    ]
    pen_cases = [
        PensaoAlimenticiaInput(
            cenario="execucao_atraso",
            possui_titulo_judicial_ou_acordo_homologado=True,
            valor_parcela_mensal=Decimal("642.35"),
            parcelas_atrasadas_total=6,
            ganhos_liquidos_alimentante=Decimal("3123.45"),
        ),
        PensaoAlimenticiaInput(
            cenario="execucao_atraso",
            possui_titulo_judicial_ou_acordo_homologado=False,
            parcelas_atrasadas_total=2,
        ),
        PensaoAlimenticiaInput(
            cenario="reajuste_anual",
            base_reajuste="salario_minimo",
            percentual_salario_minimo=Decimal("33.33"),
            valor_parcela_mensal=Decimal("505.95"),
        ),
        PensaoAlimenticiaInput(
            cenario="reajuste_anual",
            base_reajuste="percentual_indice",
            valor_parcela_mensal=Decimal("876.54"),
            indice_reajuste_pct=Decimal("4.83"),
        ),
        PensaoAlimenticiaInput(
            cenario="maioridade_exoneracao",
            idade_alimentando=19,
            alimentando_estudante_tecnico_ou_superior=True,
        ),
        PensaoAlimenticiaInput(
            cenario="revisao_valor",
            ganhos_liquidos_alimentante=Decimal("4500.00"),
        ),
    ]
    pii_keys = (
        "numero_recibo_irpf",
        "recibo_irpf",
        "titulo_eleitoral",
        "numero_vara",
        "oab",
        "numero_oab",
        "numero_autos",
        "processo_judicial",
        "certidao_nascimento",
        "certidao_casamento",
        "nome_alimentando",
        "nome_alimentante",
        "nome_filho",
        "nome_ex_conjuge",
        "laudo_numero",
        "chave_nfe",
        "numero_nfe",
    )

    tasks: list[dict[str, Any]] = (
        [
            {"kind": "gratuidade_acesso", "date": ref_date_str, "input": c.model_dump(mode="json")}
            for c in grat_cases
        ]
        + [
            {
                "kind": "pensao_alimenticia",
                "date": ref_date_str,
                "input": c.model_dump(mode="json"),
            }
            for c in pen_cases
        ]
        + [{"kind": "zero_pii", "input": {k: "SENSITIVE"}} for k in pii_keys]
    )
    out = _run_tj_node_batch(tasks)
    n1 = len(grat_cases)
    n2 = len(pen_cases)

    for case, js_res in zip(grat_cases, out[:n1], strict=True):
        py_res = run_gratuidade_acesso(case, reference_date=ref_date).model_dump(mode="json")
        for key in (
            "versao_parametros",
            "status",
            "defensoria_competente",
            "presuncao_defensoria_atendida",
            "gratuidade_judicial_cpc_aplicavel",
            "clt_gratuidade_objetiva_40_rgps",
            "suspensao_sucumbencia_anos",
            "cabe_sem_advogado_1a_instancia",
            "renda_familiar_aferida",
            "renda_per_capita_aferida",
            "teto_juizado_aplicavel",
        ):
            assert js_res[key] == py_res[key]

    for case_p, js_res in zip(pen_cases, out[n1 : n1 + n2], strict=True):
        py_res = run_pensao_alimenticia(case_p, reference_date=ref_date).model_dump(mode="json")
        for key in (
            "versao_parametros",
            "status",
            "cenario",
            "rito_prisao_aplicavel",
            "parcelas_rito_prisao",
            "parcelas_rito_penhora",
            "valor_principal_rito_prisao",
            "valor_principal_rito_penhora",
            "valor_total_principal_atraso",
            "valor_parcela_reajustada",
            "diferenca_reajuste_mensal",
            "teto_desconto_folha_mensal",
            "margem_adicional_atrasados_folha",
            "exoneracao_automatica_proibida",
        ):
            assert js_res[key] == py_res[key]

    assert all(entry["rejected"] is True for entry in out[n1 + n2 :])
