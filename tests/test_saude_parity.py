"""Testes de paridade determinística Python x Node.js (`web/engines/saude.js`)."""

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

from direitos_br.domains.saude import (
    FaltaSusInput,
    FarmaciaPopularInput,
    RenameInput,
    run_falta_sus,
    run_farmacia_popular,
    run_rename_componente,
)

ROOT_DIR = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT_DIR / "web"
ENGINE_JS = WEB_DIR / "engine.js"
SAUDE_JS = WEB_DIR / "engines" / "saude.js"
PARAMS_JSON = WEB_DIR / "data" / "params.json"
SAUDE_JSON = WEB_DIR / "data" / "saude.json"


def _run_saude_node_batch(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    node_bin = shutil.which("node")
    assert node_bin is not None, "Node.js precisa estar instalado para validar saude.js"

    harness = (
        f"import fs from 'node:fs';\n"
        f"import {{ assertZeroPii }} from {ENGINE_JS.as_uri()!r};\n"
        f"import * as saude from {SAUDE_JS.as_uri()!r};\n"
        f"const socialBundle = JSON.parse(fs.readFileSync({str(PARAMS_JSON)!r}, 'utf8'));\n"
        f"const saudeBundle = JSON.parse(fs.readFileSync({str(SAUDE_JSON)!r}, 'utf8'));\n"
        "const tasks = JSON.parse(fs.readFileSync(0, 'utf8'));\n"
        "const out = tasks.map((t) => {\n"
        "  if (t.kind === 'farmacia_popular') {\n"
        "    return saude.evaluateFarmaciaPopularSaude(\n"
        "      saudeBundle, socialBundle, t.input, t.date\n"
        "    );\n"
        "  }\n"
        "  if (t.kind === 'rename') {\n"
        "    return saude.evaluateRenameComponente(saudeBundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'falta_sus') {\n"
        "    return saude.evaluateFaltaSus(saudeBundle, socialBundle, t.input, t.date);\n"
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


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_farmacia_popular_parity_all_cases(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        FarmaciaPopularInput(
            tipo_solicitacao="medicamento_continuo",
            indicacao_clinica="hipertensao",
            idade=58,
            origem_receita="sus",
            dias_desde_emissao_receita=20,
        ),
        FarmaciaPopularInput(
            tipo_solicitacao="medicamento_continuo",
            indicacao_clinica="diabetes",
            origem_receita="particular",
            dias_desde_emissao_receita=185,
        ),
        FarmaciaPopularInput(
            tipo_solicitacao="anticoncepcional",
            indicacao_clinica="anticoncepcao",
            idade=26,
            dias_desde_emissao_receita=300,
        ),
        FarmaciaPopularInput(
            tipo_solicitacao="diabetes_dcv_dapagliflozina",
            indicacao_clinica="diabetes_dcv",
            idade=66,
            dias_desde_emissao_receita=10,
            retirada_por_terceiro=True,
            possui_procuracao_ou_responsavel_legal=False,
        ),
        FarmaciaPopularInput(
            tipo_solicitacao="fralda_geriatrica",
            indicacao_clinica="incontinencia_fraldas",
            idade=72,
            origem_receita="particular",
            retirada_por_terceiro=True,
            possui_procuracao_ou_responsavel_legal=True,
        ),
        FarmaciaPopularInput(
            tipo_solicitacao="fralda_geriatrica",
            indicacao_clinica="incontinencia_fraldas",
            idade=32,
            pcd_com_laudo=False,
        ),
        FarmaciaPopularInput(
            tipo_solicitacao="dignidade_menstrual",
            indicacao_clinica="dignidade_menstrual",
            idade=15,
            origem_receita="sem_receita",
            possui_receita_valida=False,
            pessoa_que_menstrua=True,
            cadunico_ativo=True,
            renda_familiar_total=Decimal("600.00"),
            numero_membros_familia=3,
            possui_autorizacao_meu_sus=True,
            dias_desde_emissao_autorizacao=10,
        ),
        FarmaciaPopularInput(
            tipo_solicitacao="dignidade_menstrual",
            indicacao_clinica="dignidade_menstrual",
            idade=17,
            origem_receita="sem_receita",
            possui_receita_valida=False,
            pessoa_que_menstrua=True,
            cadunico_ativo=True,
            estudante_rede_publica=True,
            renda_familiar_total=Decimal("1400.00"),
            numero_membros_familia=3,
            possui_autorizacao_meu_sus=True,
            dias_desde_emissao_autorizacao=190,
        ),
        FarmaciaPopularInput(
            tipo_solicitacao="dignidade_menstrual",
            indicacao_clinica="dignidade_menstrual",
            idade=35,
            origem_receita="sem_receita",
            possui_receita_valida=False,
            pessoa_que_menstrua=True,
            situacao_rua=True,
            renda_familiar_total=Decimal("5000.00"),
            possui_autorizacao_meu_sus=True,
            dias_desde_emissao_autorizacao=5,
        ),
        FarmaciaPopularInput(
            tipo_solicitacao="medicamento_continuo",
            indicacao_clinica="outra_fora_elenco",
            cpf_regular=False,
        ),
    ]
    tasks = [
        {
            "kind": "farmacia_popular",
            "input": c.model_dump(mode="json"),
            "date": ref_date_str,
        }
        for c in cases
    ]
    js_results = _run_saude_node_batch(tasks)
    for case, js_res in zip(cases, js_results, strict=True):
        py_res = run_farmacia_popular(case, reference_date=ref_date).model_dump(mode="json")
        assert js_res == py_res


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_rename_parity_all_components(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        RenameInput(
            componente_suspeito="nao_sei",
            perfil_doenca="atencao_primaria_comum",
            consta_farmacia_popular=True,
            receita_origem_particular=True,
        ),
        RenameInput(
            componente_suspeito="cesaf_estrategico",
            perfil_doenca="doenca_endemica_programa",
        ),
        RenameInput(
            componente_suspeito="ceaf_especializado",
            perfil_doenca="doenca_rara_cronica_alto_custo",
            grupo_ceaf="grupo_1a",
            possui_lme_preenchido=True,
            dias_desde_emissao_lme=15,
            possui_exames_pcdt=True,
            possui_termo_esclarecimento_tcle=True,
            receita_origem_particular=True,
        ),
        RenameInput(
            componente_suspeito="ceaf_especializado",
            perfil_doenca="doenca_rara_cronica_alto_custo",
            grupo_ceaf="grupo_1b",
            possui_lme_preenchido=True,
            dias_desde_emissao_lme=95,
            possui_exames_pcdt=False,
            possui_termo_esclarecimento_tcle=False,
        ),
        RenameInput(
            componente_suspeito="ceaf_especializado",
            perfil_doenca="doenca_rara_cronica_alto_custo",
            grupo_ceaf="grupo_3",
        ),
        RenameInput(
            componente_suspeito="oncologia_cacon_unacon",
            perfil_doenca="cancer_oncologia",
        ),
        RenameInput(
            componente_suspeito="hospitalar",
            perfil_doenca="internacao_hospitalar",
            possui_prescricao_dcb=False,
        ),
        RenameInput(
            componente_suspeito="nao_incorporado",
            perfil_doenca="fora_pcdt_ou_sem_incorporacao",
            consta_na_rename=False,
            possui_registro_anvisa=True,
        ),
        RenameInput(
            componente_suspeito="nao_incorporado",
            perfil_doenca="fora_pcdt_ou_sem_incorporacao",
            consta_na_rename=False,
            possui_registro_anvisa=False,
        ),
    ]
    tasks = [
        {"kind": "rename", "input": c.model_dump(mode="json"), "date": ref_date_str} for c in cases
    ]
    js_results = _run_saude_node_batch(tasks)
    for case, js_res in zip(cases, js_results, strict=True):
        py_res = run_rename_componente(case, reference_date=ref_date).model_dump(mode="json")
        assert js_res == py_res


@pytest.mark.parametrize("ref_date_str", ["2026-06-15", "2026-10-15", "2027-01-15"])
def test_falta_sus_parity_all_routes_and_stf_themas(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)
    cases = [
        FaltaSusInput(
            situacao_medicamento="incorporado_em_falta",
            componente_incorporado="cbaf_municipal",
            custo_anual_estimado_pmvg=Decimal("2400.00"),
            urgencia_risco_vida_ou_agravamento=True,
            possui_negativa_ou_protocolo_administrativo=True,
            ja_registrou_ouvidoria_136=True,
            dias_sem_fornecimento=18,
            renda_familiar_mensal=Decimal("1621.00"),
        ),
        FaltaSusInput(
            situacao_medicamento="incorporado_atraso_ceaf",
            componente_incorporado="ceaf_1a_uniao",
            custo_anual_estimado_pmvg=Decimal("85000.00"),
            possui_negativa_ou_protocolo_administrativo=False,
            ja_registrou_ouvidoria_136=False,
            dias_sem_fornecimento=40,
            renda_familiar_mensal=Decimal("3200.00"),
        ),
        FaltaSusInput(
            situacao_medicamento="nao_incorporado_com_anvisa",
            componente_incorporado="nao_aplica",
            custo_anual_estimado_pmvg=Decimal("420000.00"),
            possui_negativa_ou_protocolo_administrativo=True,
            ilegalidade_ou_mora_conitec=True,
            sem_substituto_no_sus=True,
            evidencia_cientifica_alto_nivel=True,
            laudo_imprescindibilidade_clinica=True,
            incapacidade_financeira_paciente=True,
        ),
        FaltaSusInput(
            situacao_medicamento="nao_incorporado_com_anvisa",
            componente_incorporado="nao_aplica",
            custo_anual_estimado_pmvg=Decimal("50000.00"),
            medicamento_oncologico=True,
            possui_negativa_ou_protocolo_administrativo=True,
            laudo_imprescindibilidade_clinica=True,
            incapacidade_financeira_paciente=True,
        ),
        FaltaSusInput(
            situacao_medicamento="nao_incorporado_com_anvisa",
            componente_incorporado="nao_aplica",
            custo_anual_estimado_pmvg=Decimal("5000.00"),
            possui_negativa_ou_protocolo_administrativo=True,
        ),
        FaltaSusInput(
            situacao_medicamento="oncologico_incorporado_ou_fora",
            componente_incorporado="oncologia_sus",
            custo_anual_estimado_pmvg=Decimal("120000.00"),
            medicamento_oncologico=True,
            urgencia_risco_vida_ou_agravamento=True,
        ),
        FaltaSusInput(
            situacao_medicamento="sem_registro_anvisa",
            componente_incorporado="nao_aplica",
            custo_anual_estimado_pmvg=Decimal("600000.00"),
            possui_negativa_ou_protocolo_administrativo=True,
            sem_substituto_no_sus=True,
            laudo_imprescindibilidade_clinica=True,
            incapacidade_financeira_paciente=True,
            mora_anvisa_ou_doenca_rara_sem_substituto=True,
            registro_agencia_estrangeira_renomada=True,
        ),
        FaltaSusInput(
            situacao_medicamento="sem_registro_anvisa",
            componente_incorporado="nao_aplica",
            custo_anual_estimado_pmvg=Decimal("90000.00"),
            possui_negativa_ou_protocolo_administrativo=False,
        ),
    ]
    tasks = [
        {"kind": "falta_sus", "input": c.model_dump(mode="json"), "date": ref_date_str}
        for c in cases
    ]
    js_results = _run_saude_node_batch(tasks)
    for case, js_res in zip(cases, js_results, strict=True):
        py_res = run_falta_sus(case, reference_date=ref_date).model_dump(mode="json")
        assert js_res == py_res


@pytest.mark.parametrize(
    "pii_key",
    [
        "cpf",
        "cns",
        "cartao_sus",
        "numero_cns",
        "prontuario",
        "cid",
        "cid10",
        "cid11",
        "numero_lme",
        "numero_receita",
        "nome",
        "email",
        "telefone",
    ],
)
def test_saude_zero_pii_parity_python_and_js(pii_key: str) -> None:
    payload: dict[str, Any] = {
        "tipo_solicitacao": "medicamento_continuo",
        pii_key: "VALOR-SENSIVEL",
    }
    with pytest.raises(ValidationError):
        FarmaciaPopularInput.model_validate(payload)

    js_res = _run_saude_node_batch([{"kind": "zero_pii", "input": payload}])[0]
    assert js_res["rejected"] is True
    assert "zero-PII" in js_res["message"]
