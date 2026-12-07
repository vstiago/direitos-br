"""Testes de paridade determinística Python x Node.js (`mobilidade_cidadania.js`)."""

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
    run_onibus_antt,
    run_prioridades_meia_entrada,
    run_transito_ctb,
)
from direitos_br.models import (
    OnibusAnttInput,
    PrioridadesMeiaEntradaInput,
    TransitoCtbInput,
)

V023_PII_KEYS: tuple[str, ...] = (
    "cnh",
    "registro_cnh",
    "ait",
    "auto_infracao",
    "numero_ait",
    "bilhete_onibus",
    "localizador_onibus",
    "numero_cie",
    "numero_ciptea",
    "comprovante_doacao_numero",
)

SHARE_EXTRA_DENYLIST_KEYS: tuple[str, ...] = ("chassi", "renavam", "numero_cnh")

ROOT_DIR = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT_DIR / "web"
ENGINE_JS = WEB_DIR / "engine.js"
MOB_JS = WEB_DIR / "engines" / "mobilidade_cidadania.js"
SHARE_STATE_JS = WEB_DIR / "share-state.js"
REPORT_TOOLS_JS = WEB_DIR / "report-tools.js"
PARAMS_JSON = WEB_DIR / "data" / "params.json"


def _run_node_mc_batch(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    node_bin = shutil.which("node")
    assert node_bin is not None, "Node.js precisa estar instalado para validar parity JS."

    harness = (
        f"import fs from 'node:fs';\n"
        f"import {{ assertZeroPii }} from {ENGINE_JS.as_uri()!r};\n"
        f"import * as mc from {MOB_JS.as_uri()!r};\n"
        f"import {{ PII_FIELD_DENYLIST_RE }} from {SHARE_STATE_JS.as_uri()!r};\n"
        f"import {{ buildProtocolDraft }} from {REPORT_TOOLS_JS.as_uri()!r};\n"
        f"const bundle = JSON.parse(fs.readFileSync({str(PARAMS_JSON)!r}, 'utf8'));\n"
        "const tasks = JSON.parse(fs.readFileSync(0, 'utf8'));\n"
        "const out = tasks.map((t) => {\n"
        "  if (t.kind === 'onibus_antt') {\n"
        "    return mc.evaluateOnibusAntt(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'transito_ctb') {\n"
        "    return mc.evaluateTransitoCtb(bundle, t.input, t.date);\n"
        "  }\n"
        "  if (t.kind === 'prioridades_meia_entrada') {\n"
        "    return mc.evaluatePrioridadesMeiaEntrada(bundle, t.input, t.date);\n"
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
        "  if (t.kind === 'share_denylist') {\n"
        "    const keys = Object.keys(t.input);\n"
        "    const shareDenied = keys.every((k) => PII_FIELD_DENYLIST_RE.test(k));\n"
        "    return { shareDenied };\n"
        "  }\n"
        "  if (t.kind === 'protocol') {\n"
        "    const text = buildProtocolDraft({\n"
        "      calcKey: t.calcKey,\n"
        "      submode: t.submode,\n"
        "      calcTitle: t.title,\n"
        "      refDateLabel: t.date,\n"
        "      paramsSummary: [{ label: 'Cenário', value: 'Teste' }],\n"
        "      resultEl: { textContent: 'Resultado de teste' },\n"
        "    });\n"
        "    return { text };\n"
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
def test_mobilidade_e_cidadania_python_js_parity(ref_date_str: str) -> None:
    ref_date = date.fromisoformat(ref_date_str)

    antt_cases = [
        OnibusAnttInput(
            cenario="gratuidade_desconto",
            valor_tarifa=Decimal("245.75"),
            perfil_passageiro="idoso_60_mais",
            idade_anos=67,
            renda_referencia_mensal=Decimal("1621.00"),
            vagas_gratuitas_esgotadas=True,
        ),
        OnibusAnttInput(
            cenario="cancelamento_remarcacao",
            valor_tarifa=Decimal("319.99"),
            perfil_passageiro="geral",
            horas_antes_embarque=Decimal("5.0"),
            compra_online_ate_7d=False,
        ),
        OnibusAnttInput(
            cenario="atraso_interrupcao",
            horas_atraso=Decimal("3.5"),
            pernoite_necessario=True,
        ),
        OnibusAnttInput(
            cenario="bagagem",
            valor_tarifa=Decimal("213.33"),
            peso_bagageiro_kg=Decimal("37.8"),
            peso_porta_embrulhos_kg=Decimal("6.0"),
            ocorrencia_bagagem="dano_parcial",
            equipamento_locomocao_pcd=True,
        ),
        OnibusAnttInput(
            cenario="bagagem",
            ocorrencia_bagagem="dano_integral_extravio",
            valor_bagagem_declarado=Decimal("0.00"),
        ),
    ]

    ctb_cases = [
        TransitoCtbInput(
            gravidade_infracao="leve",
            fator_multiplicador=3,
            sem_outras_infracoes_12m=True,
            dias_expedicao_na=35,
            dias_expedicao_np=400,
            apresentou_defesa_previa=True,
        ),
        TransitoCtbInput(
            gravidade_infracao="gravissima",
            fator_multiplicador=10,
            infracao_autossuspensiva=True,
            pontos_acumulados_12m=14,
            qtd_gravissimas_12m=1,
            adesao_sne_cdt=True,
            orgao_autuador_aderente_sne=True,
            dias_expedicao_np=None,
        ),
        TransitoCtbInput(
            gravidade_infracao="grave",
            exerce_atividade_remunerada_ear=True,
            pontos_acumulados_12m=30,
        ),
        TransitoCtbInput(
            gravidade_infracao="media",
            cnh_provisoria_ppd=True,
            qtd_medias_12m=1,
            dias_expedicao_np=190,
        ),
    ]

    prio_cases = [
        PrioridadesMeiaEntradaInput(
            idade_anos=82,
            doenca_grave_lei_7713=True,
            valor_ingresso_inteira=Decimal("127.50"),
        ),
        PrioridadesMeiaEntradaInput(
            idade_anos=12,
            pcd=True,
            tea_autismo=True,
            precisa_acompanhante=True,
            valor_ingresso_inteira=Decimal("99.95"),
        ),
        PrioridadesMeiaEntradaInput(
            idade_anos=24,
            doador_sangue=True,
            dias_desde_doacao_sangue=45,
            estudante_com_cie=True,
            cadunico_ativo=True,
            renda_familiar_mensal=Decimal("2000.00"),
        ),
        PrioridadesMeiaEntradaInput(
            idade_anos=35,
            doador_sangue=True,
            dias_desde_doacao_sangue=150,
            vitima_violencia_domestica=True,
        ),
    ]

    tasks: list[dict[str, Any]] = (
        [
            {"kind": "onibus_antt", "date": ref_date_str, "input": c.model_dump(mode="json")}
            for c in antt_cases
        ]
        + [
            {"kind": "transito_ctb", "date": ref_date_str, "input": c.model_dump(mode="json")}
            for c in ctb_cases
        ]
        + [
            {
                "kind": "prioridades_meia_entrada",
                "date": ref_date_str,
                "input": c.model_dump(mode="json"),
            }
            for c in prio_cases
        ]
        + [{"kind": "zero_pii", "input": {k: "SENSITIVE"}} for k in V023_PII_KEYS]
        + [{"kind": "share_denylist", "input": {k: "SENSITIVE"}} for k in SHARE_EXTRA_DENYLIST_KEYS]
        + [
            {
                "kind": "protocol",
                "calcKey": "consumidor",
                "submode": "antt",
                "title": "ANTT",
                "date": ref_date_str,
            },
            {
                "kind": "protocol",
                "calcKey": "regionais",
                "submode": "transito_ctb",
                "title": "CTB",
                "date": ref_date_str,
            },
            {
                "kind": "protocol",
                "calcKey": "pcd",
                "submode": "prioridades_meia_entrada",
                "title": "Prioridades",
                "date": ref_date_str,
            },
        ]
    )

    out = _run_node_mc_batch(tasks)
    n1 = len(antt_cases)
    n2 = len(ctb_cases)
    n3 = len(prio_cases)
    n_pii = len(V023_PII_KEYS)
    n_extra = len(SHARE_EXTRA_DENYLIST_KEYS)

    for case_a, js_res in zip(antt_cases, out[:n1], strict=True):
        py_res = run_onibus_antt(case_a, reference_date=ref_date).model_dump(mode="json")
        for key in (
            "versao_parametros",
            "data_referencia",
            "cenario",
            "status_enquadramento",
            "direito_gratuidade_integral",
            "direito_desconto_50_pct",
            "percentual_desconto_aplicavel",
            "valor_passagem_estimado",
            "pode_cancelar_com_reembolso",
            "multa_maxima_pct",
            "valor_multa_maxima",
            "valor_reembolso_estimado",
            "validade_bilhete_meses",
            "direito_reacomodacao_ou_reembolso",
            "direito_alimentacao",
            "direito_hospedagem",
            "excesso_bagagem_kg",
            "valor_excesso_bagagem",
            "teto_indenizacao_bagagem_antt",
            "valor_indenizacao_referencia",
            "teto_jec_sem_advogado",
            "teto_jec_com_advogado",
            "aviso_legal",
        ):
            assert js_res[key] == py_res[key], f"antt.{key}: {js_res[key]} != {py_res[key]}"

    for case_c, js_res in zip(ctb_cases, out[n1 : n1 + n2], strict=True):
        py_res = run_transito_ctb(case_c, reference_date=ref_date).model_dump(mode="json")
        for key in (
            "versao_parametros",
            "data_referencia",
            "gravidade_infracao",
            "fator_multiplicador_aplicado",
            "valor_multa_cheio",
            "valor_com_desconto_20",
            "valor_com_desconto_40_sne",
            "economia_sne_40",
            "pontos_infracao_atual",
            "pontos_apos_infracao",
            "teto_pontos_cnh",
            "margem_pontos_restante",
            "risco_suspensao_cnh",
            "risco_perda_ppd",
            "elegivel_reciclagem_preventiva_ear",
            "elegivel_advertencia_obrigatoria_art267",
            "decadencia_notificacao_autuacao",
            "decadencia_notificacao_penalidade",
            "prazo_limite_np_dias",
            "estrategia_recomendada",
            "aviso_legal",
        ):
            assert js_res[key] == py_res[key], f"ctb.{key}: {js_res[key]} != {py_res[key]}"

    for case_p, js_res in zip(prio_cases, out[n1 + n2 : n1 + n2 + n3], strict=True):
        py_res = run_prioridades_meia_entrada(case_p, reference_date=ref_date).model_dump(
            mode="json"
        )
        for key in (
            "versao_parametros",
            "data_referencia",
            "nivel_prioridade_presencial",
            "tem_superprioridade_80_mais",
            "grupos_prioridade_presencial",
            "doador_sangue_comprovante_valido",
            "tem_prioridade_processual_judicial",
            "tem_prioridade_administrativa_federal",
            "fundamentos_tramitacao_prioritaria",
            "elegivel_meia_entrada_federal",
            "modalidades_meia_entrada",
            "meia_entrada_acompanhante",
            "sujeito_cota_40_pct",
            "valor_meia_entrada",
            "economia_por_ingresso",
            "valor_total_com_acompanhante",
            "direito_vaga_estacionamento_especial",
            "tipo_credencial_estacionamento",
            "transporte_urbano_gratuito_federal",
            "aviso_legal",
        ):
            assert js_res[key] == py_res[key], f"prio.{key}: {js_res[key]} != {py_res[key]}"

    pii_start = n1 + n2 + n3
    for pii_key, pii_out in zip(V023_PII_KEYS, out[pii_start : pii_start + n_pii], strict=True):
        assert pii_out["rejected"] is True, f"JS assertZeroPii falhou em {pii_key}"
        assert pii_out["shareDenied"] is True, f"PII_FIELD_DENYLIST_RE falhou em {pii_key}"

    extra_start = pii_start + n_pii
    for extra_key, extra_out in zip(
        SHARE_EXTRA_DENYLIST_KEYS,
        out[extra_start : extra_start + n_extra],
        strict=True,
    ):
        assert extra_out["shareDenied"] is True, f"PII_FIELD_DENYLIST_RE falhou em {extra_key}"

    proto_start = extra_start + n_extra
    proto_antt, proto_ctb, proto_prio = out[proto_start : proto_start + 3]
    assert "Ouvidoria ANTT (166)" in proto_antt["text"]
    assert "JARI" in proto_ctb["text"]
    assert "14.626/2023" in proto_prio["text"]
