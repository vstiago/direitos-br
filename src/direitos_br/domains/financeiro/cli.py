"""Subgrupo CLI Click do domínio `financeiro` (Pix MED, Rotativo/Consignado, Dívidas e SPC)."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, cast

import click
from pydantic import BaseModel, ValidationError

from direitos_br.domains.financeiro.engine import (
    run_consultar_instituicao_bcb_rdr,
    run_juros_bancarios,
    run_negativacao_spc_serasa,
    run_pix_med_banco,
    run_rotativo_consignado,
    run_superendividamento,
)
from direitos_br.domains.financeiro.models import (
    ConsultarInstituicaoBcbRdrInput,
    JurosBancariosInput,
    NegativacaoInput,
    PixMedBancoInput,
    RotativoConsignadoInput,
    SuperendividamentoInput,
)
from direitos_br.domains.financeiro.params import (
    list_financeiro_parameter_versions,
    load_financeiro_params,
)


def _parse_optional_date(raw_date: str | None) -> date | None:
    if raw_date is None:
        return None
    try:
        return date.fromisoformat(raw_date)
    except ValueError as exc:
        raise click.ClickException(
            f"Data inválida '{raw_date}'. Utilize o formato YYYY-MM-DD."
        ) from exc


def _parse_decimal(raw_val: str, *, label: str) -> Decimal:
    normalized = raw_val.strip().replace(",", ".")
    try:
        return Decimal(normalized)
    except InvalidOperation as exc:
        raise click.ClickException(f"Valor numérico inválido para {label}: '{raw_val}'.") from exc


def _load_or_build_model[ModelT: BaseModel](
    input_json: Path | None,
    model_cls: type[ModelT],
    payload: dict[str, Any],
) -> ModelT:
    try:
        if input_json is not None:
            raw_text = input_json.read_text(encoding="utf-8")
            parsed = json.loads(raw_text)
            return model_cls.model_validate(parsed)
        return model_cls.model_validate(payload)
    except (OSError, json.JSONDecodeError, ValidationError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc


def _render_financeiro_text(title: str, result: BaseModel) -> str:
    data = result.model_dump(mode="json")
    lines = [
        f"{title} | Versão: {data['versao_parametros']} | Status: {str(data['status']).upper()}",
        str(data["resumo"]),
        "-" * 78,
    ]
    direitos = cast(list[str], data.get("direitos_aplicaveis", []))
    if direitos:
        lines.append("Direitos aplicáveis:")
        for item in direitos:
            lines.append(f"  - {item}")
    prazos = cast(list[dict[str, Any]], data.get("prazos", []))
    if prazos:
        lines.append("Prazos:")
        for p in prazos:
            lines.append(
                f"  - {p['descricao']}: {p['prazo_quantidade']} {p['unidade']} ({p['base_legal']})"
            )
    jec = cast(dict[str, Any], data["juizado_especial"])
    lines.append(f"JEC / Via sugerida: {jec['resumo']}")
    passos = cast(list[dict[str, Any]], data.get("passos_acao", []))
    if passos:
        lines.append("Checklist de ação:")
        for st in passos:
            lines.append(f"  {st['ordem']}. [{st['canal']}] {st['acao']}")
    ressalvas = cast(list[str], data.get("ressalvas", []))
    if ressalvas:
        lines.append("Ressalvas:")
        for note in ressalvas:
            lines.append(f"  * {note}")
    lines.append("-" * 78)
    lines.append(str(data["aviso_legal"]))
    return "\n".join(lines)


def _emit_result(title: str, result: BaseModel, *, as_json: bool) -> None:
    if as_json:
        click.echo(json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        click.echo(_render_financeiro_text(title, result))


@click.group("financeiro")
def financeiro_group() -> None:
    """Direitos Financeiros e Bancários (Pix MED 2.0, Rotativo, Consignado, Dívidas e SPC)."""


@financeiro_group.command("params")
@click.option("--date", "reference_date_str", default=None, help="Data normativa (YYYY-MM-DD).")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def financeiro_params_cmd(reference_date_str: str | None, as_json: bool) -> None:
    """Lista tabelas normativas vigentes e histórico do domínio `financeiro`."""
    ref_date = _parse_optional_date(reference_date_str)
    try:
        active = load_financeiro_params(ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    versions = list_financeiro_parameter_versions()
    if as_json:
        payload = {
            "vigente": active.model_dump(mode="json"),
            "versoes_disponiveis": [v.model_dump(mode="json") for v in versions],
        }
        click.echo(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    med_mode = (
        "MED 2.0 multicamadas" if active.pix_med.rastreamento_multicamadas_ativo else "MED 1º nível"
    )
    click.echo(f"Financeiro vigente: {active.meta.version} ({med_mode})")
    for ver in versions:
        flag = " [provisória]" if ver.provisional else ""
        click.echo(f"  - {ver.version} (desde {ver.effective_from.isoformat()}){flag}")


@financeiro_group.command("pix-med")
@click.option(
    "--tipo",
    type=click.Choice(
        [
            "golpe_pix_vitima",
            "pix_bloqueado_recebedor",
            "fraude_conta_cartao",
            "tarifa_pacote_essencial",
        ]
    ),
    default="golpe_pix_vitima",
    show_default=True,
)
@click.option("--dias-desde-evento", type=int, default=1, show_default=True)
@click.option("--valor-afetado", default="0.00", show_default=True)
@click.option("--contestou-banco", is_flag=True, default=False)
@click.option("--registrou-bo", is_flag=True, default=False)
@click.option("--falha-seguranca-banco", is_flag=True, default=False)
@click.option("--tarifa-pacote-essencial", is_flag=True, default=False)
@click.option("--engano-justificavel", is_flag=True, default=False)
@click.option("--data-evento", default=None, help="Data opcional do evento (YYYY-MM-DD).")
@click.option("--input-json", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--date", "reference_date_str", default=None, help="Data normativa (YYYY-MM-DD).")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def financeiro_pix_med_cmd(
    tipo: str,
    dias_desde_evento: int,
    valor_afetado: str,
    contestou_banco: bool,
    registrou_bo: bool,
    falha_seguranca_banco: bool,
    tarifa_pacote_essencial: bool,
    engano_justificavel: bool,
    data_evento: str | None,
    input_json: Path | None,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia Pix MED 2.0, fraude bancária (Súmula 479 STJ) e Pacote Essencial."""
    ref_date = _parse_optional_date(reference_date_str)
    parsed_event_date = _parse_optional_date(data_evento)
    payload: dict[str, Any] = {
        "tipo_ocorrencia": tipo,
        "dias_desde_evento": dias_desde_evento,
        "valor_afetado": _parse_decimal(valor_afetado, label="valor-afetado"),
        "contestou_no_banco": contestou_banco,
        "registrou_bo": registrou_bo,
        "coacao_ou_falha_seguranca_banco": falha_seguranca_banco,
        "tarifa_cobrada_em_pacote_essencial": tarifa_pacote_essencial,
        "engano_justificavel": engano_justificavel,
        "data_evento": parsed_event_date,
    }
    model = _load_or_build_model(input_json, PixMedBancoInput, payload)
    result = run_pix_med_banco(model, reference_date=ref_date)
    _emit_result("Pix MED & Fraude Bancária", result, as_json=as_json)


@financeiro_group.command("rotativo-consignado")
@click.option(
    "--modalidade",
    type=click.Choice(["rotativo_cartao", "margem_consignavel"]),
    default="rotativo_cartao",
    show_default=True,
)
@click.option("--valor-divida-original", default="0.00", show_default=True)
@click.option("--total-cobrado", default="0.00", show_default=True)
@click.option("--ja-pagou-excesso", is_flag=True, default=False)
@click.option(
    "--perfil",
    type=click.Choice(["inss_aposentado_pensionista", "bpc_loas", "clt_privado"]),
    default="inss_aposentado_pensionista",
    show_default=True,
)
@click.option("--renda-liquida-base", default="0.00", show_default=True)
@click.option("--desconto-emprestimo", default="0.00", show_default=True)
@click.option("--desconto-cartao", default="0.00", show_default=True)
@click.option("--taxa-juros-am", default=None)
@click.option("--desconto-nao-autorizado", is_flag=True, default=False)
@click.option("--dias-concessao-inss", type=int, default=90, show_default=True)
@click.option("--engano-justificavel", is_flag=True, default=False)
@click.option("--input-json", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--date", "reference_date_str", default=None, help="Data normativa (YYYY-MM-DD).")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def financeiro_rotativo_consignado_cmd(
    modalidade: str,
    valor_divida_original: str,
    total_cobrado: str,
    ja_pagou_excesso: bool,
    perfil: str,
    renda_liquida_base: str,
    desconto_emprestimo: str,
    desconto_cartao: str,
    taxa_juros_am: str | None,
    desconto_nao_autorizado: bool,
    dias_concessao_inss: int,
    engano_justificavel: bool,
    input_json: Path | None,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia teto de 100% no rotativo e margem consignável INSS/BPC/CLT."""
    ref_date = _parse_optional_date(reference_date_str)
    payload: dict[str, Any] = {
        "modalidade": modalidade,
        "valor_divida_original": _parse_decimal(
            valor_divida_original, label="valor-divida-original"
        ),
        "total_cobrado_com_juros": _parse_decimal(total_cobrado, label="total-cobrado"),
        "ja_pagou_excesso": ja_pagou_excesso,
        "perfil_consignado": perfil,
        "renda_liquida_base": _parse_decimal(renda_liquida_base, label="renda-liquida-base"),
        "desconto_emprestimo_atual": _parse_decimal(
            desconto_emprestimo, label="desconto-emprestimo"
        ),
        "desconto_cartao_atual": _parse_decimal(desconto_cartao, label="desconto-cartao"),
        "taxa_juros_mensal_cobrada_pct": (
            _parse_decimal(taxa_juros_am, label="taxa-juros-am")
            if taxa_juros_am is not None
            else None
        ),
        "desconto_nao_autorizado": desconto_nao_autorizado,
        "dias_desde_concessao_inss": dias_concessao_inss,
        "engano_justificavel": engano_justificavel,
    }
    model = _load_or_build_model(input_json, RotativoConsignadoInput, payload)
    result = run_rotativo_consignado(model, reference_date=ref_date)
    _emit_result("Rotativo & Consignado", result, as_json=as_json)


@financeiro_group.command("superendividamento")
@click.option("--renda-liquida", default="0.00", show_default=True)
@click.option("--parcelas-consumo", default="0.00", show_default=True)
@click.option("--dividas-excluidas", default="0.00", show_default=True)
@click.option("--total-acumulado", default="0.00", show_default=True)
@click.option("--inclui-consignado", is_flag=True, default=False)
@click.option("--repactuou-ultimos-2a", is_flag=True, default=False)
@click.option("--input-json", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--date", "reference_date_str", default=None, help="Data normativa (YYYY-MM-DD).")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def financeiro_superendividamento_cmd(
    renda_liquida: str,
    parcelas_consumo: str,
    dividas_excluidas: str,
    total_acumulado: str,
    inclui_consignado: bool,
    repactuou_ultimos_2a: bool,
    input_json: Path | None,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia Lei do Superendividamento (Lei nº 14.181/2021) e mínimo existencial."""
    ref_date = _parse_optional_date(reference_date_str)
    payload: dict[str, Any] = {
        "renda_mensal_liquida": _parse_decimal(renda_liquida, label="renda-liquida"),
        "parcelas_dividas_consumo_mensais": _parse_decimal(
            parcelas_consumo, label="parcelas-consumo"
        ),
        "dividas_excluidas_garantia_ou_fiscais": _parse_decimal(
            dividas_excluidas, label="dividas-excluidas"
        ),
        "total_dividas_consumo_acumulado": _parse_decimal(total_acumulado, label="total-acumulado"),
        "inclui_emprestimo_consignado": inclui_consignado,
        "ja_repactuou_nos_ultimos_2_anos": repactuou_ultimos_2a,
    }
    model = _load_or_build_model(input_json, SuperendividamentoInput, payload)
    result = run_superendividamento(model, reference_date=ref_date)
    _emit_result("Superendividamento (Lei 14.181/2021)", result, as_json=as_json)


@financeiro_group.command("negativacao")
@click.option(
    "--tipo",
    type=click.Choice(
        [
            "divida_paga_nao_baixada",
            "sem_notificacao_previa",
            "divida_mais_5_anos",
            "divida_inexistente_fraude",
        ]
    ),
    default="divida_paga_nao_baixada",
    show_default=True,
)
@click.option("--dias-uteis-apos-quitacao", type=int, default=0, show_default=True)
@click.option("--recebeu-notificacao", is_flag=True, default=False)
@click.option("--anos-divida", default="0.0", show_default=True)
@click.option("--outra-negativacao-preexistente", is_flag=True, default=False)
@click.option("--valor-indevido", default="0.00", show_default=True)
@click.option("--ja-pagou", is_flag=True, default=False)
@click.option("--engano-justificavel", is_flag=True, default=False)
@click.option("--input-json", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--date", "reference_date_str", default=None, help="Data normativa (YYYY-MM-DD).")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def financeiro_negativacao_cmd(
    tipo: str,
    dias_uteis_apos_quitacao: int,
    recebeu_notificacao: bool,
    anos_divida: str,
    outra_negativacao_preexistente: bool,
    valor_indevido: str,
    ja_pagou: bool,
    engano_justificavel: bool,
    input_json: Path | None,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia negativação em cadastros restritivos (SPC/Serasa) e Súmulas STJ."""
    ref_date = _parse_optional_date(reference_date_str)
    payload: dict[str, Any] = {
        "tipo_ocorrencia": tipo,
        "dias_uteis_apos_quitacao": dias_uteis_apos_quitacao,
        "recebeu_notificacao_previa": recebeu_notificacao,
        "anos_desde_vencimento_divida": _parse_decimal(anos_divida, label="anos-divida"),
        "outra_negativacao_legitima_preexistente": outra_negativacao_preexistente,
        "valor_cobrado_ou_pago_indevido": _parse_decimal(valor_indevido, label="valor-indevido"),
        "ja_pagou_valor_indevido": ja_pagou,
        "engano_justificavel": engano_justificavel,
    }
    model = _load_or_build_model(input_json, NegativacaoInput, payload)
    result = run_negativacao_spc_serasa(model, reference_date=ref_date)
    _emit_result("Negativação Indevida (SPC/Serasa)", result, as_json=as_json)


@financeiro_group.command("juros-bancarios")
@click.option(
    "--modalidade",
    type=click.Choice(
        [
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
        ]
    ),
    default="veiculos_pf",
    show_default=True,
)
@click.option(
    "--data-contratacao",
    "data_contratacao_str",
    default="2026-06-15",
    show_default=True,
    help="Data aproximada de contratação (YYYY-MM-DD).",
)
@click.option(
    "--tipo-taxa",
    type=click.Choice(["juros_remuneratorios", "cet", "estimada_pela_parcela"]),
    default="juros_remuneratorios",
    show_default=True,
)
@click.option("--taxa", default=None, help="Taxa informada (% a.m. ou % a.a.).")
@click.option(
    "--periodicidade",
    type=click.Choice(["mensal", "anual"]),
    default="mensal",
    show_default=True,
)
@click.option("--taxa-anual-contrato", default=None, help="Taxa anual na CCB (Súmula 541 STJ).")
@click.option("--valor-financiado", default="0.00", show_default=True)
@click.option("--parcelas", type=int, default=0, show_default=True)
@click.option("--parcelas-pagas", type=int, default=0, show_default=True)
@click.option("--parcela-real", default=None, help="Parcela real cobrada no boleto (R$).")
@click.option("--dias-primeira-parcela", type=int, default=30, show_default=True)
@click.option("--sem-taxa-expressa", is_flag=True, default=False, help="Súmula 530 STJ.")
@click.option("--taxa-bcb-manual", default=None, help="Taxa média BCB manual (% a.m.).")
@click.option(
    "--data-dir",
    "data_dir",
    type=click.Path(file_okay=False, path_type=Path),
    default=None,
    help="Diretório opcional do catálogo offline BCB.",
)
@click.option("--input-json", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--date", "reference_date_str", default=None, help="Data normativa (YYYY-MM-DD).")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def financeiro_juros_bancarios_cmd(
    modalidade: str,
    data_contratacao_str: str,
    tipo_taxa: str,
    taxa: str | None,
    periodicidade: str,
    taxa_anual_contrato: str | None,
    valor_financiado: str,
    parcelas: int,
    parcelas_pagas: int,
    parcela_real: str | None,
    dias_primeira_parcela: int,
    sem_taxa_expressa: bool,
    taxa_bcb_manual: str | None,
    data_dir: Path | None,
    input_json: Path | None,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Audita taxa de juros PF vs. média BCB SGS na contratação (Tema 27 STJ)."""
    ref_date = _parse_optional_date(reference_date_str)
    data_contr = _parse_optional_date(data_contratacao_str)
    if data_contr is None:
        raise click.ClickException("Informe --data-contratacao válida (YYYY-MM-DD).")
    payload: dict[str, Any] = {
        "modalidade": modalidade,
        "data_contratacao": data_contr.isoformat(),
        "tipo_taxa_informada": tipo_taxa,
        "taxa_informada_pct": _parse_decimal(taxa, label="taxa") if taxa is not None else None,
        "periodicidade_taxa": periodicidade,
        "taxa_anual_contrato_pct": (
            _parse_decimal(taxa_anual_contrato, label="taxa-anual-contrato")
            if taxa_anual_contrato is not None
            else None
        ),
        "valor_financiado": _parse_decimal(valor_financiado, label="valor-financiado"),
        "numero_parcelas": parcelas,
        "parcelas_pagas": parcelas_pagas,
        "parcela_real_contrato": (
            _parse_decimal(parcela_real, label="parcela-real") if parcela_real is not None else None
        ),
        "dias_ate_primeira_parcela": dias_primeira_parcela,
        "contrato_sem_taxa_expressa": sem_taxa_expressa,
        "taxa_media_bcb_manual_am_pct": (
            _parse_decimal(taxa_bcb_manual, label="taxa-bcb-manual")
            if taxa_bcb_manual is not None
            else None
        ),
    }
    model = _load_or_build_model(input_json, JurosBancariosInput, payload)
    result = run_juros_bancarios(model, reference_date=ref_date, data_dir=data_dir)
    _emit_result("Auditoria de Juros Bancários (BCB SGS / Tema 27 STJ)", result, as_json=as_json)


@financeiro_group.command("bcb-rdr")
@click.option("--consulta", required=True, help="Nome, apelido ou CNPJ8 da instituição financeira.")
@click.option(
    "--porte",
    type=click.Choice(["todos", "top15", "demais"]),
    default="todos",
    show_default=True,
)
@click.option("--limite", type=int, default=10, show_default=True)
@click.option(
    "--data-dir",
    "data_dir",
    type=click.Path(file_okay=False, path_type=Path),
    default=None,
    help="Diretório opcional do catálogo offline BCB.",
)
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def financeiro_bcb_rdr_cmd(
    consulta: str,
    porte: str,
    limite: int,
    data_dir: Path | None,
    as_json: bool,
) -> None:
    """Consulta indicadores regulatórios trimestrais offline do BCB RDR (licença ODbL)."""
    try:
        model = ConsultarInstituicaoBcbRdrInput.model_validate(
            {"consulta": consulta, "porte": porte, "limite": limite}
        )
    except (ValidationError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc
    result = run_consultar_instituicao_bcb_rdr(model, data_dir=data_dir)
    if as_json:
        click.echo(json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2))
        return
    lines = [
        f"BCB RDR — Ranking de Reclamações | Referência: {result.trimestre_referencia or 'N/D'}",
        result.resumo,
        "-" * 78,
    ]
    for item in result.resultados:
        idx_str = f"{item.indice_reclamacoes}" if item.indice_reclamacoes is not None else "N/D"
        lines.append(
            f"  - {item.nome} [{item.porte}] | Índice: {idx_str} / 1M clientes | "
            f"Procedentes: {item.reg_procedentes} | Total: {item.total_reclamacoes} | "
            f"Clientes CCS+SCR: {item.clientes_ccs_scr:,}".replace(",", ".")
        )
    if result.resultados_consumidor_gov:
        lines.append("-" * 78)
        lines.append(
            "Consumidor.gov.br (Senacon/MJSP — últimos "
            f"{result.consumidor_gov_periodo_dias or 365} dias, adesão voluntária):"
        )
        for cg in result.resultados_consumidor_gov:
            sol = f"{cg.indice_solucao_pct}%" if cg.indice_solucao_pct is not None else "N/D"
            sat = f"{cg.indice_satisfacao}" if cg.indice_satisfacao is not None else "N/D"
            prz = (
                f"{cg.prazo_medio_resposta_dias}d"
                if cg.prazo_medio_resposta_dias is not None
                else "N/D"
            )
            rsp = (
                f"{cg.reclamacoes_respondidas_pct}%"
                if cg.reclamacoes_respondidas_pct is not None
                else "N/D"
            )
            lines.append(
                f"  - {cg.nome_fantasia} | Solução: {sol} | Satisfação: {sat}/5 | "
                f"Prazo: {prz} | Respondidas: {rsp}"
            )
        lines.append(result.aviso_metodologico_consumidor_gov)
    lines.append("-" * 78)
    lines.append(f"Canais: {result.orientacao_canais}")
    lines.append(result.aviso_nao_comercial)
    click.echo("\n".join(lines))


__all__ = ["financeiro_group"]
