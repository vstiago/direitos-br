"""Testes de integração do servidor MCP (SDK v2) em memória e via subprocesso stdio real."""

from __future__ import annotations

import json
import sys

import anyio
from mcp import Client, StdioServerParameters
from mcp.types import TextContent, TextResourceContents

from direitos_br.domains.consumidor import load_consumidor_params
from direitos_br.domains.financeiro import load_financeiro_params
from direitos_br.domains.justica import load_justica_params
from direitos_br.domains.saude import load_saude_params
from direitos_br.domains.tributario import load_tributario_params
from direitos_br.mcp_server import mcp
from direitos_br.params import load_params


def test_mcp_in_memory_tools_annotations_and_resource() -> None:
    async def _run() -> None:
        async with Client(mcp) as client:
            tools_res = await client.list_tools()
            tool_names = {tool.name for tool in tools_res.tools}
            assert tool_names == {
                "checkup_direitos_familia",
                "calcular_bolsa_familia",
                "simular_transicao_emprego_bolsa_familia",
                "auditar_bpc_loas",
                "verificar_tarifas_e_gas",
                "verificar_educacao_e_direitos_extras",
                "calcular_seguro_desemprego",
                "verificar_abono_salarial_pis_pasep",
                "simular_aposentadoria_inss",
                "verificar_pronaf",
                "simular_minha_casa_minha_vida",
                "calcular_salario_liquido_irrf",
                "simular_rescisao_clt",
                "calcular_ferias_clt",
                "calcular_decimo_terceiro",
                "simular_mei",
                "comparar_clt_pj",
                "simular_auxilio_incapacidade",
                "simular_salario_maternidade",
                "simular_pensao_morte",
                "avaliar_prouni_fies",
                "simular_pe_de_meia_licenciaturas",
                "simular_paa",
                "avaliar_programa_acredita",
                "avaliar_move_brasil",
                "simular_reforma_casa_brasil",
                "simular_saque_aniversario_fgts",
                "simular_passe_livre_pcd",
                "simular_isencao_veiculo_pcd",
                "avaliar_cnh_social",
                "avaliar_seguro_defeso",
                "avaliar_cdc_consumidor",
                "avaliar_voo_anac",
                "avaliar_energia_aneel",
                "simular_tarifa_branca_aneel",
                "consultar_tarifas_aneel",
                "avaliar_telecom_anatel",
                "avaliar_plano_saude_ans",
                "avaliar_farmacia_popular",
                "avaliar_rename_sus",
                "avaliar_falta_medicamento_sus",
                "avaliar_pix_med_banco",
                "avaliar_rotativo_consignado",
                "avaliar_superendividamento",
                "avaliar_negativacao_spc_serasa",
                "avaliar_juros_bancarios",
                "consultar_instituicao_bcb_rdr",
                "avaliar_ir_doenca_grave",
                "avaliar_irpf_anual",
                "avaliar_cashback_reforma",
                "avaliar_gratuidade_acesso",
                "avaliar_pensao_alimenticia",
                "avaliar_inquilinato",
                "avaliar_distrato_imovel",
                "simular_empregado_domestico",
                "avaliar_adicionais_clt",
                "avaliar_onibus_antt",
                "avaliar_transito_ctb",
                "avaliar_prioridades_meia_entrada",
            }
            for tool in tools_res.tools:
                assert tool.annotations is not None
                assert tool.annotations.read_only_hint is True
                assert tool.annotations.open_world_hint is False

            resources_res = await client.list_resources()
            uris = {str(res.uri) for res in resources_res.resources}
            assert "direitos://parametros/vigente" in uris
            assert "direitos://consumidor/parametros/vigente" in uris
            assert "direitos://saude/parametros/vigente" in uris
            assert "direitos://financeiro/parametros/vigente" in uris
            assert "direitos://financeiro/bcb/status" in uris
            assert "direitos://tributario/parametros/vigente" in uris
            assert "direitos://justica/parametros/vigente" in uris

            read_res = await client.read_resource("direitos://parametros/vigente")
            assert read_res.contents
            first_content = (
                read_res.content[0] if hasattr(read_res, "content") else read_res.contents[0]
            )
            assert isinstance(first_content, TextResourceContents)
            parsed = json.loads(first_content.text)
            assert parsed["vigente"]["meta"]["version"] == load_params().meta.version
            assert parsed["vigente"]["meta"]["version"] in {
                v["version"] for v in parsed["versoes_disponiveis"]
            }
            assert len(parsed["versoes_disponiveis"]) == 3

            cons_res = await client.read_resource("direitos://consumidor/parametros/vigente")
            assert cons_res.contents
            cons_content = (
                cons_res.content[0] if hasattr(cons_res, "content") else cons_res.contents[0]
            )
            assert isinstance(cons_content, TextResourceContents)
            cons_parsed = json.loads(cons_content.text)
            assert (
                cons_parsed["vigente"]["meta"]["version"] == load_consumidor_params().meta.version
            )
            assert cons_parsed["vigente"]["meta"]["version"] in {
                v["version"] for v in cons_parsed["versoes_disponiveis"]
            }
            assert len(cons_parsed["versoes_disponiveis"]) == 3

            saude_res = await client.read_resource("direitos://saude/parametros/vigente")
            assert saude_res.contents
            saude_content = (
                saude_res.content[0] if hasattr(saude_res, "content") else saude_res.contents[0]
            )
            assert isinstance(saude_content, TextResourceContents)
            saude_parsed = json.loads(saude_content.text)
            assert saude_parsed["vigente"]["meta"]["version"] == load_saude_params().meta.version
            assert saude_parsed["vigente"]["meta"]["version"] in {
                v["version"] for v in saude_parsed["versoes_disponiveis"]
            }
            assert len(saude_parsed["versoes_disponiveis"]) == 3

            fin_res = await client.read_resource("direitos://financeiro/parametros/vigente")
            assert fin_res.contents
            fin_content = fin_res.content[0] if hasattr(fin_res, "content") else fin_res.contents[0]
            assert isinstance(fin_content, TextResourceContents)
            fin_parsed = json.loads(fin_content.text)
            assert fin_parsed["vigente"]["meta"]["version"] == load_financeiro_params().meta.version
            assert fin_parsed["vigente"]["meta"]["version"] in {
                v["version"] for v in fin_parsed["versoes_disponiveis"]
            }
            assert len(fin_parsed["versoes_disponiveis"]) == 3

            trib_res = await client.read_resource("direitos://tributario/parametros/vigente")
            assert trib_res.contents
            trib_content = (
                trib_res.content[0] if hasattr(trib_res, "content") else trib_res.contents[0]
            )
            assert isinstance(trib_content, TextResourceContents)
            trib_parsed = json.loads(trib_content.text)
            assert (
                trib_parsed["vigente"]["meta"]["version"] == load_tributario_params().meta.version
            )
            assert trib_parsed["vigente"]["meta"]["version"] in {
                v["version"] for v in trib_parsed["versoes_disponiveis"]
            }
            assert len(trib_parsed["versoes_disponiveis"]) == 3

            just_res = await client.read_resource("direitos://justica/parametros/vigente")
            assert just_res.contents
            just_content = (
                just_res.content[0] if hasattr(just_res, "content") else just_res.contents[0]
            )
            assert isinstance(just_content, TextResourceContents)
            just_parsed = json.loads(just_content.text)
            assert just_parsed["vigente"]["meta"]["version"] == load_justica_params().meta.version
            assert just_parsed["vigente"]["meta"]["version"] in {
                v["version"] for v in just_parsed["versoes_disponiveis"]
            }
            assert len(just_parsed["versoes_disponiveis"]) == 3

    anyio.run(_run)


def test_all_6_domain_loaders_deterministic_rollover() -> None:
    from datetime import date

    loaders = (
        load_params,
        load_consumidor_params,
        load_saude_params,
        load_financeiro_params,
        load_tributario_params,
        load_justica_params,
    )
    for loader in loaders:
        assert loader(date(2026, 6, 15)).meta.version == "2026-01"
        assert loader(date(2026, 11, 1)).meta.version == "2026-10"
        assert loader(date(2027, 1, 15)).meta.version == "2027-01"


def test_mcp_real_stdio_subprocess_roundtrip_and_pii_rejection() -> None:
    async def _run() -> None:
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "direitos_br.mcp_server"],
        )
        async with Client(params) as client:
            tools_res = await client.list_tools()
            assert len(tools_res.tools) == 59
            assert "consultar_tarifas_aneel" in {t.name for t in tools_res.tools}

            # 1) Check-up completo em 2026-10
            checkup_res = await client.call_tool(
                "checkup_direitos_familia",
                {
                    "perfil": {
                        "membros": [
                            {"idade": 30, "renda_mensal": "200.00"},
                            {
                                "idade": 17,
                                "estudante_ensino_medio_publico": True,
                                "modalidade_ensino_medio": "regular",
                                "ano_ensino_medio": 3,
                            },
                            {"idade": 4},
                        ]
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert checkup_res.is_error is False
            assert checkup_res.content
            block = checkup_res.content[0]
            assert isinstance(block, TextContent)
            payload = json.loads(block.text)
            assert payload["versao_parametros"] == "2026-10"
            assert len(payload["programas"]) == 11

            # 2) Simulador de transição de emprego
            sim_res = await client.call_tool(
                "simular_transicao_emprego_bolsa_familia",
                {
                    "perfil": {
                        "membros": [
                            {"idade": 29},
                            {"idade": 8},
                            {"idade": 4},
                        ],
                        "recebe_bolsa_familia_atualmente": True,
                    },
                    "salario_bruto_proposto": "1621.00",
                    "data_referencia": "2026-10-15",
                },
            )
            assert sim_res.is_error is False
            sim_block = sim_res.content[0]
            assert isinstance(sim_block, TextContent)
            sim_data = json.loads(sim_block.text)
            assert sim_data["regime_pos_emprego"] == "regra_de_protecao"
            assert sim_data["meses_duracao_regra_protecao"] == 18

            # 3) Auditoria BPC/LOAS
            bpc_res = await client.call_tool(
                "auditar_bpc_loas",
                {
                    "perfil": {
                        "membros": [
                            {"idade": 68},
                            {"idade": 34, "renda_mensal": "650.00"},
                            {"idade": 10},
                        ],
                        "recebe_bolsa_familia_atualmente": True,
                        "bolsa_familia_valor_atual": "749.00",
                        "despesas_medicas_continuas_nao_supridas": "250.00",
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert bpc_res.is_error is False
            bpc_block = bpc_res.content[0]
            assert isinstance(bpc_block, TextContent)
            bpc_data = json.loads(bpc_block.text)
            assert bpc_data["bpc_programa"]["status"] == "potentially_eligible_judicial"

            # 4) Seguro-Desemprego via stdio
            sd_res = await client.call_tool(
                "calcular_seguro_desemprego",
                {
                    "perfil": {
                        "media_ultimos_3_salarios": "3703.99",
                        "meses_trabalhados_janela": 24,
                        "numero_solicitacao": 1,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert sd_res.is_error is False
            sd_block = sd_res.content[0]
            assert isinstance(sd_block, TextContent)
            sd_data = json.loads(sd_block.text)
            assert sd_data["valor_parcela"] == "2518.65"
            assert sd_data["quantidade_parcelas"] == 5

            # 5) Abono Salarial PIS/PASEP via stdio
            ab_res = await client.call_tool(
                "verificar_abono_salarial_pis_pasep",
                {
                    "perfil": {
                        "anos_cadastro_pis_pasep": 5,
                        "meses_trabalhados_ano_base": 3,
                        "remuneracao_media_mensal_ano_base": "2700.00",
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert ab_res.is_error is False
            ab_block = ab_res.content[0]
            assert isinstance(ab_block, TextContent)
            assert json.loads(ab_block.text)["valor_abono"] == "406.00"

            # 6) Simulador INSS via stdio (roteamento 2027-01 provisório)
            inss_res = await client.call_tool(
                "simular_aposentadoria_inss",
                {
                    "perfil": {
                        "sexo": "F",
                        "idade_anos": 63,
                        "tempo_contribuicao_anos": "30.0",
                        "media_salarial_desde_1994": "4000.00",
                    },
                    "data_referencia": "2027-01-15",
                },
            )
            assert inss_res.is_error is False
            inss_block = inss_res.content[0]
            assert isinstance(inss_block, TextContent)
            inss_data = json.loads(inss_block.text)
            assert inss_data["versao_parametros"] == "2027-01"
            assert inss_data["provisional"] is True

            # 7) PRONAF via stdio
            pronaf_res = await client.call_tool(
                "verificar_pronaf",
                {
                    "perfil": {
                        "renda_bruta_anual_familiar": "45000.00",
                        "producao_alimentos_cesta_basica_ou_organicos": True,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert pronaf_res.is_error is False
            pronaf_block = pronaf_res.content[0]
            assert isinstance(pronaf_block, TextContent)
            assert json.loads(pronaf_block.text)["elegivel_enquadramento_geral"] is True

            # 8) MCMV via stdio
            mcmv_res = await client.call_tool(
                "simular_minha_casa_minha_vida",
                {
                    "perfil": {
                        "area": "urbana",
                        "regiao": "nordeste",
                        "renda_familiar_bruta_mensal": "2800.00",
                        "cotista_fgts_36_meses": True,
                        "valor_imovel": "200000.00",
                        "valor_entrada_e_fgts": "20000.00",
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert mcmv_res.is_error is False
            mcmv_block = mcmv_res.content[0]
            assert isinstance(mcmv_block, TextContent)
            mcmv_data = json.loads(mcmv_block.text)
            assert mcmv_data["faixa"] == "faixa_1"
            assert mcmv_data["taxa_juros_anual_simulacao"] == "4.00"

            # 8b) Salário Líquido CLT / IRPF 2026 via stdio
            irrf_res = await client.call_tool(
                "calcular_salario_liquido_irrf",
                {
                    "perfil": {
                        "salario_bruto": "6500.00",
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert irrf_res.is_error is False
            irrf_block = irrf_res.content[0]
            assert isinstance(irrf_block, TextContent)
            irrf_data = json.loads(irrf_block.text)
            assert irrf_data["inss_descontado"] == "711.51"
            assert irrf_data["reducao_lei_15270_aplicada"] == "113.18"
            assert irrf_data["irrf_devido"] == "569.92"
            assert irrf_data["salario_liquido"] == "5218.57"

            # 8c) Rescisão CLT, Férias e 13º via stdio
            resc_res = await client.call_tool(
                "simular_rescisao_clt",
                {
                    "perfil": {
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
                    "data_referencia": "2026-10-15",
                },
            )
            assert resc_res.is_error is False
            resc_block = resc_res.content[0]
            assert isinstance(resc_block, TextContent)
            resc_data = json.loads(resc_block.text)
            assert resc_data["liquido_rescisao_trct"] == "25276.13"
            assert resc_data["total_geral_com_fgts"] == "55012.13"

            fer_res = await client.call_tool(
                "calcular_ferias_clt",
                {
                    "perfil": {
                        "salario_bruto": "3000.00",
                        "dias_gozo": 20,
                        "dias_abono_pecuniario": 10,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert fer_res.is_error is False
            fer_block = fer_res.content[0]
            assert isinstance(fer_block, TextContent)
            assert json.loads(fer_block.text)["valor_liquido"] == "3784.31"

            d13_res = await client.call_tool(
                "calcular_decimo_terceiro",
                {
                    "perfil": {"salario_bruto": "5000.00", "meses_trabalhados": 12},
                    "data_referencia": "2026-10-15",
                },
            )
            assert d13_res.is_error is False
            d13_block = d13_res.content[0]
            assert isinstance(d13_block, TextContent)
            assert json.loads(d13_block.text)["valor_liquido_total"] == "4498.49"

            mei_res = await client.call_tool(
                "simular_mei",
                {
                    "perfil": {
                        "categoria": "servicos",
                        "faturamento_anual_acumulado": "80000.00",
                        "despesas_comprovadas_anuais": "15000.00",
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert mei_res.is_error is False
            mei_block = mei_res.content[0]
            assert isinstance(mei_block, TextContent)
            mei_data = json.loads(mei_block.text)
            assert mei_data["das_mensal_total"] == "86.05"
            assert mei_data["parcela_isenta_irpf"] == "25600.00"
            assert mei_data["parcela_tributavel_irpf"] == "39400.00"

            comp_res = await client.call_tool(
                "comparar_clt_pj",
                {
                    "perfil": {
                        "salario_clt_bruto": "12000.00",
                        "beneficios_clt_mensais": "1000.00",
                        "faturamento_pj_mensal": "25000.00",
                        "regime_pj": "simples_fator_r",
                        "custos_fixos_pj_mensais": "300.00",
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert comp_res.is_error is False
            comp_block = comp_res.content[0]
            assert isinstance(comp_block, TextContent)
            comp_data = json.loads(comp_block.text)
            assert comp_data["pj_anexo_aplicado"] == "anexo_3"
            assert comp_data["pj_das_mensal"] == "2020.00"
            assert comp_data["regime_mais_vantajoso"] == "pj"

            inc_res = await client.call_tool(
                "simular_auxilio_incapacidade",
                {
                    "perfil": {
                        "media_salarios_contribuicao": "4000.00",
                        "dias_afastamento": 45,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert inc_res.is_error is False
            inc_block = inc_res.content[0]
            assert isinstance(inc_block, TextContent)
            assert json.loads(inc_block.text)["rmi_mensal"] == "3640.00"

            mat_res = await client.call_tool(
                "simular_salario_maternidade",
                {
                    "perfil": {
                        "categoria_segurada": "mei",
                        "contribuicoes_meses": 1,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert mat_res.is_error is False
            mat_block = mat_res.content[0]
            assert isinstance(mat_block, TextContent)
            assert json.loads(mat_block.text)["valor_total_estimado"] == "6484.00"

            pen_res = await client.call_tool(
                "simular_pensao_morte",
                {
                    "perfil": {
                        "valor_aposentadoria_ou_base_instituidor": "5000.00",
                        "numero_dependentes": 3,
                        "idade_conjuge_no_obito": 45,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert pen_res.is_error is False
            pen_block = pen_res.content[0]
            assert isinstance(pen_block, TextContent)
            pen_data = json.loads(pen_block.text)
            assert pen_data["valor_mensal_total"] == "4000.00"
            assert pen_data["duracao_conjuge_tipo"] == "vitalicia"

            prouni_res = await client.call_tool(
                "avaliar_prouni_fies",
                {
                    "perfil": {
                        "renda_familiar_bruta_mensal": "1500.00",
                        "numero_membros_familia": 3,
                        "media_enem": "680.00",
                        "cadunico_ativo": True,
                        "curso_licenciatura_ou_pedagogia": True,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert prouni_res.is_error is False
            prouni_block = prouni_res.content[0]
            assert isinstance(prouni_block, TextContent)
            prouni_data = json.loads(prouni_block.text)
            assert prouni_data["prouni_bolsa_percentual"] == 100
            assert prouni_data["fies_modalidade"] == "fies_social"

            pdm_lic_res = await client.call_tool(
                "simular_pe_de_meia_licenciaturas",
                {
                    "perfil": {
                        "media_enem": "680.00",
                        "forma_ingresso": "sisu",
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert pdm_lic_res.is_error is False
            pdm_lic_block = pdm_lic_res.content[0]
            assert isinstance(pdm_lic_block, TextContent)
            assert json.loads(pdm_lic_block.text)["total_acumulado_curso"] == "50400.00"

            paa_res = await client.call_tool(
                "simular_paa",
                {
                    "perfil": {
                        "modalidade": "compra_doacao_simultanea",
                        "participacao_dupla_cds": True,
                        "producao_organica_ou_agroecologica": True,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert paa_res.is_error is False
            paa_block = paa_res.content[0]
            assert isinstance(paa_block, TextContent)
            assert json.loads(paa_block.text)["limite_anual_aplicavel"] == "30000.00"

            acr_res = await client.call_tool(
                "avaliar_programa_acredita",
                {
                    "perfil": {
                        "perfil_empreendedor": "microempresa",
                        "faturamento_bruto_anual_anterior": "360000.00",
                        "empresa_liderada_por_mulher": True,
                        "taxa_selic_referencia_aa_pct": "14.75",
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert acr_res.is_error is False
            acr_block = acr_res.content[0]
            assert isinstance(acr_block, TextContent)
            assert json.loads(acr_block.text)["procred360_limite_credito_estimado"] == "150000.00"

            move_res = await client.call_tool(
                "avaliar_move_brasil",
                {
                    "perfil": {
                        "modalidade": "aplicativos_taxistas",
                        "perfil": "motorista_aplicativo",
                        "meses_atividade_mesma_plataforma_ou_empresa": 6,
                        "corridas_ou_entregas_periodo": 120,
                        "valor_veiculo": "180000.00",
                        "mulher_condutora": True,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert move_res.is_error is False
            move_block = move_res.content[0]
            assert isinstance(move_block, TextContent)
            assert json.loads(move_block.text)["teto_financiamento_referencia"] == "200000.00"

            rcb_res = await client.call_tool(
                "simular_reforma_casa_brasil",
                {
                    "perfil": {
                        "renda_familiar_bruta_mensal": "4500.00",
                        "valor_credito_solicitado": "20000.00",
                        "prazo_meses": 72,
                        "idade_anos": 38,
                        "sistema_amortizacao": "price",
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert rcb_res.is_error is False
            rcb_block = rcb_res.content[0]
            assert isinstance(rcb_block, TextContent)
            rcb_payload = json.loads(rcb_block.text)
            assert rcb_payload["taxa_mensal_pct"] == "0.99"
            assert rcb_payload["parcela_price_estimada"] == "389.76"

            fgts_res = await client.call_tool(
                "simular_saque_aniversario_fgts",
                {
                    "perfil": {
                        "saldo_fgts_total": "10000.00",
                        "mes_aniversario": 6,
                        "cenario_demissao": "sem_justa_causa",
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert fgts_res.is_error is False
            fgts_block = fgts_res.content[0]
            assert isinstance(fgts_block, TextContent)
            fgts_payload = json.loads(fgts_block.text)
            assert fgts_payload["valor_saque_aniversario_anual"] == "2650.00"
            assert fgts_payload["data_efetivacao_retorno_rescisao"] == "2028-11-01"

            pl_res = await client.call_tool(
                "simular_passe_livre_pcd",
                {
                    "perfil": {
                        "renda_familiar_bruta_mensal": "1621.00",
                        "membros_familia": 1,
                        "cadunico_ativo": True,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert pl_res.is_error is False
            pl_block = pl_res.content[0]
            assert isinstance(pl_block, TextContent)
            assert json.loads(pl_block.text)["status"] == "eligible"

            veh_res = await client.call_tool(
                "simular_isencao_veiculo_pcd",
                {
                    "perfil": {
                        "preco_publico_veiculo": "140000.00",
                        "tipo_deficiencia": "fisica",
                        "financiamento_bancario": True,
                        "potencia_cv": 116,
                    },
                    "data_referencia": "2027-01-15",
                },
            )
            assert veh_res.is_error is False
            veh_block = veh_res.content[0]
            assert isinstance(veh_block, TextContent)
            veh_payload = json.loads(veh_block.text)
            assert veh_payload["regime_federal"] == "reforma_tributaria_lc214"
            assert veh_payload["parcela_base_beneficio_federal_isenta"] == "100000.00"

            cnh_res = await client.call_tool(
                "avaliar_cnh_social",
                {
                    "perfil": {
                        "idade": 22,
                        "renda_familiar_bruta_mensal": "1200.00",
                        "membros_familia": 3,
                        "edital_detran_uf_aberto": False,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert cnh_res.is_error is False
            cnh_block = cnh_res.content[0]
            assert isinstance(cnh_block, TextContent)
            assert json.loads(cnh_block.text)["status"] == "eligible_pending_documentation"

            defeso_res = await client.call_tool(
                "avaliar_seguro_defeso",
                {
                    "perfil": {
                        "rgp_ativo_homologado_meses": 24,
                        "meses_comprovacao_venda_ou_gps_12m": 8,
                        "meses_duracao_defeso_estimada": 6,
                        "calendario_defeso_uf_confirmado": True,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert defeso_res.is_error is False
            defeso_block = defeso_res.content[0]
            assert isinstance(defeso_block, TextContent)
            assert json.loads(defeso_block.text)["valor_total_estimado"] == "8105.00"

            # 9) Rejeição estrita de PII via MCP stdio
            pii_res = await client.call_tool(
                "calcular_bolsa_familia",
                {
                    "perfil": {
                        "membros": [{"idade": 30, "cpf": "12345678900"}],
                    }
                },
            )
            assert pii_res.is_error is True

            pii_inss = await client.call_tool(
                "simular_aposentadoria_inss",
                {
                    "perfil": {
                        "sexo": "M",
                        "idade_anos": 65,
                        "tempo_contribuicao_anos": "35.0",
                        "nit": "12345678901",
                    }
                },
            )
            assert pii_inss.is_error is True

            pii_mcmv = await client.call_tool(
                "simular_minha_casa_minha_vida",
                {
                    "perfil": {
                        "renda_familiar_bruta_mensal": "2800.00",
                        "cpf": "12345678900",
                    }
                },
            )
            assert pii_mcmv.is_error is True

            pii_irrf = await client.call_tool(
                "calcular_salario_liquido_irrf",
                {
                    "perfil": {
                        "salario_bruto": "5000.00",
                        "nome": "Joao",
                    }
                },
            )
            assert pii_irrf.is_error is True

            pii_resc = await client.call_tool(
                "simular_rescisao_clt",
                {
                    "perfil": {
                        "salario_bruto": "5000.00",
                        "cpf": "12345678900",
                    }
                },
            )
            assert pii_resc.is_error is True

            pii_mei = await client.call_tool(
                "simular_mei",
                {
                    "perfil": {
                        "categoria": "servicos",
                        "cnpj": "12345678000199",
                    }
                },
            )
            assert pii_mei.is_error is True

            pii_comp = await client.call_tool(
                "comparar_clt_pj",
                {
                    "perfil": {
                        "salario_clt_bruto": "12000.00",
                        "faturamento_pj_mensal": "25000.00",
                        "cpf": "12345678900",
                    }
                },
            )
            assert pii_comp.is_error is True

            pii_inc = await client.call_tool(
                "simular_auxilio_incapacidade",
                {"perfil": {"media_salarios_contribuicao": "3000.00", "cpf": "12345678900"}},
            )
            assert pii_inc.is_error is True

            pii_mat = await client.call_tool(
                "simular_salario_maternidade",
                {"perfil": {"nome": "Maria"}},
            )
            assert pii_mat.is_error is True

            pii_pen = await client.call_tool(
                "simular_pensao_morte",
                {
                    "perfil": {
                        "valor_aposentadoria_ou_base_instituidor": "3000.00",
                        "nit": "12345678901",
                    }
                },
            )
            assert pii_pen.is_error is True

            pii_prouni = await client.call_tool(
                "avaliar_prouni_fies",
                {
                    "perfil": {
                        "renda_familiar_bruta_mensal": "1500.00",
                        "media_enem": "600.00",
                        "cpf": "12345678900",
                    }
                },
            )
            assert pii_prouni.is_error is True

            pii_pdm_lic = await client.call_tool(
                "simular_pe_de_meia_licenciaturas",
                {"perfil": {"media_enem": "680.00", "email": "x@y.com"}},
            )
            assert pii_pdm_lic.is_error is True

            pii_paa = await client.call_tool(
                "simular_paa",
                {"perfil": {"modalidade": "compra_direta", "cpf": "12345678900"}},
            )
            assert pii_paa.is_error is True

            pii_acredita = await client.call_tool(
                "avaliar_programa_acredita",
                {"perfil": {"perfil_empreendedor": "mei", "cnpj": "12345678000199"}},
            )
            assert pii_acredita.is_error is True

            pii_move = await client.call_tool(
                "avaliar_move_brasil",
                {"perfil": {"modalidade": "aplicativos_taxistas", "cnh": "12345678900"}},
            )
            assert pii_move.is_error is True

            pii_pl = await client.call_tool(
                "simular_passe_livre_pcd",
                {"perfil": {"cpf": "12345678900"}},
            )
            assert pii_pl.is_error is True

            pii_veh = await client.call_tool(
                "simular_isencao_veiculo_pcd",
                {"perfil": {"preco_publico_veiculo": "140000.00", "cpf": "12345678900"}},
            )
            assert pii_veh.is_error is True

            pii_cnh = await client.call_tool(
                "avaliar_cnh_social",
                {"perfil": {"idade": 22, "nome": "Carlos"}},
            )
            assert pii_cnh.is_error is True

            pii_defeso = await client.call_tool(
                "avaliar_seguro_defeso",
                {"perfil": {"nis": "12345678901"}},
            )
            assert pii_defeso.is_error is True

            cons_cdc_res = await client.call_tool(
                "avaliar_cdc_consumidor",
                {
                    "perfil": {
                        "tipo_caso": "cobranca_indevida",
                        "valor_cobrado_indevidamente": "150.00",
                        "ja_pagou_cobranca_indevida": True,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert cons_cdc_res.is_error is False
            cdc_block = cons_cdc_res.content[0]
            assert isinstance(cdc_block, TextContent)
            assert json.loads(cdc_block.text)["valor_restituicao_estimado"] == "300.00"

            cons_anac_res = await client.call_tool(
                "avaliar_voo_anac",
                {
                    "perfil": {"tipo_ocorrencia": "atraso", "horas_espera": "3.0"},
                    "data_referencia": "2026-11-01",
                },
            )
            assert cons_anac_res.is_error is False
            anac_block = cons_anac_res.content[0]
            assert isinstance(anac_block, TextContent)
            assert json.loads(anac_block.text)["versao_regras_anac"] == "res_400_pos_813_2026"

            cons_aneel_res = await client.call_tool(
                "avaliar_energia_aneel",
                {"perfil": {"tipo_ocorrencia": "corte_indevido"}, "data_referencia": "2026-10-15"},
            )
            assert cons_aneel_res.is_error is False

            cons_anatel_res = await client.call_tool(
                "avaliar_telecom_anatel",
                {
                    "perfil": {
                        "tipo_ocorrencia": "cancelamento",
                        "canal_cancelamento": "com_atendente",
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert cons_anatel_res.is_error is False

            cons_ans_res = await client.call_tool(
                "avaliar_plano_saude_ans",
                {"perfil": {"tipo_demanda": "prazo_atendimento"}, "data_referencia": "2026-10-15"},
            )
            assert cons_ans_res.is_error is False

            pii_anac = await client.call_tool(
                "avaliar_voo_anac",
                {"perfil": {"tipo_ocorrencia": "atraso", "localizador_pnr": "ABC123"}},
            )
            assert pii_anac.is_error is True

            saude_fp_res = await client.call_tool(
                "avaliar_farmacia_popular",
                {
                    "perfil": {
                        "tipo_solicitacao": "medicamento_continuo",
                        "indicacao_clinica": "hipertensao",
                        "idade": 58,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert saude_fp_res.is_error is False
            fp_block = saude_fp_res.content[0]
            assert isinstance(fp_block, TextContent)
            assert json.loads(fp_block.text)["gratuidade_percentual"] == 100

            saude_ren_res = await client.call_tool(
                "avaliar_rename_sus",
                {
                    "perfil": {
                        "componente_suspeito": "ceaf_especializado",
                        "grupo_ceaf": "grupo_1a",
                        "possui_lme_preenchido": True,
                        "dias_desde_emissao_lme": 10,
                        "possui_exames_pcdt": True,
                        "possui_termo_esclarecimento_tcle": True,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert saude_ren_res.is_error is False
            ren_block = saude_ren_res.content[0]
            assert isinstance(ren_block, TextContent)
            assert json.loads(ren_block.text)["componente_roteado"] == "ceaf_1a"

            saude_falta_res = await client.call_tool(
                "avaliar_falta_medicamento_sus",
                {
                    "perfil": {
                        "situacao_medicamento": "nao_incorporado_com_anvisa",
                        "componente_incorporado": "nao_aplica",
                        "custo_anual_estimado_pmvg": "420000.00",
                        "possui_negativa_ou_protocolo_administrativo": True,
                    },
                    "data_referencia": "2026-10-15",
                },
            )
            assert saude_falta_res.is_error is False
            falta_block = saude_falta_res.content[0]
            assert isinstance(falta_block, TextContent)
            assert json.loads(falta_block.text)["requisitos_tema6_cumpridos"] == 1

            pii_saude = await client.call_tool(
                "avaliar_farmacia_popular",
                {"perfil": {"tipo_solicitacao": "medicamento_continuo", "prontuario": "PRONT-9"}},
            )
            assert pii_saude.is_error is True

            fin_pix_res = await client.call_tool(
                "avaliar_pix_med_banco",
                {
                    "perfil": {
                        "tipo_ocorrencia": "golpe_pix_vitima",
                        "dias_desde_evento": 2,
                        "valor_afetado": "1500.00",
                    },
                    "data_referencia": "2026-11-01",
                },
            )
            assert fin_pix_res.is_error is False
            fin_pix_block = fin_pix_res.content[0]
            assert isinstance(fin_pix_block, TextContent)
            assert json.loads(fin_pix_block.text)["rastreamento_multicamadas_ativo"] is True

            fin_rot_res = await client.call_tool(
                "avaliar_rotativo_consignado",
                {
                    "perfil": {
                        "modalidade": "rotativo_cartao",
                        "valor_divida_original": "1000.00",
                        "total_cobrado_com_juros": "2600.00",
                    },
                    "data_referencia": "2026-11-01",
                },
            )
            assert fin_rot_res.is_error is False

            fin_sup_res = await client.call_tool(
                "avaliar_superendividamento",
                {
                    "perfil": {
                        "renda_mensal_liquida": "2200.00",
                        "parcelas_dividas_consumo_mensais": "1800.00",
                    },
                    "data_referencia": "2026-11-01",
                },
            )
            assert fin_sup_res.is_error is False

            fin_neg_res = await client.call_tool(
                "avaliar_negativacao_spc_serasa",
                {
                    "perfil": {
                        "tipo_ocorrencia": "divida_paga_nao_baixada",
                        "dias_uteis_apos_quitacao": 9,
                    },
                    "data_referencia": "2026-11-01",
                },
            )
            assert fin_neg_res.is_error is False

            pii_fin = await client.call_tool(
                "avaliar_pix_med_banco",
                {"perfil": {"tipo_ocorrencia": "golpe_pix_vitima", "chave_pix": "12345678900"}},
            )
            assert pii_fin.is_error is True

            antt_res = await client.call_tool(
                "avaliar_onibus_antt",
                {
                    "perfil": {
                        "cenario": "bagagem",
                        "valor_tarifa": "200.00",
                        "peso_bagageiro_kg": "35.0",
                        "ocorrencia_bagagem": "dano_parcial",
                    },
                    "data_referencia": "2026-11-01",
                },
            )
            assert antt_res.is_error is False
            antt_block = antt_res.content[0]
            assert isinstance(antt_block, TextContent)
            assert json.loads(antt_block.text)["teto_indenizacao_bagagem_antt"] == "876.92"

            ctb_res = await client.call_tool(
                "avaliar_transito_ctb",
                {
                    "perfil": {"gravidade_infracao": "media", "sem_outras_infracoes_12m": True},
                    "data_referencia": "2026-11-01",
                },
            )
            assert ctb_res.is_error is False
            ctb_block = ctb_res.content[0]
            assert isinstance(ctb_block, TextContent)
            assert json.loads(ctb_block.text)["elegivel_advertencia_obrigatoria_art267"] is True

            prio_res = await client.call_tool(
                "avaliar_prioridades_meia_entrada",
                {
                    "perfil": {"idade_anos": 82, "doenca_grave_lei_7713": True},
                    "data_referencia": "2026-11-01",
                },
            )
            assert prio_res.is_error is False
            prio_block = prio_res.content[0]
            assert isinstance(prio_block, TextContent)
            assert json.loads(prio_block.text)["tem_superprioridade_80_mais"] is True

            pii_ctb = await client.call_tool(
                "avaliar_transito_ctb",
                {"perfil": {"gravidade_infracao": "media", "cnh": "01234567890"}},
            )
            assert pii_ctb.is_error is True

    anyio.run(_run)
