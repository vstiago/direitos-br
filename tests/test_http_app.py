"""Testes do servidor ASGI Cloud Run (REST zero-PII, MCP Streamable HTTP e Web UI)."""

from __future__ import annotations

import json
from typing import Any

import pytest
from starlette.testclient import TestClient

from direitos_br import __version__
from direitos_br.http_app import MAX_JSON_BODY_BYTES, create_http_app


def _mcp_headers(protocol_version: str | None = None) -> dict[str, str]:
    headers = {
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
    }
    if protocol_version is not None:
        headers["MCP-Protocol-Version"] = protocol_version
    return headers


def _extract_jsonrpc_body(resp_text: str) -> dict[str, Any]:
    stripped = resp_text.strip()
    if stripped.startswith("{"):
        parsed: dict[str, Any] = json.loads(stripped)
        return parsed
    for line in stripped.splitlines():
        if line.startswith("data:"):
            payload = line.removeprefix("data:").strip()
            if payload:
                parsed_sse: dict[str, Any] = json.loads(payload)
                return parsed_sse
    raise AssertionError(f"Resposta MCP inesperada: {resp_text!r}")


def test_health_static_web_and_params_endpoints() -> None:
    app = create_http_app()
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.headers["x-content-type-options"] == "nosniff"
        assert health.headers["referrer-policy"] == "no-referrer"
        assert health.headers["x-frame-options"] == "DENY"
        assert health.headers["x-robots-tag"] == "noindex, nofollow"
        health_json = health.json()
        assert health_json["status"] == "ok"
        assert health_json["version"] == __version__
        assert health_json["zero_pii"] is True
        assert health_json["mcp_endpoint"] == "/mcp"

        index = client.get("/")
        assert index.status_code == 200
        assert "text/html" in index.headers["content-type"]
        assert "direitos-br" in index.text

        web_params = client.get("/data/params.json")
        assert web_params.status_code == 200
        versions = web_params.json()["versions"]
        assert [v["meta"]["version"] for v in versions] == ["2026-01", "2026-10", "2027-01"]

        saude_web_params = client.get("/data/saude.json")
        assert saude_web_params.status_code == 200
        saude_versions = saude_web_params.json()["versions"]
        assert [v["meta"]["version"] for v in saude_versions] == ["2026-01", "2026-10", "2027-01"]

        fin_web_params = client.get("/data/financeiro.json")
        assert fin_web_params.status_code == 200
        fin_versions = fin_web_params.json()["versions"]
        assert [v["meta"]["version"] for v in fin_versions] == ["2026-01", "2026-10", "2027-01"]

        trib_web_params = client.get("/data/tributario.json")
        assert trib_web_params.status_code == 200
        trib_versions = trib_web_params.json()["versions"]
        assert [v["meta"]["version"] for v in trib_versions] == ["2026-01", "2026-10", "2027-01"]

        just_web_params = client.get("/data/justica.json")
        assert just_web_params.status_code == 200
        just_versions = just_web_params.json()["versions"]
        assert [v["meta"]["version"] for v in just_versions] == ["2026-01", "2026-10", "2027-01"]

        params_res = client.get("/api/v1/params?data_referencia=2026-10-15")
        assert params_res.status_code == 200
        assert params_res.headers["cache-control"] == "no-store"
        assert params_res.json()["vigente"]["meta"]["version"] == "2026-10"

        bad_date = client.get("/api/v1/params?data_referencia=data-invalida")
        assert bad_date.status_code == 400

        early_date = client.get("/api/v1/params?data_referencia=2025-12-31")
        assert early_date.status_code == 400


def test_root_discovery_when_serve_web_disabled() -> None:
    app = create_http_app(serve_web=False)
    with TestClient(app) as client:
        root = client.get("/")
        assert root.status_code == 200
        data = root.json()
        assert data["service"] == "direitos-br"
        assert data["zero_pii"] is True
        assert data["endpoints"]["openapi"] == "/openapi.json"
        assert data["endpoints"]["docs"] == "/docs"
        assert data["endpoints"]["mcp_streamable_http"] == "/mcp"
        assert data["endpoints"]["mcmv"] == "/api/v1/mcmv"
        assert data["endpoints"]["salario_liquido"] == "/api/v1/salario-liquido"
        assert data["endpoints"]["rescisao_clt"] == "/api/v1/rescisao-clt"
        assert data["endpoints"]["ferias"] == "/api/v1/ferias"
        assert data["endpoints"]["decimo_terceiro"] == "/api/v1/decimo-terceiro"
        assert data["endpoints"]["mei"] == "/api/v1/mei"
        assert data["endpoints"]["clt_vs_pj"] == "/api/v1/clt-vs-pj"
        assert data["endpoints"]["inss_incapacidade"] == "/api/v1/inss-incapacidade"
        assert data["endpoints"]["inss_maternidade"] == "/api/v1/inss-maternidade"
        assert data["endpoints"]["inss_pensao_morte"] == "/api/v1/inss-pensao-morte"
        assert data["endpoints"]["passe_livre_pcd"] == "/api/v1/passe-livre-pcd"
        assert data["endpoints"]["isencao_veiculo_pcd"] == "/api/v1/isencao-veiculo-pcd"
        assert data["endpoints"]["cnh_social"] == "/api/v1/cnh-social"
        assert data["endpoints"]["seguro_defeso"] == "/api/v1/seguro-defeso"
        assert "saude_catalog_available" in data
        assert data["endpoints"]["saude_params"] == "/api/v1/saude/params"
        assert data["endpoints"]["saude_farmacia_popular"] == "/api/v1/saude/farmacia-popular"
        assert data["endpoints"]["saude_rename"] == "/api/v1/saude/rename"
        assert data["endpoints"]["saude_falta_sus"] == "/api/v1/saude/falta-sus"
        assert data["endpoints"]["saude_catalogo_status"] == "/api/v1/saude/catalogo/status"
        assert data["endpoints"]["saude_anvisa_genericos"] == "/api/v1/saude/anvisa/genericos"
        assert data["endpoints"]["saude_cnes_unidades"] == "/api/v1/saude/cnes/unidades"
        assert data["endpoints"]["financeiro_params"] == "/api/v1/financeiro/params"
        assert data["endpoints"]["financeiro_pix_med"] == "/api/v1/financeiro/pix-med"
        assert (
            data["endpoints"]["financeiro_rotativo_consignado"]
            == "/api/v1/financeiro/rotativo-consignado"
        )
        assert (
            data["endpoints"]["financeiro_superendividamento"]
            == "/api/v1/financeiro/superendividamento"
        )
        assert data["endpoints"]["financeiro_negativacao"] == "/api/v1/financeiro/negativacao"
        assert data["endpoints"]["telegram_webhook"] == "/webhooks/telegram"
        assert data["endpoints"]["whatsapp_webhook"] == "/webhooks/whatsapp"


def test_rest_api_endpoints_wave1_and_wave2() -> None:
    app = create_http_app()
    household_payload = {
        "membros": [
            {"idade": 31, "renda_mensal": "400.00", "pessoa_que_menstrua": True},
            {
                "idade": 17,
                "estudante_ensino_medio_publico": True,
                "modalidade_ensino_medio": "regular",
                "ano_ensino_medio": 3,
            },
            {"idade": 4},
            {"idade": 0, "idade_meses": 4},
        ],
        "cadunico_inscrito": True,
        "cadunico_meses_desde_atualizacao": 6,
        "consumo_energia_kwh_mes": 75,
        "consumo_agua_m3_mes": 12,
    }

    with TestClient(app) as client:
        r_checkup = client.post(
            "/api/v1/checkup?data_referencia=2026-10-15",
            json=household_payload,
        )
        assert r_checkup.status_code == 200
        assert r_checkup.headers["cache-control"] == "no-store"
        checkup_data = r_checkup.json()
        assert checkup_data["versao_parametros"] == "2026-10"
        assert len(checkup_data["programas"]) == 11

        r_bf = client.post(
            "/api/v1/bolsa-familia?data_referencia=2026-10-15",
            json=household_payload,
        )
        assert r_bf.status_code == 200
        assert r_bf.json()["valor_mensal"] == "1153.00"

        r_bpc = client.post(
            "/api/v1/bpc-loas?data_referencia=2026-10-15",
            json={
                "membros": [
                    {"idade": 68},
                    {"idade": 34, "renda_mensal": "650.00"},
                    {"idade": 10},
                ],
                "recebe_bolsa_familia_atualmente": True,
                "bolsa_familia_valor_atual": "749.00",
                "despesas_medicas_continuas_nao_supridas": "250.00",
            },
        )
        assert r_bpc.status_code == 200
        assert r_bpc.json()["bpc_programa"]["status"] == "potentially_eligible_judicial"

        r_sim = client.post(
            "/api/v1/simular-emprego-bf?data_referencia=2026-10-15",
            json={
                "perfil": {
                    "membros": [{"idade": 29}, {"idade": 8}, {"idade": 4}],
                    "recebe_bolsa_familia_atualmente": True,
                },
                "salario_bruto_proposto": "1621.00",
            },
        )
        assert r_sim.status_code == 200
        assert r_sim.json()["regime_pos_emprego"] == "regra_de_protecao"

        r_sd = client.post(
            "/api/v1/seguro-desemprego?data_referencia=2026-10-15",
            json={"media_ultimos_3_salarios": "3703.99", "meses_trabalhados_janela": 24},
        )
        assert r_sd.status_code == 200
        assert r_sd.json()["valor_parcela"] == "2518.65"
        assert r_sd.json()["quantidade_parcelas"] == 5

        r_ab = client.post(
            "/api/v1/abono-salarial?data_referencia=2026-10-15",
            json={
                "anos_cadastro_pis_pasep": 5,
                "meses_trabalhados_ano_base": 3,
                "remuneracao_media_mensal_ano_base": "2700.00",
            },
        )
        assert r_ab.status_code == 200
        assert r_ab.json()["valor_abono"] == "406.00"

        r_inss = client.post(
            "/api/v1/inss-aposentadoria?data_referencia=2027-01-15",
            json={
                "sexo": "F",
                "idade_anos": 63,
                "tempo_contribuicao_anos": "30.0",
                "media_salarial_desde_1994": "4000.00",
            },
        )
        assert r_inss.status_code == 200
        assert r_inss.json()["versao_parametros"] == "2027-01"
        assert r_inss.json()["provisional"] is True

        r_pronaf = client.post(
            "/api/v1/pronaf?data_referencia=2026-10-15",
            json={
                "renda_bruta_anual_familiar": "45000.00",
                "producao_alimentos_cesta_basica_ou_organicos": True,
            },
        )
        assert r_pronaf.status_code == 200
        assert r_pronaf.json()["elegivel_enquadramento_geral"] is True

        r_mcmv = client.post(
            "/api/v1/mcmv?data_referencia=2026-10-15",
            json={
                "area": "urbana",
                "regiao": "nordeste",
                "renda_familiar_bruta_mensal": "2800.00",
                "cotista_fgts_36_meses": True,
                "valor_imovel": "200000.00",
                "valor_entrada_e_fgts": "20000.00",
            },
        )
        assert r_mcmv.status_code == 200
        assert r_mcmv.json()["faixa"] == "faixa_1"
        assert r_mcmv.json()["taxa_juros_anual_simulacao"] == "4.00"

        r_sal = client.post(
            "/api/v1/salario-liquido?data_referencia=2026-10-15",
            json={"salario_bruto": "5000.00"},
        )
        assert r_sal.status_code == 200
        assert r_sal.json()["inss_descontado"] == "501.51"
        assert r_sal.json()["irrf_devido"] == "0.00"
        assert r_sal.json()["salario_liquido"] == "4498.49"

        r_resc = client.post(
            "/api/v1/rescisao-clt?data_referencia=2026-10-15",
            json={
                "salario_bruto": "6000.00",
                "tipo_rescisao": "sem_justa_causa",
                "aviso_previo": "indenizado",
                "dias_trabalhados_no_mes": 15,
                "anos_completos_empresa": 5,
                "meses_trabalhados_no_ano": 6,
                "ferias_vencidas_periodos": 1,
                "meses_ferias_proporcionais": 4,
                "saldo_fgts": "20000.00",
                "adiantamento_13_recebido": "1000.00",
            },
        )
        assert r_resc.status_code == 200
        assert r_resc.json()["liquido_rescisao_trct"] == "25276.13"
        assert r_resc.json()["total_geral_com_fgts"] == "55012.13"

        r_fer = client.post(
            "/api/v1/ferias?data_referencia=2026-10-15",
            json={"salario_bruto": "3000.00", "dias_gozo": 20, "dias_abono_pecuniario": 10},
        )
        assert r_fer.status_code == 200
        assert r_fer.json()["valor_liquido"] == "3784.31"

        r_13 = client.post(
            "/api/v1/decimo-terceiro?data_referencia=2026-10-15",
            json={"salario_bruto": "5000.00", "meses_trabalhados": 12},
        )
        assert r_13.status_code == 200
        assert r_13.json()["valor_liquido_total"] == "4498.49"

        r_mei = client.post(
            "/api/v1/mei?data_referencia=2026-10-15",
            json={
                "categoria": "servicos",
                "faturamento_anual_acumulado": "80000.00",
                "despesas_comprovadas_anuais": "15000.00",
            },
        )
        assert r_mei.status_code == 200
        assert r_mei.json()["das_mensal_total"] == "86.05"
        assert r_mei.json()["parcela_isenta_irpf"] == "25600.00"

        r_comp = client.post(
            "/api/v1/clt-vs-pj?data_referencia=2026-10-15",
            json={
                "salario_clt_bruto": "12000.00",
                "beneficios_clt_mensais": "1000.00",
                "faturamento_pj_mensal": "25000.00",
                "regime_pj": "simples_fator_r",
                "custos_fixos_pj_mensais": "300.00",
            },
        )
        assert r_comp.status_code == 200
        assert r_comp.json()["pj_anexo_aplicado"] == "anexo_3"
        assert r_comp.json()["pj_das_mensal"] == "2020.00"

        r_inc = client.post(
            "/api/v1/inss-incapacidade?data_referencia=2026-10-15",
            json={"media_salarios_contribuicao": "4000.00", "dias_afastamento": 45},
        )
        assert r_inc.status_code == 200
        assert r_inc.json()["valor_estimado_inss_periodo"] == "3640.00"

        r_mat = client.post(
            "/api/v1/inss-maternidade?data_referencia=2026-10-15",
            json={"categoria_segurada": "mei", "contribuicoes_meses": 1},
        )
        assert r_mat.status_code == 200
        assert r_mat.json()["valor_total_estimado"] == "6484.00"

        r_pen = client.post(
            "/api/v1/inss-pensao-morte?data_referencia=2026-10-15",
            json={
                "valor_aposentadoria_ou_base_instituidor": "5000.00",
                "numero_dependentes": 3,
                "idade_conjuge_no_obito": 45,
            },
        )
        assert r_pen.status_code == 200
        assert r_pen.json()["valor_mensal_total"] == "4000.00"

        r_prouni = client.post(
            "/api/v1/prouni-fies?data_referencia=2026-10-15",
            json={
                "renda_familiar_bruta_mensal": "1500.00",
                "numero_membros_familia": 3,
                "media_enem": "680.00",
                "cadunico_ativo": True,
                "curso_licenciatura_ou_pedagogia": True,
            },
        )
        assert r_prouni.status_code == 200
        assert r_prouni.json()["prouni_bolsa_percentual"] == 100
        assert r_prouni.json()["fies_modalidade"] == "fies_social"

        r_pdm_lic = client.post(
            "/api/v1/pe-de-meia-licenciaturas?data_referencia=2026-10-15",
            json={"media_enem": "680.00", "forma_ingresso": "sisu"},
        )
        assert r_pdm_lic.status_code == 200
        assert r_pdm_lic.json()["total_acumulado_curso"] == "50400.00"

        r_paa = client.post(
            "/api/v1/paa?data_referencia=2026-10-15",
            json={
                "modalidade": "compra_doacao_simultanea",
                "participacao_dupla_cds": True,
                "producao_organica_ou_agroecologica": True,
            },
        )
        assert r_paa.status_code == 200
        assert r_paa.json()["limite_anual_aplicavel"] == "30000.00"
        assert r_paa.json()["acrescimo_organico_max_pct"] == "30.00"

        r_acr = client.post(
            "/api/v1/acredita?data_referencia=2026-10-15",
            json={
                "perfil_empreendedor": "microempresa",
                "faturamento_bruto_anual_anterior": "360000.00",
                "empresa_liderada_por_mulher": True,
                "taxa_selic_referencia_aa_pct": "14.75",
            },
        )
        assert r_acr.status_code == 200
        assert r_acr.json()["procred360_limite_credito_estimado"] == "150000.00"
        assert r_acr.json()["procred360_taxa_max_estimada_aa_pct"] == "19.75"

        r_move = client.post(
            "/api/v1/move-brasil?data_referencia=2026-10-15",
            json={
                "modalidade": "aplicativos_taxistas",
                "perfil": "motorista_aplicativo",
                "meses_atividade_mesma_plataforma_ou_empresa": 6,
                "corridas_ou_entregas_periodo": 120,
                "valor_veiculo": "180000.00",
                "mulher_condutora": True,
            },
        )
        assert r_move.status_code == 200
        assert r_move.json()["elegivel_habilitacao"] is True
        assert r_move.json()["teto_financiamento_referencia"] == "200000.00"

        r_rcb = client.post(
            "/api/v1/reforma-casa-brasil?data_referencia=2026-10-15",
            json={
                "renda_familiar_bruta_mensal": "4500.00",
                "valor_credito_solicitado": "20000.00",
                "prazo_meses": 72,
                "idade_anos": 38,
                "sistema_amortizacao": "price",
            },
        )
        assert r_rcb.status_code == 200
        assert r_rcb.json()["taxa_mensal_pct"] == "0.99"
        assert r_rcb.json()["parcela_price_estimada"] == "389.76"

        r_fgts = client.post(
            "/api/v1/fgts-saque-aniversario?data_referencia=2026-10-15",
            json={
                "saldo_fgts_total": "10000.00",
                "mes_aniversario": 6,
                "cenario_demissao": "sem_justa_causa",
            },
        )
        assert r_fgts.status_code == 200
        assert r_fgts.json()["valor_saque_aniversario_anual"] == "2650.00"
        assert r_fgts.json()["data_efetivacao_retorno_rescisao"] == "2028-11-01"

        r_pl = client.post(
            "/api/v1/passe-livre-pcd?data_referencia=2026-10-15",
            json={
                "renda_familiar_bruta_mensal": "1621.00",
                "membros_familia": 1,
                "cadunico_ativo": True,
            },
        )
        assert r_pl.status_code == 200
        assert r_pl.json()["status"] == "eligible"

        r_veh = client.post(
            "/api/v1/isencao-veiculo-pcd?data_referencia=2027-01-15",
            json={
                "preco_publico_veiculo": "140000.00",
                "tipo_deficiencia": "fisica",
                "financiamento_bancario": True,
                "potencia_cv": 116,
            },
        )
        assert r_veh.status_code == 200
        assert r_veh.json()["regime_federal"] == "reforma_tributaria_lc214"
        assert r_veh.json()["parcela_base_beneficio_federal_isenta"] == "100000.00"

        r_cnh = client.post(
            "/api/v1/cnh-social?data_referencia=2026-10-15",
            json={
                "idade": 22,
                "renda_familiar_bruta_mensal": "1200.00",
                "membros_familia": 3,
                "edital_detran_uf_aberto": False,
            },
        )
        assert r_cnh.status_code == 200
        assert r_cnh.json()["status"] == "eligible_pending_documentation"

        r_defeso = client.post(
            "/api/v1/seguro-defeso?data_referencia=2026-10-15",
            json={
                "rgp_ativo_homologado_meses": 24,
                "meses_comprovacao_venda_ou_gps_12m": 8,
                "meses_duracao_defeso_estimada": 6,
                "calendario_defeso_uf_confirmado": True,
            },
        )
        assert r_defeso.status_code == 200
        assert r_defeso.json()["parcelas_estimadas"] == 5
        assert r_defeso.json()["valor_total_estimado"] == "8105.00"

        r_c_params_pre = client.get("/api/v1/consumidor/params?data_referencia=2026-06-15")
        assert r_c_params_pre.status_code == 200
        assert r_c_params_pre.json()["vigente"]["meta"]["version"] == "2026-01"

        r_c_params_pos = client.get("/api/v1/consumidor/params?data_referencia=2026-11-01")
        assert r_c_params_pos.status_code == 200
        assert r_c_params_pos.json()["vigente"]["meta"]["version"] == "2026-10"

        r_c_params_2027 = client.get("/api/v1/consumidor/params?data_referencia=2027-01-15")
        assert r_c_params_2027.status_code == 200
        assert r_c_params_2027.json()["vigente"]["meta"]["version"] == "2027-01"

        r_cdc = client.post(
            "/api/v1/consumidor/cdc?data_referencia=2026-10-15",
            json={
                "tipo_caso": "cobranca_indevida",
                "valor_cobrado_indevidamente": "200.00",
                "ja_pagou_cobranca_indevida": True,
            },
        )
        assert r_cdc.status_code == 200
        assert r_cdc.json()["devolucao_em_dobro"] is True
        assert r_cdc.json()["valor_restituicao_estimado"] == "400.00"

        r_anac = client.post(
            "/api/v1/consumidor/anac?data_referencia=2026-11-01",
            json={
                "tipo_ocorrencia": "pretericao",
                "tipo_voo": "domestico",
                "cotacao_des_brl": "7.50",
            },
        )
        assert r_anac.status_code == 200
        assert r_anac.json()["versao_regras_anac"] == "res_400_pos_813_2026"
        assert r_anac.json()["compensacao_pretericao_brl"] == "1875.00"

        r_aneel = client.post(
            "/api/v1/consumidor/aneel?data_referencia=2026-10-15",
            json={
                "tipo_ocorrencia": "interrupcao_continuidade",
                "zona": "urbana",
                "horas_sem_energia": "26.0",
            },
        )
        assert r_aneel.status_code == 200
        assert r_aneel.json()["compensacao_fatura_cabivel"] is True

        r_anatel = client.post(
            "/api/v1/consumidor/anatel?data_referencia=2026-10-15",
            json={
                "tipo_ocorrencia": "interrupcao_servico",
                "horas_sem_servico": "24.0",
                "valor_mensal_plano": "120.00",
            },
        )
        assert r_anatel.status_code == 200
        assert r_anatel.json()["desconto_interrupcao_estimado"] == "4.00"

        r_ans = client.post(
            "/api/v1/consumidor/ans?data_referencia=2026-10-15",
            json={
                "tipo_demanda": "negativa_fora_do_rol",
                "houve_pedido_previo_operadora": True,
            },
        )
        assert r_ans.status_code == 200
        assert r_ans.json()["criterios_adi7265_atendidos"] == 5

        r_s_params = client.get("/api/v1/saude/params?data_referencia=2026-10-15")
        assert r_s_params.status_code == 200
        assert r_s_params.json()["vigente"]["meta"]["version"] == "2026-10"
        assert (
            r_s_params.json()["vigente"]["farmacia_popular"]["versao_regulamento"]
            == "anexo_lxxvii_a_portaria_12091_2026"
        )

        r_fp = client.post(
            "/api/v1/saude/farmacia-popular?data_referencia=2026-10-15",
            json={
                "tipo_solicitacao": "medicamento_continuo",
                "indicacao_clinica": "hipertensao",
                "idade": 58,
            },
        )
        assert r_fp.status_code == 200
        assert r_fp.json()["status"] == "direito_configurado"
        assert r_fp.json()["gratuidade_percentual"] == 100

        r_ren = client.post(
            "/api/v1/saude/rename?data_referencia=2026-10-15",
            json={
                "componente_suspeito": "ceaf_especializado",
                "grupo_ceaf": "grupo_1a",
                "possui_lme_preenchido": True,
                "dias_desde_emissao_lme": 15,
                "possui_exames_pcdt": True,
                "possui_termo_esclarecimento_tcle": True,
            },
        )
        assert r_ren.status_code == 200
        assert r_ren.json()["componente_roteado"] == "ceaf_1a"

        r_falta = client.post(
            "/api/v1/saude/falta-sus?data_referencia=2026-10-15",
            json={
                "situacao_medicamento": "nao_incorporado_com_anvisa",
                "componente_incorporado": "nao_aplica",
                "custo_anual_estimado_pmvg": "420000.00",
                "possui_negativa_ou_protocolo_administrativo": True,
                "ilegalidade_ou_mora_conitec": True,
                "sem_substituto_no_sus": True,
                "evidencia_cientifica_alto_nivel": True,
                "laudo_imprescindibilidade_clinica": True,
                "incapacidade_financeira_paciente": True,
            },
        )
        assert r_falta.status_code == 200
        assert r_falta.json()["requisitos_tema6_cumpridos"] == 6
        assert r_falta.json()["competencia_judicial"]["justica_competente"] == "justica_federal"

        r_f_params = client.get("/api/v1/financeiro/params?data_referencia=2026-11-01")
        assert r_f_params.status_code == 200
        assert r_f_params.json()["vigente"]["meta"]["version"] == "2026-10"
        assert r_f_params.json()["vigente"]["pix_med"]["rastreamento_multicamadas_ativo"] is True

        r_pix = client.post(
            "/api/v1/financeiro/pix-med?data_referencia=2026-11-01",
            json={
                "tipo_ocorrencia": "golpe_pix_vitima",
                "dias_desde_evento": 2,
                "valor_afetado": "1500.00",
                "coacao_ou_falha_seguranca_banco": True,
            },
        )
        assert r_pix.status_code == 200
        assert r_pix.json()["med_elegivel"] is True

        r_rc = client.post(
            "/api/v1/financeiro/rotativo-consignado?data_referencia=2026-11-01",
            json={
                "modalidade": "rotativo_cartao",
                "valor_divida_original": "1000.00",
                "total_cobrado_com_juros": "2600.00",
            },
        )
        assert r_rc.status_code == 200
        assert r_rc.json()["excesso_acima_teto"] == "600.00"

        r_sup = client.post(
            "/api/v1/financeiro/superendividamento?data_referencia=2026-11-01",
            json={
                "renda_mensal_liquida": "2500.00",
                "parcelas_dividas_consumo_mensais": "2100.00",
            },
        )
        assert r_sup.status_code == 200
        assert r_sup.json()["compromete_minimo_existencial"] is True

        r_neg = client.post(
            "/api/v1/financeiro/negativacao?data_referencia=2026-11-01",
            json={"tipo_ocorrencia": "divida_paga_nao_baixada", "dias_uteis_apos_quitacao": 9},
        )
        assert r_neg.status_code == 200
        assert r_neg.json()["direito_exclusao_imediata"] is True


def test_zero_pii_sanitization_and_payload_limits() -> None:
    app = create_http_app()
    secret_cpf = "99988877766"
    secret_name = "Maria Confidencial"

    with TestClient(app) as client:
        r_pii = client.post(
            "/api/v1/checkup",
            json={"membros": [{"idade": 30, "cpf": secret_cpf, "nome": secret_name}]},
        )
        assert r_pii.status_code == 422
        assert secret_cpf not in r_pii.text
        assert secret_name not in r_pii.text
        assert r_pii.json()["error"] == "validation_error"

        r_anac_pii = client.post(
            "/api/v1/consumidor/anac",
            json={"tipo_ocorrencia": "atraso", "localizador_pnr": "SECRET-PNR-999"},
        )
        assert r_anac_pii.status_code == 422
        assert "SECRET-PNR-999" not in r_anac_pii.text

        r_ans_pii = client.post(
            "/api/v1/consumidor/ans",
            json={"tipo_demanda": "prazo_atendimento", "numero_carteirinha": "CARTEIRA-888"},
        )
        assert r_ans_pii.status_code == 422
        assert "CARTEIRA-888" not in r_ans_pii.text

        r_fp_pii = client.post(
            "/api/v1/saude/farmacia-popular",
            json={"tipo_solicitacao": "medicamento_continuo", "numero_cns": "700012345678901"},
        )
        assert r_fp_pii.status_code == 422
        assert "700012345678901" not in r_fp_pii.text

        r_falta_pii = client.post(
            "/api/v1/saude/falta-sus",
            json={"situacao_medicamento": "incorporado_em_falta", "prontuario": "PRONT-777"},
        )
        assert r_falta_pii.status_code == 422
        assert "PRONT-777" not in r_falta_pii.text

        r_pix_pii = client.post(
            "/api/v1/financeiro/pix-med",
            json={"tipo_ocorrencia": "golpe_pix_vitima", "chave_pix": "PIX-SECRET-555"},
        )
        assert r_pix_pii.status_code == 422
        assert "PIX-SECRET-555" not in r_pix_pii.text

        r_mcmv_pii = client.post(
            "/api/v1/mcmv",
            json={"renda_familiar_bruta_mensal": "2800.00", "cpf": secret_cpf},
        )
        assert r_mcmv_pii.status_code == 422
        assert secret_cpf not in r_mcmv_pii.text

        r_sal_pii = client.post(
            "/api/v1/salario-liquido",
            json={"salario_bruto": "5000.00", "cpf": secret_cpf},
        )
        assert r_sal_pii.status_code == 422
        assert secret_cpf not in r_sal_pii.text

        r_mei_pii = client.post(
            "/api/v1/mei",
            json={"categoria": "servicos", "cnpj": "12345678000199"},
        )
        assert r_mei_pii.status_code == 422
        assert "12345678000199" not in r_mei_pii.text

        r_comp_pii = client.post(
            "/api/v1/clt-vs-pj",
            json={
                "salario_clt_bruto": "12000.00",
                "faturamento_pj_mensal": "25000.00",
                "cpf": secret_cpf,
            },
        )
        assert r_comp_pii.status_code == 422
        assert secret_cpf not in r_comp_pii.text

        r_inc_pii = client.post(
            "/api/v1/inss-incapacidade",
            json={"media_salarios_contribuicao": "3000.00", "cpf": secret_cpf},
        )
        assert r_inc_pii.status_code == 422
        assert secret_cpf not in r_inc_pii.text

        r_edu_pii = client.post(
            "/api/v1/prouni-fies",
            json={
                "renda_familiar_bruta_mensal": "1500.00",
                "media_enem": "600.00",
                "cpf": secret_cpf,
            },
        )
        assert r_edu_pii.status_code == 422
        assert secret_cpf not in r_edu_pii.text

        r_paa_pii = client.post(
            "/api/v1/paa",
            json={"modalidade": "compra_direta", "cpf": secret_cpf},
        )
        assert r_paa_pii.status_code == 422
        assert secret_cpf not in r_paa_pii.text

        r_acr_pii = client.post(
            "/api/v1/acredita",
            json={"perfil_empreendedor": "mei", "cnpj": "12345678000199"},
        )
        assert r_acr_pii.status_code == 422
        assert "12345678000199" not in r_acr_pii.text

        r_move_pii = client.post(
            "/api/v1/move-brasil",
            json={"modalidade": "aplicativos_taxistas", "cnh": secret_cpf},
        )
        assert r_move_pii.status_code == 422
        assert secret_cpf not in r_move_pii.text

        r_pl_pii = client.post("/api/v1/passe-livre-pcd", json={"cpf": secret_cpf})
        assert r_pl_pii.status_code == 422
        assert secret_cpf not in r_pl_pii.text

        r_veh_pii = client.post(
            "/api/v1/isencao-veiculo-pcd",
            json={"preco_publico_veiculo": "140000.00", "cpf": secret_cpf},
        )
        assert r_veh_pii.status_code == 422
        assert secret_cpf not in r_veh_pii.text

        r_cnh_pii = client.post("/api/v1/cnh-social", json={"idade": 22, "cpf": secret_cpf})
        assert r_cnh_pii.status_code == 422
        assert secret_cpf not in r_cnh_pii.text

        r_defeso_pii = client.post("/api/v1/seguro-defeso", json={"nis": secret_cpf})
        assert r_defeso_pii.status_code == 422
        assert secret_cpf not in r_defeso_pii.text

        r_bad_json = client.post(
            "/api/v1/checkup",
            content=b"{invalid json",
            headers={"Content-Type": "application/json"},
        )
        assert r_bad_json.status_code == 400

        oversized = json.dumps({"membros": [{"idade": 30}]}) + (" " * (MAX_JSON_BODY_BYTES + 10))
        r_big = client.post(
            "/api/v1/checkup",
            content=oversized.encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        assert r_big.status_code == 413


def test_mcp_streamable_http_stateless_roundtrip() -> None:
    app = create_http_app()
    with TestClient(app) as client:
        init_res = client.post(
            "/mcp",
            headers=_mcp_headers(),
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-11-25",
                    "capabilities": {},
                    "clientInfo": {"name": "pytest-http", "version": "1.0.0"},
                },
            },
        )
        assert init_res.status_code == 200
        init_payload = _extract_jsonrpc_body(init_res.text)
        negotiated_version = init_payload["result"]["protocolVersion"]

        list_res = client.post(
            "/mcp",
            headers=_mcp_headers(negotiated_version),
            json={
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/list",
                "params": {},
            },
        )
        assert list_res.status_code == 200
        tools_payload = _extract_jsonrpc_body(list_res.text)
        tool_names = {t["name"] for t in tools_payload["result"]["tools"]}
        assert len(tool_names) == 59
        assert "simular_tarifa_branca_aneel" in tool_names
        assert "consultar_tarifas_aneel" in tool_names
        assert "checkup_direitos_familia" in tool_names
        assert "simular_paa" in tool_names
        assert "avaliar_programa_acredita" in tool_names
        assert "avaliar_move_brasil" in tool_names
        assert "simular_reforma_casa_brasil" in tool_names
        assert "simular_saque_aniversario_fgts" in tool_names
        assert "simular_passe_livre_pcd" in tool_names
        assert "simular_isencao_veiculo_pcd" in tool_names
        assert "avaliar_cnh_social" in tool_names
        assert "avaliar_seguro_defeso" in tool_names
        assert "avaliar_cdc_consumidor" in tool_names
        assert "avaliar_voo_anac" in tool_names
        assert "avaliar_energia_aneel" in tool_names
        assert "avaliar_telecom_anatel" in tool_names
        assert "avaliar_plano_saude_ans" in tool_names
        assert "avaliar_farmacia_popular" in tool_names
        assert "avaliar_rename_sus" in tool_names
        assert "avaliar_falta_medicamento_sus" in tool_names
        assert "avaliar_inquilinato" in tool_names
        assert "avaliar_distrato_imovel" in tool_names
        assert "simular_empregado_domestico" in tool_names
        assert "avaliar_adicionais_clt" in tool_names
        assert "avaliar_onibus_antt" in tool_names
        assert "avaliar_transito_ctb" in tool_names
        assert "avaliar_prioridades_meia_entrada" in tool_names
        assert "avaliar_pix_med_banco" in tool_names
        assert "avaliar_rotativo_consignado" in tool_names
        assert "avaliar_superendividamento" in tool_names
        assert "avaliar_negativacao_spc_serasa" in tool_names
        assert "avaliar_ir_doenca_grave" in tool_names
        assert "avaliar_irpf_anual" in tool_names
        assert "avaliar_cashback_reforma" in tool_names
        assert "avaliar_gratuidade_acesso" in tool_names
        assert "avaliar_pensao_alimenticia" in tool_names
        assert "simular_minha_casa_minha_vida" in tool_names
        assert "calcular_salario_liquido_irrf" in tool_names
        assert "simular_rescisao_clt" in tool_names
        assert "calcular_ferias_clt" in tool_names
        assert "calcular_decimo_terceiro" in tool_names
        assert "simular_mei" in tool_names
        assert "comparar_clt_pj" in tool_names
        assert "simular_auxilio_incapacidade" in tool_names
        assert "simular_salario_maternidade" in tool_names
        assert "simular_pensao_morte" in tool_names
        assert "avaliar_prouni_fies" in tool_names
        assert "simular_pe_de_meia_licenciaturas" in tool_names

        call_res = client.post(
            "/mcp",
            headers=_mcp_headers(negotiated_version),
            json={
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "calcular_bolsa_familia",
                    "arguments": {
                        "perfil": {
                            "membros": [
                                {"idade": 31, "renda_mensal": "400.00"},
                                {"idade": 17},
                                {"idade": 4},
                                {"idade": 0, "idade_meses": 4},
                            ]
                        },
                        "data_referencia": "2026-10-15",
                    },
                },
            },
        )
        assert call_res.status_code == 200
        call_payload = _extract_jsonrpc_body(call_res.text)
        result_obj = call_payload["result"]
        assert result_obj.get("isError", False) is False
        bf_json = json.loads(result_obj["content"][0]["text"])
        assert bf_json["valor_mensal"] == "1153.00"

        pii_res = client.post(
            "/mcp",
            headers=_mcp_headers(negotiated_version),
            json={
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "calcular_bolsa_familia",
                    "arguments": {
                        "perfil": {"membros": [{"idade": 30, "cpf": "12345678900"}]},
                    },
                },
            },
        )
        assert pii_res.status_code == 200
        pii_payload = _extract_jsonrpc_body(pii_res.text)
        assert pii_payload["result"]["isError"] is True


def test_openapi_schema_and_docs_endpoints() -> None:
    app = create_http_app()
    with TestClient(app) as client:
        spec_resp = client.get("/openapi.json")
        assert spec_resp.status_code == 200
        assert spec_resp.headers["x-content-type-options"] == "nosniff"
        assert spec_resp.headers["x-robots-tag"] == "noindex, nofollow"
        spec = spec_resp.json()
        assert spec["openapi"] == "3.1.0"
        assert spec["info"]["version"] == __version__

        expected_paths = {
            "/health",
            "/api/v1/params",
            "/api/v1/checkup",
            "/api/v1/bolsa-familia",
            "/api/v1/bpc-loas",
            "/api/v1/simular-emprego-bf",
            "/api/v1/seguro-desemprego",
            "/api/v1/abono-salarial",
            "/api/v1/inss-aposentadoria",
            "/api/v1/pronaf",
            "/api/v1/mcmv",
            "/api/v1/reforma-casa-brasil",
            "/api/v1/salario-liquido",
            "/api/v1/rescisao-clt",
            "/api/v1/fgts-saque-aniversario",
            "/api/v1/ferias",
            "/api/v1/decimo-terceiro",
            "/api/v1/mei",
            "/api/v1/clt-vs-pj",
            "/api/v1/inss-incapacidade",
            "/api/v1/inss-maternidade",
            "/api/v1/inss-pensao-morte",
            "/api/v1/prouni-fies",
            "/api/v1/pe-de-meia-licenciaturas",
            "/api/v1/paa",
            "/api/v1/acredita",
            "/api/v1/move-brasil",
            "/api/v1/passe-livre-pcd",
            "/api/v1/isencao-veiculo-pcd",
            "/api/v1/cnh-social",
            "/api/v1/seguro-defeso",
            "/api/v1/consumidor/params",
            "/api/v1/consumidor/cdc",
            "/api/v1/consumidor/anac",
            "/api/v1/consumidor/aneel",
            "/api/v1/consumidor/aneel/tarifa-branca",
            "/api/v1/consumidor/aneel/catalogo/status",
            "/api/v1/consumidor/aneel/tarifas",
            "/api/v1/consumidor/anatel",
            "/api/v1/consumidor/ans",
            "/api/v1/saude/params",
            "/api/v1/saude/farmacia-popular",
            "/api/v1/saude/rename",
            "/api/v1/saude/falta-sus",
            "/api/v1/saude/catalogo/status",
            "/api/v1/saude/anvisa/genericos",
            "/api/v1/saude/cnes/unidades",
            "/api/v1/financeiro/params",
            "/api/v1/financeiro/pix-med",
            "/api/v1/financeiro/rotativo-consignado",
            "/api/v1/financeiro/superendividamento",
            "/api/v1/financeiro/negativacao",
            "/api/v1/financeiro/juros-bancarios",
            "/api/v1/financeiro/bcb-rdr",
            "/api/v1/financeiro/bcb/status",
            "/api/v1/tributario/params",
            "/api/v1/tributario/ir-doenca-grave",
            "/api/v1/tributario/irpf-anual",
            "/api/v1/tributario/cashback",
            "/api/v1/justica/params",
            "/api/v1/justica/gratuidade",
            "/api/v1/justica/pensao",
            "/api/v1/inquilinato",
            "/api/v1/distrato-imovel",
            "/api/v1/empregado-domestico",
            "/api/v1/adicionais-clt",
            "/api/v1/onibus-antt",
            "/api/v1/transito-ctb",
            "/api/v1/prioridades-meia-entrada",
        }
        assert len(spec["paths"]) == 69
        assert expected_paths.issubset(set(spec["paths"].keys()))
        schemas = spec["components"]["schemas"]
        assert schemas["SalarioLiquidoInput"]["additionalProperties"] is False
        assert schemas["RescisaoCltInput"]["additionalProperties"] is False
        assert schemas["FeriasInput"]["additionalProperties"] is False
        assert schemas["DecimoTerceiroInput"]["additionalProperties"] is False
        assert schemas["MeiInput"]["additionalProperties"] is False
        assert schemas["ComparadorCltPjInput"]["additionalProperties"] is False
        assert schemas["IncapacidadeTemporariaInput"]["additionalProperties"] is False
        assert schemas["SalarioMaternidadeInput"]["additionalProperties"] is False
        assert schemas["PensaoMorteInput"]["additionalProperties"] is False
        assert schemas["ProuniFiesInput"]["additionalProperties"] is False
        assert schemas["PeDeMeiaLicenciaturasInput"]["additionalProperties"] is False
        assert schemas["PaaInput"]["additionalProperties"] is False
        assert schemas["AcreditaInput"]["additionalProperties"] is False
        assert schemas["MoveBrasilInput"]["additionalProperties"] is False
        assert schemas["ReformaCasaBrasilInput"]["additionalProperties"] is False
        assert schemas["FgtsSaqueAniversarioInput"]["additionalProperties"] is False
        assert schemas["PasseLivrePcdInput"]["additionalProperties"] is False
        assert schemas["IsencaoVeiculoPcdInput"]["additionalProperties"] is False
        assert schemas["CnhSocialInput"]["additionalProperties"] is False
        assert schemas["SeguroDefesoInput"]["additionalProperties"] is False
        assert schemas["CdcInput"]["additionalProperties"] is False
        assert schemas["AnacVooInput"]["additionalProperties"] is False
        assert schemas["AneelEnergiaInput"]["additionalProperties"] is False
        assert schemas["AnatelTelecomInput"]["additionalProperties"] is False
        assert schemas["AnsPlanoSaudeInput"]["additionalProperties"] is False
        assert schemas["FarmaciaPopularInput"]["additionalProperties"] is False
        assert schemas["RenameInput"]["additionalProperties"] is False
        assert schemas["FaltaSusInput"]["additionalProperties"] is False
        assert schemas["AnvisaGenericosInput"]["additionalProperties"] is False
        assert schemas["CnesUnidadesInput"]["additionalProperties"] is False
        assert schemas["PixMedBancoInput"]["additionalProperties"] is False
        assert schemas["RotativoConsignadoInput"]["additionalProperties"] is False
        assert schemas["SuperendividamentoInput"]["additionalProperties"] is False
        assert schemas["NegativacaoInput"]["additionalProperties"] is False
        assert schemas["IrDoencaGraveInput"]["additionalProperties"] is False
        assert schemas["IrpfAnualInput"]["additionalProperties"] is False
        assert schemas["CashbackReformaInput"]["additionalProperties"] is False
        assert schemas["GratuidadeAcessoInput"]["additionalProperties"] is False
        assert schemas["PensaoAlimenticiaInput"]["additionalProperties"] is False
        assert schemas["InquilinatoInput"]["additionalProperties"] is False
        assert schemas["DistratoImovelInput"]["additionalProperties"] is False
        assert schemas["EmpregadoDomesticoInput"]["additionalProperties"] is False
        assert schemas["AdicionaisCltInput"]["additionalProperties"] is False
        assert schemas["OnibusAnttInput"]["additionalProperties"] is False
        assert schemas["TransitoCtbInput"]["additionalProperties"] is False
        assert schemas["PrioridadesMeiaEntradaInput"]["additionalProperties"] is False
        assert schemas["HouseholdProfile"]["additionalProperties"] is False

        docs_resp = client.get("/docs")
        assert docs_resp.status_code == 200
        assert "text/html" in docs_resp.headers["content-type"]
        assert docs_resp.headers["x-content-type-options"] == "nosniff"
        assert docs_resp.headers["x-robots-tag"] == "noindex, nofollow"
        assert "./openapi.json" in docs_resp.text
        lowered = docs_resp.text.lower()
        assert "unpkg" not in lowered
        assert "jsdelivr" not in lowered
        assert "cdnjs" not in lowered


def test_v022_contratos_trabalho_http_endpoints_and_zero_pii() -> None:
    app = create_http_app()
    with TestClient(app) as client:
        r_inq = client.post(
            "/api/v1/inquilinato?data_referencia=2026-11-01",
            json={
                "cenario": "rescisao_multa_proporcional",
                "valor_aluguel": "2500.00",
                "prazo_contrato_meses": 30,
                "meses_cumpridos": 12,
            },
        )
        assert r_inq.status_code == 200
        assert r_inq.json()["multa_proporcional_devida"] == "4500.00"

        r_dist = client.post(
            "/api/v1/distrato-imovel?data_referencia=2026-11-01",
            json={
                "tipo_empreendimento": "incorporacao_sem_afetacao",
                "motivo_rescisao": "desistencia_comprador",
                "valor_efetivamente_pago": "100000.00",
                "percentual_multa_contratual": "40.00",
            },
        )
        assert r_dist.status_code == 200
        assert r_dist.json()["valor_a_restituir_estimado"] == "75000.00"

        r_dom = client.post(
            "/api/v1/empregado-domestico?data_referencia=2026-11-01",
            json={"salario_bruto": "1621.00", "dias_trabalhados_semana": 5},
        )
        assert r_dom.status_code == 200
        assert r_dom.json()["total_encargos_patronais"] == "324.20"

        r_adic = client.post(
            "/api/v1/adicionais-clt?data_referencia=2026-11-01",
            json={
                "salario_base": "2200.00",
                "divisor_mensal": 220,
                "horas_extras_50": "10.00",
            },
        )
        assert r_adic.status_code == 200
        assert r_adic.json()["valor_horas_extras_50"] == "150.00"

        r_pii_imob = client.post(
            "/api/v1/inquilinato",
            json={"matricula_imovel": "12345"},
        )
        assert r_pii_imob.status_code == 422
        assert "12345" not in r_pii_imob.text

        r_pii_dom = client.post(
            "/api/v1/empregado-domestico",
            json={"numero_dae": "999999"},
        )
        assert r_pii_dom.status_code == 422
        assert "999999" not in r_pii_dom.text


def test_v023_mobilidade_cidadania_http_endpoints_and_zero_pii() -> None:
    app = create_http_app()
    with TestClient(app) as client:
        r_antt = client.post(
            "/api/v1/onibus-antt?data_referencia=2026-11-01",
            json={
                "cenario": "bagagem",
                "valor_tarifa": "200.00",
                "peso_bagageiro_kg": "35.0",
                "ocorrencia_bagagem": "dano_parcial",
            },
        )
        assert r_antt.status_code == 200
        assert r_antt.json()["excesso_bagagem_kg"] == 5
        assert r_antt.json()["teto_indenizacao_bagagem_antt"] == "876.92"

        r_ctb = client.post(
            "/api/v1/transito-ctb?data_referencia=2026-11-01",
            json={"gravidade_infracao": "media", "sem_outras_infracoes_12m": True},
        )
        assert r_ctb.status_code == 200
        assert r_ctb.json()["elegivel_advertencia_obrigatoria_art267"] is True
        assert r_ctb.json()["valor_com_desconto_40_sne"] == "78.10"

        r_prio = client.post(
            "/api/v1/prioridades-meia-entrada?data_referencia=2026-11-01",
            json={
                "idade_anos": 82,
                "doenca_grave_lei_7713": True,
                "valor_ingresso_inteira": "120.00",
            },
        )
        assert r_prio.status_code == 200
        assert r_prio.json()["tem_superprioridade_80_mais"] is True
        assert r_prio.json()["valor_meia_entrada"] == "60.00"

        r_pii_ctb = client.post(
            "/api/v1/transito-ctb",
            json={"cnh": "01234567890"},
        )
        assert r_pii_ctb.status_code == 422
        assert "01234567890" not in r_pii_ctb.text

        r_pii_antt = client.post(
            "/api/v1/onibus-antt",
            json={"bilhete_onibus": "BIL-SECRET"},
        )
        assert r_pii_antt.status_code == 422
        assert "BIL-SECRET" not in r_pii_antt.text

        r_pii_prio = client.post(
            "/api/v1/prioridades-meia-entrada",
            json={"numero_ciptea": "CIP-SECRET"},
        )
        assert r_pii_prio.status_code == 422
        assert "CIP-SECRET" not in r_pii_prio.text


def test_financeiro_bcb_rest_and_openapi_endpoints(monkeypatch: pytest.MonkeyPatch) -> None:
    app = create_http_app(serve_web=False)
    with TestClient(app) as client:
        # Discovery map
        root = client.get("/")
        assert root.status_code == 200
        endpoints = root.json()["endpoints"]
        assert endpoints["financeiro_juros_bancarios"] == "/api/v1/financeiro/juros-bancarios"
        assert endpoints["financeiro_bcb_rdr"] == "/api/v1/financeiro/bcb-rdr"
        assert endpoints["financeiro_bcb_status"] == "/api/v1/financeiro/bcb/status"

        # OpenAPI spec presence & response codes
        spec = client.get("/openapi.json").json()
        paths = spec["paths"]
        assert "503" in paths["/api/v1/financeiro/juros-bancarios"]["post"]["responses"]
        assert "422" in paths["/api/v1/financeiro/juros-bancarios"]["post"]["responses"]
        assert "503" in paths["/api/v1/financeiro/bcb-rdr"]["post"]["responses"]
        assert "422" in paths["/api/v1/financeiro/bcb-rdr"]["post"]["responses"]
        assert "200" in paths["/api/v1/financeiro/bcb/status"]["get"]["responses"]

        # GET status (redacts filesystem path)
        st = client.get("/api/v1/financeiro/bcb/status")
        assert st.status_code == 200
        st_json = st.json()
        assert st_json["disponivel"] is True
        assert st_json["data_dir"] == "[local]"
        assert st_json["total_modalidades"] == 10
        assert st_json["total_instituicoes_rdr"] == 221

        # POST juros-bancarios happy path
        jb = client.post(
            "/api/v1/financeiro/juros-bancarios?data_referencia=2026-11-01",
            json={
                "modalidade": "veiculos_pf",
                "data_contratacao": "2026-06-15",
                "taxa_informada_pct": "3.50",
                "valor_financiado": "30000.00",
                "numero_parcelas": 48,
            },
        )
        assert jb.status_code == 200
        jb_json = jb.json()
        assert jb_json["fonte_dados_bcb"] == "catalogo_local"
        assert jb_json["enquadramento_tema_27"] == "discrepancia_relevante"

        # POST bcb-rdr happy path (Phase 2 snapshot with Consumidor.gov.br)
        rdr = client.post("/api/v1/financeiro/bcb-rdr", json={"consulta": "itau", "limite": 5})
        assert rdr.status_code == 200
        rdr_json = rdr.json()
        assert rdr_json["fonte_dados"] == "catalogo_local"
        assert rdr_json["total_encontrado"] >= 1
        assert "NÃO faz recomendação comercial" in rdr_json["aviso_nao_comercial"]
        assert rdr_json["consumidor_gov_disponivel"] is True
        assert "voluntária" in rdr_json["aviso_metodologico_consumidor_gov"]

        # Zero-PII 422 rejections (must not echo secrets)
        jb_pii = client.post(
            "/api/v1/financeiro/juros-bancarios",
            json={
                "modalidade": "veiculos_pf",
                "taxa_informada_pct": "2.50",
                "cpf": "12345678900",
                "nome": "MARIA SECRET",
            },
        )
        assert jb_pii.status_code == 422
        assert "12345678900" not in jb_pii.text
        assert "MARIA SECRET" not in jb_pii.text

        rdr_pii = client.post(
            "/api/v1/financeiro/bcb-rdr",
            json={"consulta": "itau", "cpf": "98765432100"},
        )
        assert rdr_pii.status_code == 422
        assert "98765432100" not in rdr_pii.text

        # Invalid input 422
        rdr_bad = client.post("/api/v1/financeiro/bcb-rdr", json={"consulta": "x"})
        assert rdr_bad.status_code == 422

        # 503 when BCB catalog is unavailable (and no manual rate provided)
        monkeypatch.setattr(
            "direitos_br.http_app.run_juros_bancarios",
            lambda profile, reference_date=None: _juros_unavailable_stub(profile, reference_date),
        )
        monkeypatch.setattr(
            "direitos_br.http_app.run_consultar_instituicao_bcb_rdr",
            lambda profile: _rdr_unavailable_stub(profile),
        )
        assert (
            client.post(
                "/api/v1/financeiro/juros-bancarios",
                json={"modalidade": "veiculos_pf", "taxa_informada_pct": "2.50"},
            ).status_code
            == 503
        )
        assert (
            client.post(
                "/api/v1/financeiro/juros-bancarios",
                json={
                    "modalidade": "veiculos_pf",
                    "taxa_informada_pct": "2.50",
                    "taxa_media_bcb_manual_am_pct": "2.00",
                },
            ).status_code
            == 200
        )
        assert (
            client.post("/api/v1/financeiro/bcb-rdr", json={"consulta": "itau"}).status_code == 503
        )


def _juros_unavailable_stub(profile: Any, reference_date: Any) -> Any:
    from pathlib import Path

    from direitos_br.domains.financeiro import run_juros_bancarios as real_run

    return real_run(
        profile,
        reference_date=reference_date,
        data_dir=Path("/tmp/direitos-br-missing-bcb-catalog-test"),
    )


def _rdr_unavailable_stub(profile: Any) -> Any:
    from pathlib import Path

    from direitos_br.domains.financeiro import run_consultar_instituicao_bcb_rdr as real_run

    return real_run(profile, data_dir=Path("/tmp/direitos-br-missing-bcb-catalog-test"))
