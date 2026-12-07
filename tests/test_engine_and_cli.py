"""Testes integrados do orquestrador checkup e dos comandos Click CLI."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from click.testing import CliRunner

from direitos_br.cli import main
from direitos_br.engine import run_checkup
from direitos_br.models import HouseholdProfile, PersonProfile


def test_run_checkup_counts_all_11_programs() -> None:
    profile = HouseholdProfile(
        membros=[
            PersonProfile(idade=30, renda_mensal=Decimal("300.00"), pessoa_que_menstrua=True),
            PersonProfile(
                idade=17,
                estudante_ensino_medio_publico=True,
                modalidade_ensino_medio="regular",
                ano_ensino_medio=3,
            ),
            PersonProfile(idade=4),
        ]
    )
    report = run_checkup(profile, reference_date=date(2026, 10, 1))
    assert report.versao_parametros == "2026-10"
    assert len(report.programas) == 11
    assert report.total_elegiveis >= 6


def test_cli_params_demo_checkup_and_pii_rejection(tmp_path: Path) -> None:
    runner = CliRunner()

    res_params = runner.invoke(main, ["params", "--list"])
    assert res_params.exit_code == 0
    assert "2026-01" in res_params.output
    assert "2026-10" in res_params.output
    assert "2027-01 [PROVISÓRIO]" in res_params.output

    res_demo = runner.invoke(main, ["demo", "--date", "2026-10-01", "--json"])
    assert res_demo.exit_code == 0
    parsed_demo = json.loads(res_demo.output)
    assert len(parsed_demo) == 3
    caso2_bpc = next(
        p for p in parsed_demo[1]["checkup"]["programas"] if p["programa_id"] == "bpc_loas"
    )
    assert caso2_bpc["status"] == "potentially_eligible_judicial"

    valid_file = tmp_path / "familia.json"
    valid_file.write_text(
        json.dumps(
            {
                "membros": [
                    {"idade": 35, "renda_mensal": "200.00"},
                    {"idade": 5},
                ]
            }
        ),
        encoding="utf-8",
    )
    res_checkup = runner.invoke(
        main,
        ["checkup", "--input", str(valid_file), "--date", "2026-10-01", "--json"],
    )
    assert res_checkup.exit_code == 0
    report_json = json.loads(res_checkup.output)
    assert report_json["versao_parametros"] == "2026-10"
    assert len(report_json["programas"]) == 11

    pii_file = tmp_path / "pii.json"
    pii_file.write_text(
        json.dumps(
            {
                "membros": [{"idade": 35, "cpf": "12345678900"}],
            }
        ),
        encoding="utf-8",
    )
    res_pii = runner.invoke(main, ["checkup", "--input", str(pii_file)])
    assert res_pii.exit_code != 0
    assert "zero-PII" in res_pii.output


def test_cli_phase2_commands(tmp_path: Path) -> None:
    runner = CliRunner()

    sd_file = tmp_path / "sd.json"
    sd_file.write_text(
        json.dumps({"media_ultimos_3_salarios": "2500.00", "meses_trabalhados_janela": 24}),
        encoding="utf-8",
    )
    res_sd = runner.invoke(
        main, ["seguro-desemprego", "--input", str(sd_file), "--date", "2026-10-01", "--json"]
    )
    assert res_sd.exit_code == 0
    assert json.loads(res_sd.output)["quantidade_parcelas"] == 5

    ab_file = tmp_path / "abono.json"
    ab_file.write_text(
        json.dumps(
            {
                "anos_cadastro_pis_pasep": 6,
                "meses_trabalhados_ano_base": 4,
                "remuneracao_media_mensal_ano_base": "2200.00",
            }
        ),
        encoding="utf-8",
    )
    res_ab = runner.invoke(
        main, ["abono-salarial", "--input", str(ab_file), "--date", "2026-10-01", "--json"]
    )
    assert res_ab.exit_code == 0
    assert json.loads(res_ab.output)["valor_abono"] == "541.00"

    inss_file = tmp_path / "inss.json"
    inss_file.write_text(
        json.dumps({"sexo": "F", "idade_anos": 63, "tempo_contribuicao_anos": "30.0"}),
        encoding="utf-8",
    )
    res_inss = runner.invoke(
        main, ["inss", "--input", str(inss_file), "--date", "2027-01-01", "--json"]
    )
    assert res_inss.exit_code == 0
    inss_json = json.loads(res_inss.output)
    assert inss_json["versao_parametros"] == "2027-01"
    assert inss_json["provisional"] is True

    pronaf_file = tmp_path / "pronaf.json"
    pronaf_file.write_text(
        json.dumps(
            {
                "renda_bruta_anual_familiar": "40000.00",
                "producao_alimentos_cesta_basica_ou_organicos": True,
            }
        ),
        encoding="utf-8",
    )
    res_pronaf = runner.invoke(
        main, ["pronaf", "--input", str(pronaf_file), "--date", "2026-10-01", "--json"]
    )
    assert res_pronaf.exit_code == 0
    assert json.loads(res_pronaf.output)["elegivel_enquadramento_geral"] is True

    res_resc = runner.invoke(
        main,
        [
            "rescisao",
            "--bruto",
            "6000.00",
            "--anos",
            "5",
            "--meses-13",
            "6",
            "--ferias-vencidas",
            "1",
            "--meses-ferias",
            "4",
            "--saldo-fgts",
            "20000.00",
            "--adiantamento-13",
            "1000.00",
            "--date",
            "2026-10-15",
            "--json",
        ],
    )
    assert res_resc.exit_code == 0
    resc_json = json.loads(res_resc.output)
    assert resc_json["liquido_rescisao_trct"] == "25276.13"
    assert resc_json["total_geral_com_fgts"] == "55012.13"

    res_fer = runner.invoke(
        main,
        [
            "ferias",
            "--bruto",
            "3000.00",
            "--dias-gozo",
            "20",
            "--abono",
            "10",
            "--date",
            "2026-10-15",
            "--json",
        ],
    )
    assert res_fer.exit_code == 0
    assert json.loads(res_fer.output)["valor_liquido"] == "3784.31"

    res_13 = runner.invoke(
        main,
        ["decimo-terceiro", "--bruto", "5000.00", "--date", "2026-10-15"],
    )
    assert res_13.exit_code == 0
    assert "13º Salário CLT" in res_13.output
    assert "4.498,49" in res_13.output

    res_mei = runner.invoke(
        main,
        [
            "mei",
            "--categoria",
            "servicos",
            "--faturamento",
            "80000.00",
            "--despesas",
            "15000.00",
            "--date",
            "2026-10-15",
        ],
    )
    assert res_mei.exit_code == 0
    assert "MEI (2026-10)" in res_mei.output
    assert "86,05" in res_mei.output

    res_comp = runner.invoke(
        main,
        [
            "clt-vs-pj",
            "--clt-bruto",
            "12000.00",
            "--beneficios-clt",
            "1000.00",
            "--pj-faturamento",
            "25000.00",
            "--regime",
            "simples_fator_r",
            "--custos-pj",
            "300.00",
            "--date",
            "2026-10-15",
            "--json",
        ],
    )
    assert res_comp.exit_code == 0
    comp_json = json.loads(res_comp.output)
    assert comp_json["pj_anexo_aplicado"] == "anexo_3"
    assert comp_json["pj_das_mensal"] == "2020.00"
    assert comp_json["regime_mais_vantajoso"] == "pj"

    res_sf = runner.invoke(
        main,
        [
            "salario-liquido",
            "--bruto",
            "1800.00",
            "--dependentes-sf",
            "2",
            "--date",
            "2026-10-15",
        ],
    )
    assert res_sf.exit_code == 0
    assert "Salário-Família (2 cota(s))" in res_sf.output
    assert "135,08" in res_sf.output

    res_inc = runner.invoke(
        main,
        ["incapacidade", "--media", "4000.00", "--dias", "45", "--date", "2026-10-15", "--json"],
    )
    assert res_inc.exit_code == 0
    assert json.loads(res_inc.output)["valor_estimado_inss_periodo"] == "3640.00"

    res_mat = runner.invoke(
        main,
        [
            "salario-maternidade",
            "--categoria",
            "mei",
            "--contribuicoes",
            "1",
            "--date",
            "2026-10-15",
            "--json",
        ],
    )
    assert res_mat.exit_code == 0
    assert json.loads(res_mat.output)["valor_total_estimado"] == "6484.00"

    res_pen = runner.invoke(
        main,
        [
            "pensao-morte",
            "--base",
            "5000.00",
            "--dependentes",
            "3",
            "--idade-conjuge",
            "45",
            "--date",
            "2026-10-15",
        ],
    )
    assert res_pen.exit_code == 0
    assert "Pensão por Morte" in res_pen.output
    assert "4.000,00" in res_pen.output
    assert "Vitalícia" in res_pen.output

    res_prouni = runner.invoke(
        main,
        [
            "prouni-fies",
            "--renda-familiar",
            "1500.00",
            "--membros",
            "3",
            "--media-enem",
            "680.00",
            "--cadunico",
            "--licenciatura",
            "--date",
            "2026-10-15",
            "--json",
        ],
    )
    assert res_prouni.exit_code == 0
    prouni_json = json.loads(res_prouni.output)
    assert prouni_json["prouni_bolsa_percentual"] == 100
    assert prouni_json["fies_modalidade"] == "fies_social"

    res_pdm_lic = runner.invoke(
        main,
        [
            "pe-de-meia-licenciaturas",
            "--media-enem",
            "680.00",
            "--ingresso",
            "sisu",
            "--duracao-meses",
            "48",
            "--date",
            "2026-10-15",
            "--json",
        ],
    )
    assert res_pdm_lic.exit_code == 0
    assert json.loads(res_pdm_lic.output)["total_acumulado_curso"] == "50400.00"

    res_paa = runner.invoke(
        main,
        [
            "paa",
            "--modalidade",
            "compra_doacao_simultanea",
            "--dupla-cds",
            "--organico",
            "--date",
            "2026-10-15",
            "--json",
        ],
    )
    assert res_paa.exit_code == 0
    paa_json = json.loads(res_paa.output)
    assert paa_json["limite_anual_aplicavel"] == "30000.00"
    assert paa_json["acrescimo_organico_max_pct"] == "30.00"

    res_acredita = runner.invoke(
        main,
        [
            "acredita",
            "--perfil",
            "microempresa",
            "--faturamento",
            "360000.00",
            "--mulher-lideranca",
            "--selic",
            "14.75",
            "--date",
            "2026-10-15",
            "--json",
        ],
    )
    assert res_acredita.exit_code == 0
    acr_json = json.loads(res_acredita.output)
    assert acr_json["procred360_limite_credito_estimado"] == "150000.00"
    assert acr_json["procred360_taxa_max_estimada_aa_pct"] == "19.75"

    res_move = runner.invoke(
        main,
        [
            "move-brasil",
            "--modalidade",
            "aplicativos_taxistas",
            "--perfil",
            "motorista_aplicativo",
            "--meses-atividade",
            "6",
            "--viagens",
            "120",
            "--valor-veiculo",
            "180000.00",
            "--mulher",
            "--date",
            "2026-10-15",
            "--json",
        ],
    )
    assert res_move.exit_code == 0
    move_json = json.loads(res_move.output)
    assert move_json["elegivel_habilitacao"] is True
    assert move_json["teto_financiamento_referencia"] == "200000.00"

    res_rcb = runner.invoke(
        main,
        [
            "reforma-casa-brasil",
            "--renda",
            "4500.00",
            "--credito",
            "20000.00",
            "--prazo",
            "72",
            "--idade",
            "38",
            "--amortizacao",
            "price",
            "--date",
            "2026-10-15",
            "--json",
        ],
    )
    assert res_rcb.exit_code == 0
    rcb_json = json.loads(res_rcb.output)
    assert rcb_json["taxa_mensal_pct"] == "0.99"
    assert rcb_json["parcela_price_estimada"] == "389.76"

    res_fgts = runner.invoke(
        main,
        [
            "fgts-saque-aniversario",
            "--saldo",
            "10000.00",
            "--mes-aniversario",
            "6",
            "--demissao",
            "sem_justa_causa",
            "--date",
            "2026-10-15",
            "--json",
        ],
    )
    assert res_fgts.exit_code == 0
    fgts_json = json.loads(res_fgts.output)
    assert fgts_json["valor_saque_aniversario_anual"] == "2650.00"
    assert fgts_json["data_efetivacao_retorno_rescisao"] == "2028-11-01"

    res_pl = runner.invoke(
        main,
        [
            "passe-livre-pcd",
            "--renda-familiar",
            "1621.00",
            "--membros",
            "1",
            "--modal",
            "ferroviario",
            "--date",
            "2026-10-15",
            "--json",
        ],
    )
    assert res_pl.exit_code == 0
    pl_json = json.loads(res_pl.output)
    assert pl_json["status"] == "eligible"
    assert pl_json["limite_renda_per_capita"] == "1621.00"

    res_veh = runner.invoke(
        main,
        [
            "isencao-veiculo-pcd",
            "--preco",
            "140000.00",
            "--financiamento",
            "--potencia-cv",
            "116",
            "--date",
            "2027-01-15",
            "--json",
        ],
    )
    assert res_veh.exit_code == 0
    veh_json = json.loads(res_veh.output)
    assert veh_json["regime_federal"] == "reforma_tributaria_lc214"
    assert veh_json["parcela_base_beneficio_federal_isenta"] == "100000.00"
    assert veh_json["parcela_excedente_tributada_cbs_ibs"] == "40000.00"

    res_cnh = runner.invoke(
        main,
        [
            "cnh-social",
            "--idade",
            "22",
            "--renda-familiar",
            "1200.00",
            "--membros",
            "3",
            "--sem-edital-uf",
            "--date",
            "2026-10-15",
        ],
    )
    assert res_cnh.exit_code == 0
    assert "Detran" in res_cnh.output

    res_defeso = runner.invoke(
        main,
        [
            "seguro-defeso",
            "--rgp-meses",
            "24",
            "--meses-vendas",
            "8",
            "--duracao-meses",
            "6",
            "--calendario-uf-confirmado",
            "--date",
            "2026-10-15",
            "--json",
        ],
    )
    assert res_defeso.exit_code == 0
    defeso_json = json.loads(res_defeso.output)
    assert defeso_json["status"] == "eligible"
    assert defeso_json["parcelas_estimadas"] == 5
    assert defeso_json["valor_total_estimado"] == "8105.00"

    res_cons_params = runner.invoke(
        main, ["consumidor", "params", "--date", "2026-11-01", "--json"]
    )
    assert res_cons_params.exit_code == 0
    cons_params_json = json.loads(res_cons_params.output)
    assert cons_params_json["vigente"]["meta"]["version"] == "2026-10"
    assert cons_params_json["vigente"]["anac"]["assistencia_comunicacao_ativa"] is False
    assert len(cons_params_json["versoes_disponiveis"]) == 3

    res_cdc = runner.invoke(
        main,
        [
            "consumidor",
            "cdc",
            "--tipo-caso",
            "arrependimento",
            "--compra-fora-estabelecimento",
            "--dias-desde-recebimento",
            "4",
            "--valor-pago",
            "1000.00",
            "--valor-frete",
            "50.00",
            "--date",
            "2026-10-15",
            "--json",
        ],
    )
    assert res_cdc.exit_code == 0
    cdc_json = json.loads(res_cdc.output)
    assert cdc_json["status"] == "direito_configurado"
    assert cdc_json["valor_restituicao_estimado"] == "1050.00"

    res_anac = runner.invoke(
        main,
        [
            "consumidor",
            "anac",
            "--tipo-ocorrencia",
            "pretericao",
            "--tipo-voo",
            "domestico",
            "--cotacao-des",
            "7.50",
            "--date",
            "2026-11-01",
            "--json",
        ],
    )
    assert res_anac.exit_code == 0
    anac_json = json.loads(res_anac.output)
    assert anac_json["compensacao_pretericao_des"] == 250
    assert anac_json["compensacao_pretericao_brl"] == "1875.00"
    assert anac_json["versao_regras_anac"] == "res_400_pos_813_2026"

    res_aneel = runner.invoke(
        main,
        [
            "consumidor",
            "aneel",
            "--tipo-ocorrencia",
            "dano_eletrico_pid",
            "--dias-desde-dano",
            "15",
            "--refrigeracao",
            "--valor-dano",
            "2800.00",
            "--date",
            "2026-10-15",
            "--json",
        ],
    )
    assert res_aneel.exit_code == 0
    aneel_json = json.loads(res_aneel.output)
    assert aneel_json["prazo_vistoria_quantidade"] == 1
    assert aneel_json["prazo_vistoria_unidade"] == "dias_uteis"

    res_anatel = runner.invoke(
        main,
        [
            "consumidor",
            "anatel",
            "--tipo-ocorrencia",
            "contestacao_fatura",
            "--valor-contestado",
            "180.00",
            "--ja-pagou",
            "--date",
            "2026-10-15",
            "--json",
        ],
    )
    assert res_anatel.exit_code == 0
    anatel_json = json.loads(res_anatel.output)
    assert anatel_json["devolucao_em_dobro"] is True
    assert anatel_json["valor_restituicao_estimado"] == "360.00"

    res_ans_txt = runner.invoke(
        main,
        [
            "consumidor",
            "ans",
            "--tipo-demanda",
            "prazo_atendimento",
            "--categoria",
            "consulta_especialidade",
            "--dias-espera",
            "18",
            "--date",
            "2026-10-15",
        ],
    )
    assert res_ans_txt.exit_code == 0
    assert "ANS" in res_ans_txt.output
    assert "Juizado Especial" in res_ans_txt.output

    res_saude_params = runner.invoke(main, ["saude", "params", "--date", "2026-10-15", "--json"])
    assert res_saude_params.exit_code == 0
    saude_params_json = json.loads(res_saude_params.output)
    assert saude_params_json["vigente"]["meta"]["version"] == "2026-10"
    assert saude_params_json["vigente"]["farmacia_popular"]["total_itens_gratuitos"] == 41
    assert len(saude_params_json["versoes_disponiveis"]) == 3

    res_saude_fp = runner.invoke(
        main,
        [
            "saude",
            "farmacia-popular",
            "--tipo",
            "dignidade_menstrual",
            "--indicacao",
            "dignidade_menstrual",
            "--idade",
            "17",
            "--sem-receita",
            "--menstrua",
            "--cadunico",
            "--renda-total",
            "1400.00",
            "--membros",
            "3",
            "--estudante-publica",
            "--com-autorizacao",
            "--dias-autorizacao",
            "10",
            "--date",
            "2026-10-15",
            "--json",
        ],
    )
    assert res_saude_fp.exit_code == 0
    fp_json = json.loads(res_saude_fp.output)
    assert fp_json["status"] == "direito_configurado"
    assert fp_json["elegivel"] is True
    assert fp_json["gratuidade_percentual"] == 100

    res_saude_ren = runner.invoke(
        main,
        [
            "saude",
            "rename",
            "--componente",
            "ceaf_especializado",
            "--perfil",
            "doenca_rara_cronica_alto_custo",
            "--grupo-ceaf",
            "grupo_1a",
            "--lme",
            "--dias-lme",
            "15",
            "--exames-pcdt",
            "--tcle",
            "--date",
            "2026-10-15",
            "--json",
        ],
    )
    assert res_saude_ren.exit_code == 0
    ren_json = json.loads(res_saude_ren.output)
    assert ren_json["componente_roteado"] == "ceaf_1a"
    assert ren_json["vigencia_autorizacao_meses"] == 6

    res_saude_falta_txt = runner.invoke(
        main,
        [
            "saude",
            "falta-sus",
            "--situacao",
            "nao_incorporado_com_anvisa",
            "--componente",
            "nao_aplica",
            "--custo-anual",
            "420000.00",
            "--negativa",
            "--conitec-mora",
            "--sem-substituto",
            "--evidencia",
            "--laudo",
            "--incapacidade-financeira",
            "--date",
            "2026-10-15",
        ],
    )
    assert res_saude_falta_txt.exit_code == 0
    assert "STF" in res_saude_falta_txt.output
    assert "DPU" in res_saude_falta_txt.output
    assert "136" in res_saude_falta_txt.output

    res_antt = runner.invoke(
        main,
        [
            "onibus-antt",
            "--cenario",
            "bagagem",
            "--tarifa",
            "200.00",
            "--peso-bagageiro",
            "35.0",
            "--ocorrencia-bagagem",
            "dano_parcial",
            "--data-referencia",
            "2026-11-01",
            "--json",
        ],
    )
    assert res_antt.exit_code == 0
    antt_json = json.loads(res_antt.output)
    assert antt_json["excesso_bagagem_kg"] == 5
    assert antt_json["teto_indenizacao_bagagem_antt"] == "876.92"

    res_ctb = runner.invoke(
        main,
        [
            "transito-ctb",
            "--gravidade",
            "media",
            "--sem-outras-12m",
            "--data-referencia",
            "2026-11-01",
            "--json",
        ],
    )
    assert res_ctb.exit_code == 0
    ctb_json = json.loads(res_ctb.output)
    assert ctb_json["elegivel_advertencia_obrigatoria_art267"] is True
    assert ctb_json["valor_com_desconto_40_sne"] == "78.10"

    res_prio = runner.invoke(
        main,
        [
            "prioridades-meia-entrada",
            "--idade",
            "82",
            "--doenca-grave",
            "--ingresso-inteira",
            "120.00",
            "--data-referencia",
            "2026-11-01",
            "--json",
        ],
    )
    assert res_prio.exit_code == 0
    prio_json = json.loads(res_prio.output)
    assert prio_json["tem_superprioridade_80_mais"] is True
    assert prio_json["valor_meia_entrada"] == "60.00"
