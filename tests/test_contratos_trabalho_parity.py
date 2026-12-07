"""Testes de paridade determinística Python x Node.js (`contratos_trabalho.js`)."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from direitos_br.engine import (
    run_adicionais_clt,
    run_distrato_imovel,
    run_empregado_domestico,
    run_inquilinato,
)
from direitos_br.models import (
    AdicionaisCltInput,
    DistratoImovelInput,
    EmpregadoDomesticoInput,
    InquilinatoInput,
)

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

ROOT_DIR = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT_DIR / "web"
ENGINE_JS = WEB_DIR / "engine.js"
CONTRATOS_TRABALHO_JS = WEB_DIR / "engines" / "contratos_trabalho.js"
SHARE_STATE_JS = WEB_DIR / "share-state.js"
PARAMS_JSON = WEB_DIR / "data" / "params.json"


def _run_node_ct_batch(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    node_bin = shutil.which("node")
    assert node_bin is not None, "Node.js precisa estar instalado para validar parity JS."

    harness = (
        f"import fs from 'node:fs';\n"
        f"import {{ assertZeroPii }} from {ENGINE_JS.as_uri()!r};\n"
        f"import * as ct from {CONTRATOS_TRABALHO_JS.as_uri()!r};\n"
        f"import {{ PII_FIELD_DENYLIST_RE }} from {SHARE_STATE_JS.as_uri()!r};\n"
        f"const bundle = JSON.parse(fs.readFileSync({str(PARAMS_JSON)!r}, 'utf8'));\n"
        "const tasks = JSON.parse(fs.readFileSync(0, 'utf8'));\n"
        "const out = tasks.map((t) => {\n"
        "  if (t.kind === 'inquilinato') {\n"
        "    return ct.evaluateInquilinato(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'distrato_imovel') {\n"
        "    return ct.evaluateDistratoImovel(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'empregado_domestico') {\n"
        "    return ct.evaluateEmpregadoDomestico(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'adicionais_clt') {\n"
        "    return ct.evaluateAdicionaisClt(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'zero_pii') {\n"
        "    let rejected = false;\n"
        "    try {\n"
        "      assertZeroPii(t.input);\n"
        "    } catch {\n"
        "      rejected = true;\n"
        "    }\n"
        "    const keys = Object.keys(t.input);\n"
        "    const shareDenied = keys.every((k) => PII_FIELD_DENYLIST_RE.test(k));\n"
        "    return { rejected, shareDenied };\n"
        "  }\n"
        "  throw new Error('Tipo desconhecido: ' + t.kind);\n"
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
def test_contratos_e_trabalho_python_js_parity(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)

    inq_cases = [
        InquilinatoInput(
            cenario="rescisao_multa_proporcional",
            valor_aluguel=Decimal("2345.67"),
            prazo_contrato_meses=30,
            meses_cumpridos=11,
            multa_contratual_alugueis=Decimal("3.00"),
        ),
        InquilinatoInput(
            cenario="garantia_caucao",
            valor_aluguel=Decimal("3123.45"),
            numero_garantias_exigidas=2,
            caucao_dinheiro_meses=Decimal("4.50"),
        ),
        InquilinatoInput(
            cenario="despesas_condominio",
            tipo_despesa="extraordinaria_obra_estrutura_fundo_reserva",
            valor_despesa_questionada=Decimal("987.65"),
        ),
        InquilinatoInput(
            cenario="prazo_retomada_despejo",
            prazo_contrato_meses=24,
            meses_cumpridos=24,
        ),
    ]

    dist_cases = [
        DistratoImovelInput(
            tipo_empreendimento="incorporacao_sem_afetacao",
            motivo_rescisao="desistencia_comprador",
            valor_total_contrato=Decimal("410000.00"),
            valor_efetivamente_pago=Decimal("98765.43"),
            comissao_corretagem_destacada=Decimal("12345.67"),
            percentual_multa_contratual=Decimal("35.00"),
            houve_entrega_chaves_fruicao=True,
            meses_fruicao=4,
        ),
        DistratoImovelInput(
            tipo_empreendimento="incorporacao_com_afetacao",
            motivo_rescisao="atraso_obra_construtora",
            valor_efetivamente_pago=Decimal("185432.10"),
            dias_atraso_obra=227,
            opcao_comprador_atraso="manter_contrato_indenizacao",
        ),
        DistratoImovelInput(
            tipo_empreendimento="loteamento",
            motivo_rescisao="desistencia_comprador",
            valor_total_contrato=Decimal("165000.00"),
            valor_efetivamente_pago=Decimal("42500.00"),
            percentual_multa_contratual=Decimal("12.00"),
            houve_entrega_chaves_fruicao=True,
            meses_fruicao=5,
        ),
    ]

    dom_cases = [
        EmpregadoDomesticoInput(
            salario_bruto=Decimal("1621.00"),
            dias_trabalhados_semana=5,
            dependentes_salario_familia=2,
            incluir_provisao_mensal_ferias_13=True,
        ),
        EmpregadoDomesticoInput(
            salario_bruto=Decimal("3850.75"),
            dias_trabalhados_semana=5,
            dependentes_irrf=1,
            recebe_vale_transporte=True,
            valor_vale_transporte_mensal=Decimal("340.00"),
            pensao_alimenticia=Decimal("250.00"),
            incluir_provisao_mensal_ferias_13=True,
        ),
        EmpregadoDomesticoInput(
            salario_bruto=Decimal("7912.34"),
            dias_trabalhados_semana=2,
            incluir_provisao_mensal_ferias_13=False,
        ),
    ]

    adic_cases = [
        AdicionaisCltInput(
            salario_base=Decimal("1850.50"),
            divisor_mensal=220,
            horas_extras_50=Decimal("12.50"),
            horas_extras_100=Decimal("4.25"),
            horas_noturnas_relogio=Decimal("18.50"),
            regime_noturno="urbano_22h_5h",
            grau_insalubridade="medio_20",
            exposto_periculosidade=True,
            dias_uteis_mes=24,
            domingos_feriados_mes=6,
            situacao_estabilidade="cipa_eleito",
            meses_restantes_estabilidade=8,
        ),
        AdicionaisCltInput(
            salario_base=Decimal("4321.10"),
            divisor_mensal=200,
            horas_extras_50=Decimal("10.00"),
            horas_noturnas_relogio=Decimal("15.00"),
            regime_noturno="rural_lavoura_21h_5h",
            grau_insalubridade="maximo_40",
            exposto_periculosidade=True,
            dias_uteis_mes=25,
            domingos_feriados_mes=5,
            situacao_estabilidade="gestante",
            meses_restantes_estabilidade=5,
        ),
    ]

    pii_keys = V022_PII_KEYS

    tasks: list[dict[str, Any]] = (
        [
            {"kind": "inquilinato", "date": ref_date_str, "input": c.model_dump(mode="json")}
            for c in inq_cases
        ]
        + [
            {"kind": "distrato_imovel", "date": ref_date_str, "input": c.model_dump(mode="json")}
            for c in dist_cases
        ]
        + [
            {
                "kind": "empregado_domestico",
                "date": ref_date_str,
                "input": c.model_dump(mode="json"),
            }
            for c in dom_cases
        ]
        + [
            {"kind": "adicionais_clt", "date": ref_date_str, "input": c.model_dump(mode="json")}
            for c in adic_cases
        ]
        + [{"kind": "zero_pii", "input": {k: "SENSITIVE"}} for k in pii_keys]
    )

    out = _run_node_ct_batch(tasks)
    n1 = len(inq_cases)
    n2 = len(dist_cases)
    n3 = len(dom_cases)
    n4 = len(adic_cases)

    for case_inq, js_res in zip(inq_cases, out[:n1], strict=True):
        py_res = run_inquilinato(case_inq, reference_date=ref_date).model_dump(mode="json")
        for key in (
            "parameter_version",
            "provisional",
            "reference_date",
            "cenario",
            "status",
            "meses_restantes",
            "multa_integral_contrato",
            "multa_proporcional_devida",
            "isento_multa_lei_8245",
            "teto_caucao_dinheiro",
            "caucao_cobrada",
            "excesso_caucao_dinheiro",
            "garantia_irregular",
            "responsavel_despesa",
            "denuncia_vazia_permitida",
            "cabe_jec_sem_advogado",
            "cabe_jec_com_advogado",
            "teto_jec_sem_advogado",
            "teto_jec_com_advogado",
        ):
            assert js_res[key] == py_res[key], f"inquilinato.{key}: {js_res[key]} != {py_res[key]}"

    for case_d, js_res in zip(dist_cases, out[n1 : n1 + n2], strict=True):
        py_res = run_distrato_imovel(case_d, reference_date=ref_date).model_dump(mode="json")
        for key in (
            "parameter_version",
            "provisional",
            "reference_date",
            "tipo_empreendimento",
            "motivo_rescisao",
            "status",
            "teto_retencao_legal_pct",
            "multa_contratual_excede_teto",
            "multa_retida_teto_legal",
            "corretagem_descontada",
            "taxa_fruicao_estimada",
            "total_retido_estimado",
            "valor_a_restituir_estimado",
            "dias_atraso_alem_tolerancia",
            "indenizacao_atraso_estimada",
            "prazo_devolucao_dias",
        ):
            assert js_res[key] == py_res[key], f"distrato.{key}: {js_res[key]} != {py_res[key]}"

    for case_dom, js_res in zip(dom_cases, out[n1 + n2 : n1 + n2 + n3], strict=True):
        py_res = run_empregado_domestico(case_dom, reference_date=ref_date).model_dump(mode="json")
        for key in (
            "parameter_version",
            "provisional",
            "reference_date",
            "status",
            "caracteriza_vinculo_domestico",
            "salario_bruto",
            "inss_empregado",
            "irrf_empregado",
            "metodo_deducao_irrf",
            "salario_familia_elegivel",
            "salario_familia_valor",
            "desconto_vale_transporte",
            "custo_vale_transporte_empregador",
            "salario_liquido_empregado",
            "inss_patronal",
            "gilrat",
            "fgts_mensal",
            "fgts_reserva_indenizatoria",
            "total_encargos_patronais",
            "total_guia_dae",
            "custo_mensal_desembolso_empregador",
            "provisao_mensal_ferias_13_encargos",
            "custo_mensal_real_com_provisoes",
        ):
            assert js_res[key] == py_res[key], f"domestico.{key}: {js_res[key]} != {py_res[key]}"

    for case_a, js_res in zip(adic_cases, out[n1 + n2 + n3 : n1 + n2 + n3 + n4], strict=True):
        py_res = run_adicionais_clt(case_a, reference_date=ref_date).model_dump(mode="json")
        for key in (
            "parameter_version",
            "provisional",
            "reference_date",
            "status",
            "valor_hora_normal",
            "base_hora_extra_valor_hora",
            "adicional_insalubridade_candidato",
            "adicional_periculosidade_candidato",
            "adicional_risco_aplicado",
            "adicional_risco_valor",
            "regra_nao_cumulacao_aplicada",
            "valor_horas_extras_50",
            "valor_horas_extras_100",
            "horas_noturnas_computadas",
            "adicional_noturno_percentual",
            "valor_adicional_noturno",
            "dsr_sobre_variaveis",
            "total_adicionais_mensal",
            "remuneracao_bruta_estimada",
            "fgts_sobre_adicionais",
            "possui_estabilidade_legal",
            "indenizacao_estabilidade_estimada",
        ):
            assert js_res[key] == py_res[key], f"adicionais.{key}: {js_res[key]} != {py_res[key]}"

    for entry in out[n1 + n2 + n3 + n4 :]:
        assert entry["rejected"] is True
        assert entry["shareDenied"] is True
