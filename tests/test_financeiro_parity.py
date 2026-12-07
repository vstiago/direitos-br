"""Testes de paridade determinística Python x Node.js (`web/engines/financeiro.js`)."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from direitos_br.domains.financeiro import (
    NegativacaoInput,
    PixMedBancoInput,
    RotativoConsignadoInput,
    SuperendividamentoInput,
    run_negativacao_spc_serasa,
    run_pix_med_banco,
    run_rotativo_consignado,
    run_superendividamento,
)

ROOT_DIR = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT_DIR / "web"
ENGINE_JS = WEB_DIR / "engine.js"
FINANCEIRO_JS = WEB_DIR / "engines" / "financeiro.js"
PARAMS_JSON = WEB_DIR / "data" / "params.json"
FINANCEIRO_JSON = WEB_DIR / "data" / "financeiro.json"


def _run_financeiro_node_batch(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    node_bin = shutil.which("node")
    assert node_bin is not None, "Node.js precisa estar instalado para validar financeiro.js"

    harness = (
        f"import fs from 'node:fs';\n"
        f"import {{ assertZeroPii }} from {ENGINE_JS.as_uri()!r};\n"
        f"import * as fin from {FINANCEIRO_JS.as_uri()!r};\n"
        f"const socialBundle = JSON.parse(fs.readFileSync({str(PARAMS_JSON)!r}, 'utf8'));\n"
        f"const finBundle = JSON.parse(fs.readFileSync({str(FINANCEIRO_JSON)!r}, 'utf8'));\n"
        "const tasks = JSON.parse(fs.readFileSync(0, 'utf8'));\n"
        "const out = tasks.map((t) => {\n"
        "  if (t.kind === 'pix_med') {\n"
        "    return fin.evaluatePixMedBanco(finBundle, socialBundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'rotativo_consignado') {\n"
        "    return fin.evaluateRotativoConsignado(finBundle, socialBundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'superendividamento') {\n"
        "    return fin.evaluateSuperendividamento(finBundle, socialBundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'negativacao') {\n"
        "    return fin.evaluateNegativacaoSpcSerasa(finBundle, socialBundle, t.input, t.date);\n"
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


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-25", "2026-11-01", "2027-01-15"])
def test_pix_med_parity_across_versions(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        PixMedBancoInput(
            tipo_ocorrencia="golpe_pix_vitima",
            dias_desde_evento=4,
            valor_afetado=Decimal("1850.55"),
            coacao_ou_falha_seguranca_banco=True,
            data_evento=date(2026, 11, 1),
        ),
        PixMedBancoInput(
            tipo_ocorrencia="pix_bloqueado_recebedor",
            dias_desde_evento=45,
            valor_afetado=Decimal("900.00"),
        ),
        PixMedBancoInput(
            tipo_ocorrencia="fraude_conta_cartao",
            valor_afetado=Decimal("3200.40"),
            coacao_ou_falha_seguranca_banco=True,
        ),
        PixMedBancoInput(
            tipo_ocorrencia="tarifa_pacote_essencial",
            valor_afetado=Decimal("49.95"),
            tarifa_cobrada_em_pacote_essencial=True,
        ),
    ]
    tasks = [
        {"kind": "pix_med", "date": ref_date_str, "input": c.model_dump(mode="json")} for c in cases
    ]
    js_results = _run_financeiro_node_batch(tasks)
    for case, js_res in zip(cases, js_results, strict=True):
        py_res = run_pix_med_banco(case, reference_date=ref_date).model_dump(mode="json")
        assert js_res["versao_parametros"] == py_res["versao_parametros"]
        assert js_res["status"] == py_res["status"]
        assert js_res["med_elegivel"] == py_res["med_elegivel"]
        assert (
            js_res["rastreamento_multicamadas_ativo"] == py_res["rastreamento_multicamadas_ativo"]
        )
        assert js_res["prazo_med_dias"] == py_res["prazo_med_dias"]
        assert js_res["devolucao_em_dobro"] == py_res["devolucao_em_dobro"]
        assert js_res["valor_restituicao_estimado"] == py_res["valor_restituicao_estimado"]
        assert (
            js_res["juizado_especial"]["via_recomendada"]
            == (py_res["juizado_especial"]["via_recomendada"])
        )
        assert [p["data_limite"] for p in js_res["prazos"]] == [
            p["data_limite"] for p in py_res["prazos"]
        ]


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-11-01", "2027-01-15"])
def test_rotativo_consignado_parity(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        RotativoConsignadoInput(
            modalidade="rotativo_cartao",
            valor_divida_original=Decimal("1234.57"),
            total_cobrado_com_juros=Decimal("3000.01"),
            ja_pagou_excesso=True,
        ),
        RotativoConsignadoInput(
            modalidade="rotativo_cartao",
            valor_divida_original=Decimal("1000.00"),
            total_cobrado_com_juros=Decimal("1950.00"),
        ),
        RotativoConsignadoInput(
            modalidade="margem_consignavel",
            perfil_consignado="inss_aposentado_pensionista",
            renda_liquida_base=Decimal("1621.05"),
            desconto_emprestimo_atual=Decimal("600.00"),
            desconto_cartao_atual=Decimal("170.00"),
            taxa_juros_mensal_cobrada_pct=Decimal("1.92"),
            dias_desde_concessao_inss=120,
        ),
        RotativoConsignadoInput(
            modalidade="margem_consignavel",
            perfil_consignado="bpc_loas",
            renda_liquida_base=Decimal("1621.00"),
            desconto_emprestimo_atual=Decimal("410.00"),
            dias_desde_concessao_inss=45,
        ),
        RotativoConsignadoInput(
            modalidade="margem_consignavel",
            perfil_consignado="clt_privado",
            renda_liquida_base=Decimal("2875.55"),
            desconto_emprestimo_atual=Decimal("400.00"),
            desconto_nao_autorizado=True,
        ),
    ]
    tasks = [
        {"kind": "rotativo_consignado", "date": ref_date_str, "input": c.model_dump(mode="json")}
        for c in cases
    ]
    js_results = _run_financeiro_node_batch(tasks)
    for case, js_res in zip(cases, js_results, strict=True):
        py_res = run_rotativo_consignado(case, reference_date=ref_date).model_dump(mode="json")
        for key in (
            "versao_parametros",
            "status",
            "modalidade",
            "violacao_teto_detectada",
            "teto_legal_total",
            "excesso_acima_teto",
            "valor_restituicao_estimado",
            "devolucao_em_dobro",
            "limite_emprestimo_mensal",
            "limite_cartao_mensal",
            "limite_total_mensal",
            "margem_disponivel_emprestimo",
            "margem_disponivel_total",
            "excesso_mensal_desconto",
            "excede_teto_juros_inss",
        ):
            assert js_res[key] == py_res[key], (
                f"Divergência em {key}: {js_res[key]} != {py_res[key]}"
            )


def test_superendividamento_negativacao_and_js_pii_parity() -> None:
    ref_date_str = "2026-11-01"
    ref_date = date.fromisoformat(ref_date_str)

    sup_cases = [
        SuperendividamentoInput(
            renda_mensal_liquida=Decimal("2500.00"),
            parcelas_dividas_consumo_mensais=Decimal("2100.00"),
            dividas_excluidas_garantia_ou_fiscais=Decimal("300.00"),
            total_dividas_consumo_acumulado=Decimal("24123.55"),
            inclui_emprestimo_consignado=True,
        ),
        SuperendividamentoInput(
            renda_mensal_liquida=Decimal("3100.05"),
            parcelas_dividas_consumo_mensais=Decimal("1000.00"),
            total_dividas_consumo_acumulado=Decimal("10000.00"),
        ),
        SuperendividamentoInput(
            renda_mensal_liquida=Decimal("2000.00"),
            parcelas_dividas_consumo_mensais=Decimal("1500.00"),
            ja_repactuou_nos_ultimos_2_anos=True,
        ),
    ]
    neg_cases = [
        NegativacaoInput(tipo_ocorrencia="divida_paga_nao_baixada", dias_uteis_apos_quitacao=8),
        NegativacaoInput(tipo_ocorrencia="divida_paga_nao_baixada", dias_uteis_apos_quitacao=4),
        NegativacaoInput(
            tipo_ocorrencia="sem_notificacao_previa",
            recebeu_notificacao_previa=False,
            outra_negativacao_legitima_preexistente=True,
        ),
        NegativacaoInput(
            tipo_ocorrencia="divida_mais_5_anos",
            anos_desde_vencimento_divida=Decimal("5.1"),
        ),
        NegativacaoInput(
            tipo_ocorrencia="divida_inexistente_fraude",
            valor_cobrado_ou_pago_indevido=Decimal("333.35"),
            ja_pagou_valor_indevido=True,
        ),
    ]
    tasks: list[dict[str, Any]] = [
        {"kind": "superendividamento", "date": ref_date_str, "input": c.model_dump(mode="json")}
        for c in sup_cases
    ] + [
        {"kind": "negativacao", "date": ref_date_str, "input": c.model_dump(mode="json")}
        for c in neg_cases
    ]
    for key in (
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
    ):
        tasks.append({"kind": "zero_pii", "input": {key: "SENSITIVE"}})

    out = _run_financeiro_node_batch(tasks)
    sup_out = out[: len(sup_cases)]
    neg_out = out[len(sup_cases) : len(sup_cases) + len(neg_cases)]
    pii_out = out[len(sup_cases) + len(neg_cases) :]

    for sup_case, js_res in zip(sup_cases, sup_out, strict=True):
        py_res = run_superendividamento(sup_case, reference_date=ref_date).model_dump(mode="json")
        for key in (
            "status",
            "enquadra_superendividamento",
            "compromete_minimo_existencial",
            "minimo_existencial_decreto",
            "renda_disponivel_para_dividas",
            "sobra_apos_parcelas",
            "deficit_mensal_minimo_existencial",
            "comprometimento_dividas_pct",
            "parcela_mensal_maxima_plano_5_anos",
            "parcela_referencia_60x",
        ):
            assert js_res[key] == py_res[key]

    for neg_case, js_res in zip(neg_cases, neg_out, strict=True):
        py_res = run_negativacao_spc_serasa(neg_case, reference_date=ref_date).model_dump(
            mode="json"
        )
        for key in (
            "status",
            "direito_exclusao_imediata",
            "cabimento_dano_moral",
            "prazo_baixa_dias_uteis",
            "prazo_max_cadastro_anos",
            "devolucao_em_dobro",
            "valor_restituicao_estimado",
        ):
            assert js_res[key] == py_res[key]

    assert all(entry["rejected"] is True for entry in pii_out)
