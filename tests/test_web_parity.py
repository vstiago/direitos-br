"""Testes de paridade centavo-a-centavo entre o motor Python e `web/engine.js` via Node.js."""

from __future__ import annotations

import shutil
import subprocess
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

import pytest
from ecobr_kit.parity import NodeParityRunner

from direitos_br.cli import _demo_cases
from direitos_br.engine import (
    run_abono_salarial,
    run_acredita,
    run_checkup,
    run_cnh_social,
    run_comparador_clt_pj,
    run_decimo_terceiro,
    run_ferias,
    run_fgts_saque_aniversario,
    run_incapacidade_temporaria,
    run_inss_retirement,
    run_isencao_veiculo_pcd,
    run_mcmv,
    run_mei,
    run_move_brasil,
    run_paa,
    run_passe_livre_pcd,
    run_pe_de_meia_licenciaturas,
    run_pensao_morte,
    run_pronaf,
    run_prouni_fies,
    run_reforma_casa_brasil,
    run_rescisao_clt,
    run_salario_liquido,
    run_salario_maternidade,
    run_seguro_defeso,
    run_seguro_desemprego,
)
from direitos_br.models import (
    AbonoSalarialInput,
    AcreditaInput,
    CnhSocialInput,
    ComparadorCltPjInput,
    DecimoTerceiroInput,
    FeriasInput,
    FgtsSaqueAniversarioInput,
    HouseholdProfile,
    IncapacidadeTemporariaInput,
    InssProfile,
    IsencaoVeiculoPcdInput,
    McmvInput,
    MeiInput,
    MoveBrasilInput,
    PaaInput,
    PasseLivrePcdInput,
    PeDeMeiaLicenciaturasInput,
    PensaoMorteInput,
    PersonProfile,
    PronafProfile,
    ProuniFiesInput,
    ReformaCasaBrasilInput,
    RescisaoCltInput,
    SalarioLiquidoInput,
    SalarioMaternidadeInput,
    SeguroDefesoInput,
    SeguroDesempregoInput,
)
from direitos_br.params import load_params
from direitos_br.rules.bolsa_familia import simulate_bolsa_familia_job_transition
from direitos_br.rules.bpc_loas import evaluate_bpc_loas

ROOT_DIR = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT_DIR / "web"
ENGINE_JS = WEB_DIR / "engine.js"
PARAMS_JSON = WEB_DIR / "data" / "params.json"
EXPORT_SCRIPT = ROOT_DIR / "scripts" / "export_web_params.py"


_NODE_RUNNER: NodeParityRunner | None = None


def _run_node_batch(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    node_bin = shutil.which("node")
    assert node_bin is not None, "Node.js precisa estar instalado para validar web/engine.js"

    harness = (
        f"import fs from 'node:fs';\n"
        f"import * as eng from {ENGINE_JS.as_uri()!r};\n"
        f"const bundle = JSON.parse(fs.readFileSync({str(PARAMS_JSON)!r}, 'utf8'));\n"
        "const tasks = JSON.parse(fs.readFileSync(0, 'utf8'));\n"
        "const out = tasks.map((t) => {\n"
        "  if (t.kind === 'checkup') {\n"
        "    return {\n"
        "      checkup: eng.runCheckup(bundle, t.input, t.date),\n"
        "      bpc: eng.evaluateBpcLoas(bundle, t.input, t.date),\n"
        "    };\n"
        "  }\n"
        "  if (t.kind === 'job_sim') {\n"
        "    return eng.simulateBolsaFamiliaJobTransition(\n"
        "      bundle, t.input, t.salario, t.date, t.coorte ?? null\n"
        "    );\n"
        "  }\n"
        "  if (t.kind === 'seguro') return eng.evaluateSeguroDesemprego(bundle, t.input, t.date);\n"
        "  if (t.kind === 'abono') return eng.evaluateAbonoSalarial(bundle, t.input, t.date);\n"
        "  if (t.kind === 'inss') return eng.evaluateInssRetirement(bundle, t.input, t.date);\n"
        "  if (t.kind === 'pronaf') return eng.evaluatePronaf(bundle, t.input, t.date);\n"
        "  if (t.kind === 'mcmv') return eng.evaluateMcmv(bundle, t.input, t.date);\n"
        "  if (t.kind === 'salario_liquido') {\n"
        "    return eng.evaluateSalarioLiquido(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'rescisao_clt') {\n"
        "    return eng.evaluateRescisaoClt(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'ferias') {\n"
        "    return eng.evaluateFerias(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'decimo_terceiro') {\n"
        "    return eng.evaluateDecimoTerceiro(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'mei') {\n"
        "    return eng.evaluateMei(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'clt_vs_pj') {\n"
        "    return eng.evaluateComparadorCltPj(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'inss_incapacidade') {\n"
        "    return eng.evaluateIncapacidadeTemporaria(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'inss_maternidade') {\n"
        "    return eng.evaluateSalarioMaternidade(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'inss_pensao_morte') {\n"
        "    return eng.evaluatePensaoMorte(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'prouni_fies') {\n"
        "    return eng.evaluateProuniFies(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'pe_de_meia_licenciaturas') {\n"
        "    return eng.evaluatePeDeMeiaLicenciaturas(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'paa') {\n"
        "    return eng.evaluatePaa(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'acredita') {\n"
        "    return eng.evaluateAcredita(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'move_brasil') {\n"
        "    return eng.evaluateMoveBrasil(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'reforma_casa_brasil') {\n"
        "    return eng.evaluateReformaCasaBrasil(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'fgts_saque_aniversario') {\n"
        "    return eng.evaluateFgtsSaqueAniversario(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'passe_livre_pcd') {\n"
        "    return eng.evaluatePasseLivrePcd(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'isencao_veiculo_pcd') {\n"
        "    return eng.evaluateIsencaoVeiculoPcd(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'cnh_social') {\n"
        "    return eng.evaluateCnhSocial(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'seguro_defeso') {\n"
        "    return eng.evaluateSeguroDefeso(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'pii_check') {\n"
        "    try { eng.runCheckup(bundle, t.input, t.date); return { rejected: false }; }\n"
        "    catch (e) { return { rejected: true, message: e.message }; }\n"
        "  }\n"
        "  throw new Error('Unknown task: ' + t.kind);\n"
        "});\n"
        "process.stdout.write(JSON.stringify(out));\n"
    )
    global _NODE_RUNNER
    if _NODE_RUNNER is None:
        _NODE_RUNNER = NodeParityRunner(ROOT_DIR, min_node_major=22)
    parsed: list[dict[str, Any]] = _NODE_RUNNER.run_esm(harness, tasks)
    return parsed


def test_web_params_json_in_sync_with_toml() -> None:
    import sys

    proc = subprocess.run(
        [sys.executable, str(EXPORT_SCRIPT), "--check"],
        text=True,
        capture_output=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_across_all_demo_and_edge_households(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    demo_households = [profile for _title, profile, _sal in _demo_cases()]
    extra_households = [
        # Faixa 2 Desconto Social + BPC §14 aposentadoria 1 SM + Pé-de-Meia EJA + aparelho médico
        HouseholdProfile(
            membros=[
                PersonProfile(
                    idade=66,
                    recebe_aposentadoria_ate_1sm=True,
                    valor_aposentadoria_ate_1sm=Decimal("1621.00"),
                    usa_aparelho_medico_eletrico=True,
                ),
                PersonProfile(
                    idade=21,
                    estudante_ensino_medio_publico=True,
                    modalidade_ensino_medio="eja",
                    ano_ensino_medio=3,
                    renda_mensal=Decimal("900.00"),
                ),
                PersonProfile(idade=40, renda_mensal=Decimal("1200.00")),
            ],
            cadunico_inscrito=True,
            cadunico_meses_desde_atualizacao=8,
            consumo_energia_kwh_mes=110,
        ),
        # Regra de Proteção legada + desatualização CadÚnico (> 24m) + doador REDOME
        HouseholdProfile(
            membros=[
                PersonProfile(idade=34, renda_mensal=Decimal("1400.00"), doador_medula_ossea=True),
                PersonProfile(idade=9),
            ],
            cadunico_inscrito=True,
            cadunico_meses_desde_atualizacao=30,
            recebe_bolsa_familia_atualmente=True,
            bolsa_familia_coorte_protecao="pre_2025_07",
            meses_em_regra_protecao=10,
        ),
    ]
    all_households = [*demo_households, *extra_households]
    tasks = [
        {
            "kind": "checkup",
            "date": ref_date_str,
            "input": h.model_dump(mode="json"),
        }
        for h in all_households
    ]
    js_results = _run_node_batch(tasks)

    params = load_params(ref_date)
    for idx, (household, js_item) in enumerate(zip(all_households, js_results, strict=True)):
        py_report = run_checkup(household, reference_date=ref_date).model_dump(mode="json")
        js_report = js_item["checkup"]
        assert js_report == py_report, f"Divergência checkup caso {idx} em {ref_date_str}"

        py_bpc = evaluate_bpc_loas(household, params).model_dump(mode="json")
        assert js_item["bpc"] == py_bpc, f"Divergência BPC caso {idx} em {ref_date_str}"


def test_web_js_matches_python_job_transition_and_phase2_modules() -> None:
    ref_date_str = "2026-10-15"
    ref_date = date.fromisoformat(ref_date_str)
    params = load_params(ref_date)

    bf_profile = HouseholdProfile(
        membros=[
            PersonProfile(idade=29),
            PersonProfile(idade=8),
            PersonProfile(idade=4),
        ],
        recebe_bolsa_familia_atualmente=True,
    )
    job_cases: list[tuple[Decimal, Literal["post_2025_07", "pre_2025_07"] | None]] = [
        (Decimal("200.00"), None),
        (Decimal("1621.00"), "post_2025_07"),
        (Decimal("1621.00"), "pre_2025_07"),
        (Decimal("3500.00"), None),
    ]

    sd_cases = [
        SeguroDesempregoInput(
            modalidade="clt_formal",
            media_ultimos_3_salarios=Decimal("1500.00"),
            meses_trabalhados_janela=14,
        ),
        SeguroDesempregoInput(
            modalidade="clt_formal",
            media_ultimos_3_salarios=Decimal("2800.00"),
            meses_trabalhados_janela=10,
            numero_solicitacao=2,
        ),
        SeguroDesempregoInput(
            modalidade="clt_formal",
            media_ultimos_3_salarios=Decimal("4500.00"),
            meses_trabalhados_janela=26,
            numero_solicitacao=3,
        ),
        SeguroDesempregoInput(
            modalidade="domestico",
            media_ultimos_3_salarios=Decimal("1621.00"),
            meses_trabalhados_janela=18,
        ),
        SeguroDesempregoInput(
            modalidade="resgatado",
            media_ultimos_3_salarios=Decimal("0.00"),
            meses_trabalhados_janela=1,
        ),
        SeguroDesempregoInput(
            modalidade="clt_formal",
            dispensa_sem_justa_causa=False,
            media_ultimos_3_salarios=Decimal("2000.00"),
            meses_trabalhados_janela=12,
        ),
    ]

    abono_cases = [
        AbonoSalarialInput(
            anos_cadastro_pis_pasep=5,
            meses_trabalhados_ano_base=3,
            remuneracao_media_mensal_ano_base=Decimal("2700.00"),
        ),
        AbonoSalarialInput(
            anos_cadastro_pis_pasep=8,
            meses_trabalhados_ano_base=4,
            remuneracao_media_mensal_ano_base=Decimal("2200.00"),
            informado_rais_esocial=False,
        ),
        AbonoSalarialInput(
            anos_cadastro_pis_pasep=3,
            meses_trabalhados_ano_base=12,
            remuneracao_media_mensal_ano_base=Decimal("3000.00"),
        ),
    ]

    inss_cases = [
        (
            "2026-10-15",
            InssProfile(
                sexo="F",
                idade_anos=59,
                idade_meses_adicionais=6,
                tempo_contribuicao_anos=Decimal("33.5"),
                tempo_contribuicao_ate_2019_11_anos=Decimal("28.5"),
                media_salarial_desde_1994=Decimal("4200.00"),
            ),
        ),
        (
            "2027-01-15",
            InssProfile(
                sexo="M",
                idade_anos=60,
                tempo_contribuicao_anos=Decimal("37.0"),
                tempo_contribuicao_ate_2019_11_anos=Decimal("34.0"),
                professor_educacao_basica=True,
                media_salarial_desde_1994=Decimal("9500.00"),
            ),
        ),
        (
            "2026-10-15",
            InssProfile(
                sexo="F",
                idade_anos=56,
                tempo_contribuicao_anos=Decimal("16.0"),
                filiado_antes_reforma_2019=False,
                trabalhador_rural_segurado_especial=True,
            ),
        ),
    ]

    pronaf_cases = [
        PronafProfile(
            renda_bruta_anual_familiar=Decimal("45000.00"),
            producao_alimentos_cesta_basica_ou_organicos=True,
            proponente_idade=25,
            proponente_mulher=True,
            beneficiario_reforma_agraria_ou_credito_fundiario=True,
        ),
        PronafProfile(
            renda_bruta_anual_familiar=Decimal("300000.00"),
            area_modulos_fiscais=Decimal("3.5"),
            aquisicao_maquinas_pequenas=True,
            possui_caf_ativo=False,
        ),
        PronafProfile(
            renda_bruta_anual_familiar=Decimal("600000.00"),
            area_modulos_fiscais=Decimal("5.0"),
        ),
    ]

    tasks: list[dict[str, Any]] = []
    for salario, coorte in job_cases:
        tasks.append(
            {
                "kind": "job_sim",
                "date": ref_date_str,
                "input": bf_profile.model_dump(mode="json"),
                "salario": str(salario),
                "coorte": coorte,
            }
        )
    for sd in sd_cases:
        tasks.append({"kind": "seguro", "date": ref_date_str, "input": sd.model_dump(mode="json")})
    for ab in abono_cases:
        tasks.append({"kind": "abono", "date": ref_date_str, "input": ab.model_dump(mode="json")})
    for d_str, inp in inss_cases:
        tasks.append({"kind": "inss", "date": d_str, "input": inp.model_dump(mode="json")})
    for pr in pronaf_cases:
        tasks.append({"kind": "pronaf", "date": ref_date_str, "input": pr.model_dump(mode="json")})
    tasks.append(
        {
            "kind": "pii_check",
            "date": ref_date_str,
            "input": {"membros": [{"idade": 30, "cpf": "12345678900"}]},
        }
    )

    js_results = _run_node_batch(tasks)
    cursor = 0

    for salario, coorte in job_cases:
        py_sim = simulate_bolsa_familia_job_transition(
            bf_profile, salario, params, coorte_protecao=coorte
        ).model_dump(mode="json")
        assert js_results[cursor] == py_sim
        cursor += 1

    for sd in sd_cases:
        py_sd = run_seguro_desemprego(sd, reference_date=ref_date).model_dump(mode="json")
        assert js_results[cursor] == py_sd
        cursor += 1

    for ab in abono_cases:
        py_ab = run_abono_salarial(ab, reference_date=ref_date).model_dump(mode="json")
        assert js_results[cursor] == py_ab
        cursor += 1

    for d_str, inp in inss_cases:
        py_inss = run_inss_retirement(inp, reference_date=date.fromisoformat(d_str)).model_dump(
            mode="json"
        )
        assert js_results[cursor] == py_inss
        cursor += 1

    for pr in pronaf_cases:
        py_pr = run_pronaf(pr, reference_date=ref_date).model_dump(mode="json")
        assert js_results[cursor] == py_pr
        cursor += 1

    pii_out = js_results[cursor]
    assert pii_out["rejected"] is True
    assert "zero-PII" in pii_out["message"]


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_mcmv(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    mcmv_cases = [
        # Faixa 1 Urbana Nordeste com isenção BF/BPC
        McmvInput(
            area="urbana",
            regiao="nordeste",
            renda_familiar_bruta_mensal=Decimal("2500.00"),
            possui_bolsa_familia_ou_bpc=True,
            valor_imovel=Decimal("190000.00"),
            valor_entrada_e_fgts=Decimal("0.00"),
            prazo_meses=360,
        ),
        # Faixa 2 Norte cotista (juros midpoint 5.625%, subsídio 65 mil)
        McmvInput(
            area="urbana",
            regiao="norte",
            renda_familiar_bruta_mensal=Decimal("4500.00"),
            cotista_fgts_36_meses=True,
            valor_imovel=Decimal("250000.00"),
            valor_entrada_e_fgts=Decimal("30000.00"),
            prazo_meses=360,
        ),
        # Faixa 3 Sudeste com exclusão de benefícios e 420 meses
        McmvInput(
            area="urbana",
            regiao="sudeste",
            renda_familiar_bruta_mensal=Decimal("9000.00"),
            valor_beneficios_excluidos_mensal=Decimal("600.00"),
            cotista_fgts_36_meses=False,
            valor_imovel=Decimal("380000.00"),
            valor_entrada_e_fgts=Decimal("80000.00"),
            prazo_meses=420,
        ),
        # Faixa 4 Classe Média Sul (elegível pós-Portaria 333, inelegível em 2026-01)
        McmvInput(
            area="urbana",
            regiao="sul",
            renda_familiar_bruta_mensal=Decimal("12500.00"),
            valor_imovel=Decimal("550000.00"),
            valor_entrada_e_fgts=Decimal("110000.00"),
            prazo_meses=240,
        ),
        # Rural 1/2 Centro-Oeste não cotista
        McmvInput(
            area="rural",
            regiao="centro_oeste",
            renda_familiar_bruta_anual=Decimal("48000.00"),
            cotista_fgts_36_meses=False,
            valor_imovel=Decimal("200000.00"),
            valor_entrada_e_fgts=Decimal("40000.00"),
            prazo_meses=300,
        ),
        # Inelegível por não ser primeiro imóvel
        McmvInput(
            area="urbana",
            regiao="sudeste",
            renda_familiar_bruta_mensal=Decimal("2800.00"),
            valor_imovel=Decimal("180000.00"),
            primeiro_imovel=False,
        ),
    ]

    tasks = [
        {"kind": "mcmv", "date": ref_date_str, "input": item.model_dump(mode="json")}
        for item in mcmv_cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(mcmv_cases, js_results, strict=True)):
        py_out = run_mcmv(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência MCMV caso {idx} em {ref_date_str}"


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_salario_liquido(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        # Salário mínimo (R$ 1.621,00)
        SalarioLiquidoInput(salario_bruto=Decimal("1621.00")),
        # Exemplo 1 RFB (alíquota zero, simplificado, INSS manual)
        SalarioLiquidoInput(salario_bruto=Decimal("3036.00"), inss_manual=Decimal("257.73")),
        # Faixa de transição INSS R$ 3.000,00 automático
        SalarioLiquidoInput(salario_bruto=Decimal("3000.00")),
        # Teto exato de isenção Lei 15.270 (R$ 5.000,00)
        SalarioLiquidoInput(salario_bruto=Decimal("5000.00")),
        # Exemplo 4 RFB (R$ 6.000,00, legal supera simplificado)
        SalarioLiquidoInput(salario_bruto=Decimal("6000.00"), inss_manual=Decimal("649.60")),
        # Faixa gradual R$ 6.500,00 automático
        SalarioLiquidoInput(salario_bruto=Decimal("6500.00")),
        # Fronteira R$ 7.350,00 com dependentes, pensão e outros descontos
        SalarioLiquidoInput(
            salario_bruto=Decimal("7350.00"),
            numero_dependentes=2,
            pensao_alimenticia=Decimal("500.00"),
            outras_deducoes_legais=Decimal("120.55"),
            outros_descontos_folha=Decimal("100.00"),
        ),
        # Exemplo 5 RFB sem redução (R$ 7.607,20)
        SalarioLiquidoInput(salario_bruto=Decimal("7607.20"), inss_manual=Decimal("0.00")),
        # Acima do teto RGPS (R$ 9.000,00)
        SalarioLiquidoInput(salario_bruto=Decimal("9000.00")),
        # Salário-Família elegível (<= R$ 1.980,38, 2 dependentes)
        SalarioLiquidoInput(
            salario_bruto=Decimal("1800.00"),
            dependentes_salario_familia=2,
        ),
        # Salário-Família inelegível (> R$ 1.980,38, 2 dependentes)
        SalarioLiquidoInput(
            salario_bruto=Decimal("2500.00"),
            dependentes_salario_familia=2,
        ),
    ]

    tasks = [
        {"kind": "salario_liquido", "date": ref_date_str, "input": item.model_dump(mode="json")}
        for item in cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(cases, js_results, strict=True)):
        py_out = run_salario_liquido(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência Salário/IRRF caso {idx} em {ref_date_str}"


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_rescisao_clt(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        RescisaoCltInput(
            salario_bruto=Decimal("6000.00"),
            tipo_rescisao="sem_justa_causa",
            aviso_previo="indenizado",
            dias_trabalhados_no_mes=15,
            anos_completos_empresa=5,
            meses_trabalhados_no_ano=6,
            ferias_vencidas_periodos=1,
            meses_ferias_proporcionais=4,
            saldo_fgts=Decimal("20000.00"),
            adiantamento_13_recebido=Decimal("1000.00"),
        ),
        RescisaoCltInput(
            salario_bruto=Decimal("4000.00"),
            tipo_rescisao="acordo_mutuo",
            aviso_previo="indenizado",
            dias_trabalhados_no_mes=30,
            anos_completos_empresa=25,
            meses_trabalhados_no_ano=11,
            meses_ferias_proporcionais=11,
            saldo_fgts=Decimal("10000.00"),
        ),
        RescisaoCltInput(
            salario_bruto=Decimal("3000.00"),
            tipo_rescisao="pedido_demissao",
            aviso_previo="nao_cumprido",
            dias_trabalhados_no_mes=10,
            meses_trabalhados_no_ano=5,
            meses_ferias_proporcionais=5,
            saldo_fgts=Decimal("5000.00"),
        ),
        RescisaoCltInput(
            salario_bruto=Decimal("3000.00"),
            tipo_rescisao="justa_causa",
            dias_trabalhados_no_mes=10,
            ferias_vencidas_periodos=1,
            meses_trabalhados_no_ano=8,
            meses_ferias_proporcionais=8,
            saldo_fgts=Decimal("5000.00"),
        ),
        RescisaoCltInput(
            salario_bruto=Decimal("3000.00"),
            tipo_rescisao="termino_contrato_prazo",
            aviso_previo="dispensado",
            dias_trabalhados_no_mes=30,
            meses_trabalhados_no_ano=3,
            meses_ferias_proporcionais=3,
            saldo_fgts=Decimal("1000.00"),
        ),
        RescisaoCltInput(
            salario_bruto=Decimal("16000.00"),
            tipo_rescisao="sem_justa_causa",
            aviso_previo="indenizado",
            dias_trabalhados_no_mes=15,
            anos_completos_empresa=0,
            meses_trabalhados_no_ano=5,
            meses_ferias_proporcionais=5,
            numero_dependentes=1,
            pensao_alimenticia=Decimal("500.00"),
        ),
    ]
    tasks = [
        {"kind": "rescisao_clt", "date": ref_date_str, "input": item.model_dump(mode="json")}
        for item in cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(cases, js_results, strict=True)):
        py_out = run_rescisao_clt(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência Rescisão CLT caso {idx} em {ref_date_str}"


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_ferias(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        FeriasInput(salario_bruto=Decimal("3000.00"), dias_gozo=20, dias_abono_pecuniario=10),
        FeriasInput(
            salario_bruto=Decimal("6000.00"),
            media_variaveis=Decimal("300.00"),
            dias_gozo=30,
            dias_abono_pecuniario=0,
            adiantar_primeira_parcela_13=True,
            numero_dependentes=1,
            pensao_alimenticia=Decimal("250.00"),
        ),
    ]
    tasks = [
        {"kind": "ferias", "date": ref_date_str, "input": item.model_dump(mode="json")}
        for item in cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(cases, js_results, strict=True)):
        py_out = run_ferias(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência Férias caso {idx} em {ref_date_str}"


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_decimo_terceiro(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        DecimoTerceiroInput(salario_bruto=Decimal("5000.00"), meses_trabalhados=12),
        DecimoTerceiroInput(salario_bruto=Decimal("6500.00"), meses_trabalhados=12),
        DecimoTerceiroInput(
            salario_bruto=Decimal("8000.00"),
            media_variaveis=Decimal("500.00"),
            meses_trabalhados=7,
            numero_dependentes=2,
            adiantamento_ja_recebido=Decimal("5000.00"),
        ),
    ]
    tasks = [
        {"kind": "decimo_terceiro", "date": ref_date_str, "input": item.model_dump(mode="json")}
        for item in cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(cases, js_results, strict=True)):
        py_out = run_decimo_terceiro(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência 13º Salário caso {idx} em {ref_date_str}"


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_mei(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        MeiInput(categoria="comercio_industria", faturamento_anual_acumulado=Decimal("50000.00")),
        MeiInput(
            categoria="servicos",
            faturamento_anual_acumulado=Decimal("80000.00"),
            despesas_comprovadas_anuais=Decimal("15000.00"),
        ),
        MeiInput(categoria="comercio_e_servicos", faturamento_anual_acumulado=Decimal("75000.00")),
        MeiInput(
            categoria="servicos",
            faturamento_anual_acumulado=Decimal("45000.00"),
            meses_atividade_no_ano=6,
            despesas_comprovadas_anuais=Decimal("5000.00"),
        ),
        MeiInput(
            categoria="caminhoneiro_icms",
            faturamento_anual_acumulado=Decimal("240000.00"),
            despesas_comprovadas_anuais=Decimal("80000.00"),
        ),
        MeiInput(
            categoria="caminhoneiro_iss",
            faturamento_anual_acumulado=Decimal("180000.00"),
        ),
        MeiInput(
            categoria="caminhoneiro_ambos",
            faturamento_anual_acumulado=Decimal("320000.00"),
            despesas_comprovadas_anuais=Decimal("60000.00"),
        ),
    ]
    tasks = [
        {"kind": "mei", "date": ref_date_str, "input": item.model_dump(mode="json")}
        for item in cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(cases, js_results, strict=True)):
        py_out = run_mei(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência MEI caso {idx} em {ref_date_str}"


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_comparador_clt_pj(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        ComparadorCltPjInput(
            salario_clt_bruto=Decimal("12000.00"),
            beneficios_clt_mensais=Decimal("1000.00"),
            faturamento_pj_mensal=Decimal("25000.00"),
            regime_pj="simples_fator_r",
            custos_fixos_pj_mensais=Decimal("300.00"),
        ),
        ComparadorCltPjInput(
            salario_clt_bruto=Decimal("12000.00"),
            faturamento_pj_mensal=Decimal("25000.00"),
            regime_pj="simples_fator_r",
            pro_labore_mensal=Decimal("2000.00"),
        ),
        ComparadorCltPjInput(
            salario_clt_bruto=Decimal("8000.00"),
            faturamento_pj_mensal=Decimal("12000.00"),
            regime_pj="simples_anexo_5",
            numero_dependentes=2,
            pensao_alimenticia=Decimal("800.00"),
            incluir_fgts_no_comparativo=False,
        ),
        ComparadorCltPjInput(
            salario_clt_bruto=Decimal("5000.00"),
            faturamento_pj_mensal=Decimal("6000.00"),
            regime_pj="mei",
            custos_fixos_pj_mensais=Decimal("0.00"),
        ),
        ComparadorCltPjInput(
            salario_clt_bruto=Decimal("5000.00"),
            faturamento_pj_mensal=Decimal("10000.00"),
            regime_pj="mei",
        ),
        ComparadorCltPjInput(
            salario_clt_bruto=Decimal("20000.00"),
            faturamento_pj_mensal=Decimal("320000.00"),
            regime_pj="simples_anexo_3",
        ),
        ComparadorCltPjInput(
            salario_clt_bruto=Decimal("25000.00"),
            faturamento_pj_mensal=Decimal("450000.00"),
            regime_pj="simples_anexo_3",
        ),
    ]
    tasks = [
        {"kind": "clt_vs_pj", "date": ref_date_str, "input": item.model_dump(mode="json")}
        for item in cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(cases, js_results, strict=True)):
        py_out = run_comparador_clt_pj(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência Comparador CLT x PJ caso {idx} em {ref_date_str}"


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_incapacidade_temporaria(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        IncapacidadeTemporariaInput(
            media_salarios_contribuicao=Decimal("4000.00"),
            dias_afastamento=45,
        ),
        IncapacidadeTemporariaInput(
            media_salarios_contribuicao=Decimal("5000.00"),
            media_ultimos_12_salarios=Decimal("4000.00"),
            categoria_segurado="contribuinte_individual_mei",
            dias_afastamento=30,
        ),
        IncapacidadeTemporariaInput(
            media_salarios_contribuicao=Decimal("1621.00"),
            contribuicoes_carencia_meses=2,
            acidente_ou_doenca_grave_isenta_carencia=True,
            dias_afastamento=10,
        ),
        IncapacidadeTemporariaInput(
            media_salarios_contribuicao=Decimal("12000.00"),
            dias_afastamento=60,
        ),
        IncapacidadeTemporariaInput(
            media_salarios_contribuicao=Decimal("3000.00"),
            contribuicoes_carencia_meses=8,
        ),
    ]
    tasks = [
        {
            "kind": "inss_incapacidade",
            "date": ref_date_str,
            "input": item.model_dump(mode="json"),
        }
        for item in cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(cases, js_results, strict=True)):
        py_out = run_incapacidade_temporaria(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência Incapacidade caso {idx} em {ref_date_str}"


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_salario_maternidade(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        SalarioMaternidadeInput(
            categoria_segurada="empregada_clt",
            remuneracao_ou_media_mensal=Decimal("12000.00"),
            empresa_cidada=True,
        ),
        SalarioMaternidadeInput(
            categoria_segurada="mei",
            remuneracao_ou_media_mensal=Decimal("1621.00"),
            contribuicoes_meses=1,
        ),
        SalarioMaternidadeInput(
            categoria_segurada="empregada_clt",
            evento="adocao_guarda",
            remuneracao_ou_media_mensal=Decimal("4000.00"),
        ),
        SalarioMaternidadeInput(
            categoria_segurada="segurada_especial",
            evento="aborto_nao_criminoso",
            contribuicoes_meses=12,
        ),
        SalarioMaternidadeInput(
            categoria_segurada="segurada_especial",
            contribuicoes_meses=10,
        ),
        SalarioMaternidadeInput(
            categoria_segurada="segurada_especial",
            contribuicoes_meses=6,
        ),
    ]
    tasks = [
        {
            "kind": "inss_maternidade",
            "date": ref_date_str,
            "input": item.model_dump(mode="json"),
        }
        for item in cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(cases, js_results, strict=True)):
        py_out = run_salario_maternidade(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência Salário-Maternidade caso {idx} em {ref_date_str}"


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_pensao_morte(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        PensaoMorteInput(
            valor_aposentadoria_ou_base_instituidor=Decimal("5000.00"),
            numero_dependentes=1,
            idade_conjuge_no_obito=45,
        ),
        PensaoMorteInput(
            valor_aposentadoria_ou_base_instituidor=Decimal("5000.00"),
            numero_dependentes=3,
            idade_conjuge_no_obito=44,
        ),
        PensaoMorteInput(
            valor_aposentadoria_ou_base_instituidor=Decimal("2000.00"),
            numero_dependentes=1,
            unica_fonte_renda_formal=False,
            idade_conjuge_no_obito=35,
        ),
        PensaoMorteInput(
            valor_aposentadoria_ou_base_instituidor=Decimal("2000.00"),
            numero_dependentes=1,
            unica_fonte_renda_formal=True,
            idade_conjuge_no_obito=35,
        ),
        PensaoMorteInput(
            valor_aposentadoria_ou_base_instituidor=Decimal("4000.00"),
            numero_dependentes=2,
            existe_dependente_invalido_ou_pcd_grave=True,
            meses_casamento_ou_uniao=12,
            idade_conjuge_no_obito=35,
        ),
        PensaoMorteInput(
            valor_aposentadoria_ou_base_instituidor=Decimal("6000.00"),
            numero_dependentes=2,
            idade_conjuge_no_obito=None,
        ),
    ]
    tasks = [
        {
            "kind": "inss_pensao_morte",
            "date": ref_date_str,
            "input": item.model_dump(mode="json"),
        }
        for item in cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(cases, js_results, strict=True)):
        py_out = run_pensao_morte(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência Pensão por Morte caso {idx} em {ref_date_str}"


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_prouni_fies(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        ProuniFiesInput(
            renda_familiar_bruta_mensal=Decimal("1500.00"),
            numero_membros_familia=3,
            media_enem=Decimal("680.00"),
            nota_redacao=Decimal("760.00"),
            ano_enem=2025,
            perfil_escolar_prouni="escola_publica_integral",
            curso_licenciatura_ou_pedagogia=True,
            cadunico_ativo=True,
        ),
        ProuniFiesInput(
            renda_familiar_bruta_mensal=Decimal("1200.00"),
            numero_membros_familia=2,
            media_enem=Decimal("520.00"),
            nota_redacao=Decimal("540.00"),
            ano_enem=2025,
            cadunico_ativo=False,
        ),
        ProuniFiesInput(
            renda_familiar_bruta_mensal=Decimal("6000.00"),
            numero_membros_familia=2,
            media_enem=Decimal("590.00"),
            nota_redacao=Decimal("600.00"),
            ano_enem=2025,
            perfil_escolar_prouni="particular_bolsa_integral",
        ),
        ProuniFiesInput(
            renda_familiar_bruta_mensal=Decimal("18000.00"),
            numero_membros_familia=1,
            media_enem=Decimal("500.00"),
            nota_redacao=Decimal("500.00"),
            ano_enem=2025,
            perfil_escolar_prouni="professor_rede_publica",
            curso_licenciatura_ou_pedagogia=True,
            possui_diploma_superior=True,
        ),
        ProuniFiesInput(
            renda_familiar_bruta_mensal=Decimal("1000.00"),
            numero_membros_familia=2,
            media_enem=Decimal("440.00"),
            nota_redacao=Decimal("0.00"),
            ano_enem=2021,
            participou_como_treineiro=True,
            possui_contrato_fies_em_aberto=True,
        ),
    ]
    tasks = [
        {
            "kind": "prouni_fies",
            "date": ref_date_str,
            "input": item.model_dump(mode="json"),
        }
        for item in cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(cases, js_results, strict=True)):
        py_out = run_prouni_fies(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência ProUni/FIES caso {idx} em {ref_date_str}"


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_pe_de_meia_licenciaturas(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        PeDeMeiaLicenciaturasInput(
            media_enem=Decimal("690.50"),
            nota_redacao=Decimal("800.00"),
            forma_ingresso="sisu",
            curso_licenciatura_presencial=True,
            duracao_curso_meses=60,
        ),
        PeDeMeiaLicenciaturasInput(
            media_enem=Decimal("650.00"),
            nota_redacao=Decimal("500.00"),
            forma_ingresso="prouni",
            curso_licenciatura_presencial=True,
            duracao_curso_meses=36,
        ),
        PeDeMeiaLicenciaturasInput(
            media_enem=Decimal("640.00"),
            nota_redacao=Decimal("600.00"),
            forma_ingresso="outro",
            curso_licenciatura_presencial=False,
            instituicao_habilitada_mec=False,
        ),
    ]
    tasks = [
        {
            "kind": "pe_de_meia_licenciaturas",
            "date": ref_date_str,
            "input": item.model_dump(mode="json"),
        }
        for item in cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(cases, js_results, strict=True)):
        py_out = run_pe_de_meia_licenciaturas(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência Pé-de-Meia Lic caso {idx} em {ref_date_str}"


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_paa(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        PaaInput(
            modalidade="compra_doacao_simultanea",
            perfil_fornecedor="unidade_familiar",
            participacao_dupla_cds=True,
            producao_organica_ou_agroecologica=True,
            mulher_agricultora=True,
            fornecimento_cozinha_solidaria=True,
            valor_ja_vendido_ano=Decimal("4500.00"),
        ),
        PaaInput(
            modalidade="formacao_estoques",
            perfil_fornecedor="organizacao_fornecedora",
            primeira_operacao_estoques=True,
            valor_ja_vendido_ano=Decimal("120000.00"),
        ),
        PaaInput(
            modalidade="compra_institucional",
            perfil_fornecedor="organizacao_fornecedora",
            numero_orgaos_compradores=3,
            possui_caf_ativo=False,
            possui_dap_ativa=False,
            povo_indigena_ou_comunidade_tradicional=True,
        ),
        PaaInput(
            modalidade="paa_leite",
            perfil_fornecedor="unidade_familiar",
            possui_caf_ativo=False,
            possui_dap_ativa=False,
        ),
        PaaInput(
            modalidade="compra_direta",
            agricultor_familiar_lei_11326=False,
        ),
    ]
    tasks = [
        {"kind": "paa", "date": ref_date_str, "input": item.model_dump(mode="json")}
        for item in cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(cases, js_results, strict=True)):
        py_out = run_paa(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência PAA caso {idx} em {ref_date_str}"


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_acredita(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        AcreditaInput(
            perfil_empreendedor="informal_pf",
            idade=29,
            cadunico_ativo=True,
            cadunico_atualizado_24m=True,
            beneficiario_bolsa_familia=True,
            mulher_empreendedora=True,
        ),
        AcreditaInput(
            perfil_empreendedor="microempresa",
            idade=40,
            faturamento_bruto_anual_anterior=Decimal("360000.00"),
            taxa_selic_referencia_aa_pct=Decimal("14.75"),
            empresa_liderada_por_mulher=True,
        ),
        AcreditaInput(
            perfil_empreendedor="mei",
            idade=31,
            faturamento_bruto_anual_anterior=Decimal("50000.00"),
            cadunico_ativo=True,
            cadunico_atualizado_24m=True,
            mulher_empreendedora=True,
        ),
        AcreditaInput(
            perfil_empreendedor="informal_pf",
            idade=17,
            cadunico_ativo=True,
            cadunico_atualizado_24m=True,
        ),
        AcreditaInput(
            perfil_empreendedor="epp_ou_maior",
            idade=45,
            faturamento_bruto_anual_anterior=Decimal("600000.00"),
        ),
    ]
    tasks = [
        {"kind": "acredita", "date": ref_date_str, "input": item.model_dump(mode="json")}
        for item in cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(cases, js_results, strict=True)):
        py_out = run_acredita(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência Acredita caso {idx} em {ref_date_str}"


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_move_brasil(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        MoveBrasilInput(
            modalidade="aplicativos_taxistas",
            perfil="motorista_aplicativo",
            meses_atividade_mesma_plataforma_ou_empresa=6,
            corridas_ou_entregas_periodo=120,
            valor_veiculo=Decimal("180000.00"),
            mulher_condutora=True,
        ),
        MoveBrasilInput(
            modalidade="aplicativos_taxistas",
            perfil="taxista",
            valor_veiculo=Decimal("130000.00"),
            mulher_condutora=False,
        ),
        MoveBrasilInput(
            modalidade="entregadores_motoapps",
            perfil="entregador_aplicativo",
            meses_atividade_mesma_plataforma_ou_empresa=6,
            corridas_ou_entregas_periodo=100,
            cnh_compativel=False,
            bicicleta_eletrica_ate_1000w=True,
        ),
        MoveBrasilInput(
            modalidade="caminhoes_onibus",
            perfil="caminhoneiro_autonomo",
            valor_veiculo=Decimal("850000.00"),
        ),
        MoveBrasilInput(
            modalidade="caminhoes_onibus",
            perfil="taxista",
        ),
    ]
    tasks = [
        {"kind": "move_brasil", "date": ref_date_str, "input": item.model_dump(mode="json")}
        for item in cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(cases, js_results, strict=True)):
        py_out = run_move_brasil(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência Move Brasil caso {idx} em {ref_date_str}"


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_reforma_casa_brasil(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        ReformaCasaBrasilInput(
            renda_familiar_bruta_mensal=Decimal("4500.00"),
            valor_credito_solicitado=Decimal("20000.00"),
            prazo_meses=72,
            idade_anos=38,
            sistema_amortizacao="price",
        ),
        ReformaCasaBrasilInput(
            renda_familiar_bruta_mensal=Decimal("12000.00"),
            valor_credito_solicitado=Decimal("50000.00"),
            prazo_meses=72,
            idade_anos=40,
            sistema_amortizacao="price",
        ),
        ReformaCasaBrasilInput(
            renda_familiar_bruta_mensal=Decimal("6000.00"),
            valor_credito_solicitado=Decimal("30000.00"),
            prazo_meses=60,
            idade_anos=35,
            sistema_amortizacao="sac",
        ),
        ReformaCasaBrasilInput(
            renda_familiar_bruta_mensal=Decimal("2800.00"),
            valor_credito_solicitado=Decimal("10000.00"),
            prazo_meses=60,
            idade_anos=77,
            possui_matricula_registro=False,
            imovel_alugado_pelo_proponente=True,
            composicao_renda_familiar=True,
        ),
        ReformaCasaBrasilInput(
            renda_familiar_bruta_mensal=Decimal("14000.00"),
            valor_credito_solicitado=Decimal("15000.00"),
            prazo_meses=24,
            imovel_alugado_para_terceiros=True,
        ),
    ]
    tasks = [
        {
            "kind": "reforma_casa_brasil",
            "date": ref_date_str,
            "input": item.model_dump(mode="json"),
        }
        for item in cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(cases, js_results, strict=True)):
        py_out = run_reforma_casa_brasil(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência Reforma Casa Brasil caso {idx} em {ref_date_str}"


@pytest.mark.parametrize(
    "ref_date_str",
    ["2026-06-15", "2026-10-15", "2027-01-15", "2027-04-01"],
)
def test_web_js_matches_python_fgts_saque_aniversario(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        FgtsSaqueAniversarioInput(
            saldo_fgts_total=Decimal("500.00"),
            mes_aniversario=10,
            cenario_demissao="sem_justa_causa",
        ),
        FgtsSaqueAniversarioInput(
            saldo_fgts_total=Decimal("10000.00"),
            mes_aniversario=11,
            cenario_demissao="sem_justa_causa",
        ),
        FgtsSaqueAniversarioInput(
            saldo_fgts_total=Decimal("10000.00"),
            mes_aniversario=12,
            cenario_demissao="acordo_mutuo",
            modalidade_atual="saque_rescisao",
        ),
        FgtsSaqueAniversarioInput(
            saldo_fgts_total=Decimal("30000.00"),
            mes_aniversario=1,
            cenario_demissao="pedido_demissao",
            possui_antecipacao_ativa=True,
            valor_bloqueado_antecipacao=Decimal("8000.00"),
            dias_desde_adesao_saque_aniversario=45,
            simular_retorno_saque_rescisao=True,
        ),
    ]
    tasks = [
        {
            "kind": "fgts_saque_aniversario",
            "date": ref_date_str,
            "input": item.model_dump(mode="json"),
        }
        for item in cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(cases, js_results, strict=True)):
        py_out = run_fgts_saque_aniversario(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência FGTS Saque-Aniversário caso {idx} em {ref_date_str}"


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_passe_livre_pcd(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        PasseLivrePcdInput(
            renda_familiar_bruta_mensal=Decimal("1621.00"),
            membros_familia=1,
            cadunico_ativo=True,
        ),
        PasseLivrePcdInput(
            renda_familiar_bruta_mensal=Decimal("1743.00"),
            membros_familia=1,
            cadunico_ativo=False,
            consta_api_renda_inss_ate_1sm=True,
            precisa_acompanhante=True,
            atestado_acompanhante_medico_cfm=False,
            acompanhantes_cadastrados=6,
        ),
        PasseLivrePcdInput(
            ja_possui_passe_livre_ativo=True,
            modal_viagem="aquaviario",
            precisa_acompanhante=True,
            atestado_acompanhante_medico_cfm=True,
        ),
        PasseLivrePcdInput(possui_deficiencia_pcd=False),
    ]
    tasks = [
        {
            "kind": "passe_livre_pcd",
            "date": ref_date_str,
            "input": item.model_dump(mode="json"),
        }
        for item in cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(cases, js_results, strict=True)):
        py_out = run_passe_livre_pcd(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência Passe Livre PcD caso {idx} em {ref_date_str}"


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_isencao_veiculo_pcd(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        IsencaoVeiculoPcdInput(
            tipo_deficiencia="fisica",
            preco_publico_veiculo=Decimal("140000.00"),
            financiamento_bancario=True,
            potencia_cv=116,
        ),
        IsencaoVeiculoPcdInput(
            tipo_deficiencia="tea",
            grau_leve_ou_tea_nivel_1=True,
            preco_publico_veiculo=Decimal("215000.00"),
            custo_adaptacao_veicular=Decimal("20000.00"),
            financiamento_bancario=True,
        ),
        IsencaoVeiculoPcdInput(
            tipo_deficiencia="visual_monocular",
            preco_publico_veiculo=Decimal("69000.00"),
            meses_desde_ultima_aquisicao_com_isencao=24,
            teve_perda_total_ou_furto_veiculo_anterior=True,
            possui_laudo_medico_pcd=False,
        ),
        IsencaoVeiculoPcdInput(
            tipo_deficiencia="auditiva",
            preco_publico_veiculo=Decimal("95000.00"),
            numero_portas=2,
            fabricacao_nacional=False,
        ),
    ]
    tasks = [
        {
            "kind": "isencao_veiculo_pcd",
            "date": ref_date_str,
            "input": item.model_dump(mode="json"),
        }
        for item in cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(cases, js_results, strict=True)):
        py_out = run_isencao_veiculo_pcd(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência Veículo PcD caso {idx} em {ref_date_str}"


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_cnh_social(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        CnhSocialInput(
            idade=21,
            renda_familiar_bruta_mensal=Decimal("1600.00"),
            membros_familia=3,
            edital_detran_uf_aberto=False,
        ),
        CnhSocialInput(
            idade=26,
            renda_familiar_bruta_mensal=Decimal("4863.00"),
            membros_familia=2,
            modalidade_pretendida="adicao_ou_mudanca_categoria",
            edital_detran_uf_aberto=True,
        ),
        CnhSocialInput(
            idade=22,
            renda_familiar_bruta_mensal=Decimal("800.00"),
            membros_familia=2,
            apto_exame_toxicologico=False,
        ),
        CnhSocialInput(
            idade=17,
            cadunico_ativo=False,
        ),
    ]
    tasks = [
        {
            "kind": "cnh_social",
            "date": ref_date_str,
            "input": item.model_dump(mode="json"),
        }
        for item in cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(cases, js_results, strict=True)):
        py_out = run_cnh_social(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência CNH Social caso {idx} em {ref_date_str}"


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_web_js_matches_python_seguro_defeso(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        SeguroDefesoInput(
            meses_duracao_defeso_estimada=6,
            calendario_defeso_uf_confirmado=False,
        ),
        SeguroDefesoInput(
            meses_duracao_defeso_estimada=6,
            calendario_defeso_uf_confirmado=True,
            recebe_outro_beneficio_continuado=True,
            beneficio_cumulavel_pensao_ou_acidente=True,
        ),
        SeguroDefesoInput(
            cadunico_ativo=False,
            dias_relativos_ao_inicio_defeso=None,
        ),
        SeguroDefesoInput(
            rgp_ativo_homologado_meses=10,
            dias_relativos_ao_inicio_defeso=95,
        ),
    ]
    tasks = [
        {
            "kind": "seguro_defeso",
            "date": ref_date_str,
            "input": item.model_dump(mode="json"),
        }
        for item in cases
    ]
    js_results = _run_node_batch(tasks)
    for idx, (inp, js_out) in enumerate(zip(cases, js_results, strict=True)):
        py_out = run_seguro_defeso(inp, reference_date=ref_date).model_dump(mode="json")
        assert js_out == py_out, f"Divergência Seguro-Defeso caso {idx} em {ref_date_str}"
