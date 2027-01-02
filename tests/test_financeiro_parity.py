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
    ConsultarInstituicaoBcbRdrInput,
    JurosBancariosInput,
    NegativacaoInput,
    PixMedBancoInput,
    RotativoConsignadoInput,
    SuperendividamentoInput,
    run_consultar_instituicao_bcb_rdr,
    run_juros_bancarios,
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

    bcb_gz = WEB_DIR / "data" / "bcb" / "bcb-credito.v1.json.gz"
    harness = (
        f"import fs from 'node:fs';\n"
        f"import zlib from 'node:zlib';\n"
        f"import {{ assertZeroPii }} from {ENGINE_JS.as_uri()!r};\n"
        f"import * as fin from {FINANCEIRO_JS.as_uri()!r};\n"
        f"const socialBundle = JSON.parse(fs.readFileSync({str(PARAMS_JSON)!r}, 'utf8'));\n"
        f"const finBundle = JSON.parse(fs.readFileSync({str(FINANCEIRO_JSON)!r}, 'utf8'));\n"
        f"const bcbCatalog = JSON.parse(\n"
        f"  zlib.gunzipSync(fs.readFileSync({str(bcb_gz)!r})).toString('utf8')\n"
        f");\n"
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
        "  if (t.kind === 'juros_bancarios') {\n"
        "    return fin.evaluateJurosBancarios(\n"
        "      finBundle, socialBundle, bcbCatalog, t.input, t.date\n"
        "    );\n"
        "  }\n"
        "  if (t.kind === 'bcb_rdr') {\n"
        "    return fin.consultarInstituicaoBcbRdr(t.noCatalog ? null : bcbCatalog, t.input);\n"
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


def test_juros_bancarios_and_bcb_rdr_parity() -> None:
    ref_date_str = "2026-11-01"
    ref_date = date.fromisoformat(ref_date_str)

    cases: list[JurosBancariosInput] = [
        JurosBancariosInput(
            modalidade=mod,
            data_contratacao=date(2026, 6, 15),
            taxa_informada_pct=Decimal("3.20"),
            valor_financiado=Decimal("15000.00"),
            numero_parcelas=0 if mod in ("cheque_especial", "cartao_rotativo") else 36,
            parcelas_pagas=0 if mod in ("cheque_especial", "cartao_rotativo") else 6,
        )
        for mod in (
            "veiculos_pf",
            "outros_bens_pf",
            "pessoal_nao_consignado",
            "composicao_dividas",
            "consignado_inss",
            "consignado_publico",
            "consignado_privado",
            "cheque_especial",
            "cartao_rotativo",
            "cartao_parcelado",
        )
    ] + [
        # CET guard
        JurosBancariosInput(
            modalidade="veiculos_pf",
            data_contratacao=date(2026, 6, 15),
            tipo_taxa_informada="cet",
            taxa_informada_pct=Decimal("4.80"),
            valor_financiado=Decimal("30000.00"),
            numero_parcelas=48,
        ),
        # TIR + carência 60 dias
        JurosBancariosInput(
            modalidade="pessoal_nao_consignado",
            data_contratacao=date(2026, 6, 15),
            tipo_taxa_informada="estimada_pela_parcela",
            valor_financiado=Decimal("10000.00"),
            numero_parcelas=24,
            parcela_real_contrato=Decimal("610.00"),
            dias_ate_primeira_parcela=60,
        ),
        # Cheque especial pré vs pós 2020-01-06
        JurosBancariosInput(
            modalidade="cheque_especial",
            data_contratacao=date(2019, 12, 15),
            taxa_informada_pct=Decimal("11.50"),
            valor_financiado=Decimal("1000.00"),
        ),
        JurosBancariosInput(
            modalidade="cheque_especial",
            data_contratacao=date(2026, 6, 15),
            taxa_informada_pct=Decimal("9.20"),
            valor_financiado=Decimal("1000.00"),
        ),
        # Cheque especial anual exato no teto (151,82% a.a.) e acima (151,83% a.a.)
        JurosBancariosInput(
            modalidade="cheque_especial",
            data_contratacao=date(2026, 6, 15),
            periodicidade_taxa="anual",
            taxa_informada_pct=Decimal("151.82"),
            valor_financiado=Decimal("2000.00"),
        ),
        JurosBancariosInput(
            modalidade="cheque_especial",
            data_contratacao=date(2026, 6, 15),
            periodicidade_taxa="anual",
            taxa_informada_pct=Decimal("151.83"),
            valor_financiado=Decimal("2000.00"),
        ),
        # Consignado INSS histórico (não deve disparar violação retroativa)
        JurosBancariosInput(
            modalidade="consignado_inss",
            data_contratacao=date(2022, 6, 15),
            taxa_informada_pct=Decimal("2.10"),
        ),
        # Súmula 530 e Súmula 541 + divergência > 3%
        JurosBancariosInput(
            modalidade="veiculos_pf",
            data_contratacao=date(2026, 6, 15),
            contrato_sem_taxa_expressa=True,
        ),
        JurosBancariosInput(
            modalidade="veiculos_pf",
            data_contratacao=date(2026, 6, 15),
            taxa_informada_pct=Decimal("2.00"),
            taxa_anual_contrato_pct=Decimal("26.82"),
            valor_financiado=Decimal("10000.00"),
            numero_parcelas=24,
            parcela_real_contrato=Decimal("620.00"),
        ),
    ]

    rdr_cases = [
        ConsultarInstituicaoBcbRdrInput(consulta="itau", porte="todos", limite=5),
        ConsultarInstituicaoBcbRdrInput(consulta="nubank", porte="top15", limite=5),
        ConsultarInstituicaoBcbRdrInput(consulta="bb", porte="todos", limite=5),
        ConsultarInstituicaoBcbRdrInput(consulta="18236120", porte="todos", limite=5),
        ConsultarInstituicaoBcbRdrInput(consulta="10506341", porte="todos", limite=5),
    ]

    tasks: list[dict[str, Any]] = [
        {"kind": "juros_bancarios", "date": ref_date_str, "input": c.model_dump(mode="json")}
        for c in cases
    ] + [{"kind": "bcb_rdr", "input": r.model_dump(mode="json")} for r in rdr_cases]

    out = _run_financeiro_node_batch(tasks)
    jb_out = out[: len(cases)]
    rdr_out = out[len(cases) :]

    for case, js_res in zip(cases, jb_out, strict=True):
        py_res = run_juros_bancarios(case, reference_date=ref_date).model_dump(mode="json")
        for key in (
            "versao_parametros",
            "status",
            "modalidade",
            "tipo_amortizacao",
            "mes_referencia_bcb",
            "usou_fallback_ultimo_mes_bcb",
            "fonte_dados_bcb",
            "confianca_comparacao",
            "taxa_contrato_am_pct",
            "taxa_contrato_aa_pct",
            "taxa_media_bcb_am_pct",
            "taxa_media_bcb_aa_pct",
            "razao_sobre_media_bcb",
            "excesso_pontos_percentuais_am",
            "enquadramento_tema_27",
            "violacao_teto_regulatorio",
            "teto_regulatorio_am_pct",
            "capitalizacao_mensal_sumula_541",
            "parcela_teorica_contrato",
            "parcela_referencia_bcb",
            "economia_mensal_estimada",
            "diferenca_nominal_pagas",
            "economia_estimada_vincendas",
            "economia_total_nominal_estimada",
            "divergencia_parcela_detectada",
            "diferenca_parcela_real_vs_teorica",
        ):
            assert js_res[key] == py_res[key], (
                f"Divergência em {case.modalidade}/{key}: js={js_res[key]!r} != py={py_res[key]!r}"
            )

    for rdr_case, js_res in zip(rdr_cases, rdr_out, strict=True):
        py_res = run_consultar_instituicao_bcb_rdr(rdr_case).model_dump(mode="json")
        for key in (
            "fonte_dados",
            "trimestre_referencia",
            "trimestres_historico",
            "total_encontrado",
            "consumidor_gov_disponivel",
            "consumidor_gov_periodo_dias",
            "consumidor_gov_coleta_em",
            "total_consumidor_gov_encontrado",
        ):
            assert js_res[key] == py_res[key], (
                f"Divergência RDR {rdr_case.consulta}/{key}: {js_res[key]} != {py_res[key]}"
            )
        assert [i["nome"] for i in js_res["resultados"]] == [
            i["nome"] for i in py_res["resultados"]
        ]
        assert [i["indice_reclamacoes"] for i in js_res["resultados"]] == [
            i["indice_reclamacoes"] for i in py_res["resultados"]
        ]
        assert js_res["resultados_consumidor_gov"] == py_res["resultados_consumidor_gov"]
        assert js_res["aviso_nao_comercial"] == py_res["aviso_nao_comercial"]
        assert (
            js_res["aviso_metodologico_consumidor_gov"]
            == py_res["aviso_metodologico_consumidor_gov"]
        )


def test_cnpj14_boundary_and_direct_catalog_lookup() -> None:
    import pytest
    from pydantic import ValidationError

    from direitos_br.domains.financeiro.catalog import search_rdr_instituicoes

    # Boundary Pydantic model rejects full 14-digit CNPJ via StrictZeroPIIModel
    with pytest.raises(ValidationError):
        ConsultarInstituicaoBcbRdrInput(consulta="10.506.341/0001-00")

    # Direct internal catalog lookup (Python) and JS engine match by 8-digit prefix
    # without storing full CNPJ
    _, items, total = search_rdr_instituicoes("10.506.341/0001-00")
    assert total == 1
    assert items[0].cnpj8 == "10506341"

    js_out = _run_financeiro_node_batch(
        [{"kind": "bcb_rdr", "input": {"consulta": "10.506.341/0001-00", "limite": 5}}]
    )
    assert js_out[0]["total_encontrado"] == 1
    assert js_out[0]["resultados"][0]["cnpj8"] == "10506341"
    assert js_out[0]["resultados"][0]["nome"] == items[0].nome


def test_rules_refinements_python_js_parity() -> None:
    ref_2026 = "2026-11-01"
    ref_2027 = "2027-01-02"
    cases: list[tuple[str, JurosBancariosInput]] = [
        # M-044: cheque_especial exact date and rate boundaries
        (
            ref_2026,
            JurosBancariosInput(
                modalidade="cheque_especial",
                data_contratacao=date(2020, 1, 5),
                taxa_informada_pct=Decimal("8.50"),
                taxa_media_bcb_manual_am_pct=Decimal("7.50"),
            ),
        ),
        (
            ref_2026,
            JurosBancariosInput(
                modalidade="cheque_especial",
                data_contratacao=date(2020, 1, 6),
                taxa_informada_pct=Decimal("8.00"),
                taxa_media_bcb_manual_am_pct=Decimal("7.50"),
            ),
        ),
        (
            ref_2026,
            JurosBancariosInput(
                modalidade="cheque_especial",
                data_contratacao=date(2020, 1, 6),
                taxa_informada_pct=Decimal("8.01"),
                taxa_media_bcb_manual_am_pct=Decimal("7.50"),
            ),
        ),
        # M-043: zero-rate, negative-total-interest clamp, n=1, TIR > 100% a.m.
        (
            ref_2026,
            JurosBancariosInput(
                modalidade="pessoal_nao_consignado",
                tipo_taxa_informada="estimada_pela_parcela",
                valor_financiado=Decimal("1200.00"),
                numero_parcelas=12,
                parcela_real_contrato=Decimal("100.00"),
                taxa_media_bcb_manual_am_pct=Decimal("2.00"),
            ),
        ),
        (
            ref_2026,
            JurosBancariosInput(
                modalidade="pessoal_nao_consignado",
                tipo_taxa_informada="estimada_pela_parcela",
                valor_financiado=Decimal("1200.00"),
                numero_parcelas=12,
                parcela_real_contrato=Decimal("90.00"),
                taxa_media_bcb_manual_am_pct=Decimal("2.00"),
            ),
        ),
        (
            ref_2026,
            JurosBancariosInput(
                modalidade="pessoal_nao_consignado",
                tipo_taxa_informada="estimada_pela_parcela",
                valor_financiado=Decimal("1000.00"),
                numero_parcelas=1,
                parcela_real_contrato=Decimal("1050.00"),
                taxa_media_bcb_manual_am_pct=Decimal("2.00"),
            ),
        ),
        (
            ref_2026,
            JurosBancariosInput(
                modalidade="pessoal_nao_consignado",
                tipo_taxa_informada="estimada_pela_parcela",
                valor_financiado=Decimal("1000.00"),
                numero_parcelas=2,
                parcela_real_contrato=Decimal("2500.00"),
                taxa_media_bcb_manual_am_pct=Decimal("2.00"),
            ),
        ),
        # M-041 & M-042: CET gating for revisional step & Súmula 541
        (
            ref_2026,
            JurosBancariosInput(
                modalidade="veiculos_pf",
                data_contratacao=date(2026, 6, 15),
                tipo_taxa_informada="cet",
                taxa_informada_pct=Decimal("5.00"),
                taxa_media_bcb_manual_am_pct=Decimal("2.00"),
                taxa_anual_contrato_pct=Decimal("79.59"),
            ),
        ),
        # M-045: version-selected consignado_inss cap
        (
            ref_2027,
            JurosBancariosInput(
                modalidade="consignado_inss",
                data_contratacao=date(2026, 11, 1),
                taxa_informada_pct=Decimal("1.90"),
                taxa_media_bcb_manual_am_pct=Decimal("1.75"),
            ),
        ),
        # M-044: fora_da_janela_bcb
        (
            ref_2026,
            JurosBancariosInput(
                modalidade="veiculos_pf",
                data_contratacao=date(2010, 6, 15),
                taxa_informada_pct=Decimal("2.50"),
            ),
        ),
    ]

    js_out = _run_financeiro_node_batch(
        [
            {"kind": "juros_bancarios", "date": d_str, "input": inp.model_dump(mode="json")}
            for d_str, inp in cases
        ]
    )
    for (d_str, inp), js_res in zip(cases, js_out, strict=True):
        py_res = run_juros_bancarios(inp, reference_date=date.fromisoformat(d_str)).model_dump(
            mode="json"
        )
        for key in (
            "versao_parametros",
            "status",
            "fonte_dados_bcb",
            "taxa_contrato_am_pct",
            "enquadramento_tema_27",
            "violacao_teto_regulatorio",
            "teto_regulatorio_am_pct",
            "capitalizacao_mensal_sumula_541",
        ):
            assert js_res[key] == py_res[key], (
                f"Divergência {inp.modalidade}/{key}: js={js_res[key]!r} != py={py_res[key]!r}"
            )
        assert [s["canal"] for s in js_res["passos_acao"]] == [
            s["canal"] for s in py_res["passos_acao"]
        ]
        assert any("ação revisional" in s["acao"] for s in js_res["passos_acao"]) == any(
            "ação revisional" in s["acao"] for s in py_res["passos_acao"]
        )
        # M-043 ressalvas parity
        assert any("> 100,00% a.m." in r for r in js_res["ressalvas"]) == any(
            "> 100,00% a.m." in r for r in py_res["ressalvas"]
        )
        assert any("inferior ao valor financiado" in r for r in js_res["ressalvas"]) == any(
            "inferior ao valor financiado" in r for r in py_res["ressalvas"]
        )
