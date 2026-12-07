"""Subgrupo CLI Click do domínio `tributario` (IR Doença Grave, IRPF Anual e Cashback)."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, cast

import click
from pydantic import BaseModel, ValidationError

from direitos_br.domains.tributario.engine import (
    run_cashback_reforma,
    run_ir_doenca_grave,
    run_irpf_anual,
)
from direitos_br.domains.tributario.models import (
    CashbackReformaInput,
    IrDoencaGraveInput,
    IrpfAnualInput,
)
from direitos_br.domains.tributario.params import (
    list_tributario_parameter_versions,
    load_tributario_params,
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


def _render_tributario_text(title: str, result: BaseModel) -> str:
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
        click.echo(_render_tributario_text(title, result))


@click.group("tributario")
def tributario_group() -> None:
    """Direitos Tributários Cidadãos (IR Doença Grave, IRPF Anual e Cashback Reforma)."""


@tributario_group.command("params")
@click.option("--date", "reference_date_str", default=None, help="Data normativa (YYYY-MM-DD).")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def tributario_params_cmd(reference_date_str: str | None, as_json: bool) -> None:
    """Lista tabelas normativas vigentes e histórico do domínio `tributario`."""
    ref_date = _parse_optional_date(reference_date_str)
    try:
        active = load_tributario_params(ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    versions = list_tributario_parameter_versions()
    if as_json:
        payload = {
            "vigente": active.model_dump(mode="json"),
            "versoes_disponiveis": [v.model_dump(mode="json") for v in versions],
        }
        click.echo(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    cbs_flag = "CBS ativa" if active.cashback_reforma.cashback_cbs_ativo else "CBS inicia jan/2027"
    click.echo(f"Tributário vigente: {active.meta.version} (Cashback: {cbs_flag})")
    for ver in versions:
        flag = " [provisória]" if ver.provisional else ""
        click.echo(f"  - {ver.version} (desde {ver.effective_from.isoformat()}){flag}")


@tributario_group.command("ir-doenca-grave")
@click.option("--condicao", default="neoplasia_maligna", show_default=True)
@click.option(
    "--tipo-rendimento",
    type=click.Choice(
        [
            "aposentadoria_inss_rpps",
            "pensao_por_morte",
            "previdencia_privada_complementar",
            "salario_ativa",
            "misto_aposentadoria_e_ativa",
        ]
    ),
    default="aposentadoria_inss_rpps",
    show_default=True,
)
@click.option("--laudo-oficial", is_flag=True, default=False)
@click.option("--sem-laudo-particular", is_flag=True, default=False)
@click.option("--em-remissao", is_flag=True, default=False)
@click.option("--ir-retido-mensal", default="0.00", show_default=True)
@click.option("--meses-retroativos", type=int, default=0, show_default=True)
@click.option("--input-json", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--date", "reference_date_str", default=None, help="Data normativa (YYYY-MM-DD).")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def tributario_ir_doenca_grave_cmd(
    condicao: str,
    tipo_rendimento: str,
    laudo_oficial: bool,
    sem_laudo_particular: bool,
    em_remissao: bool,
    ir_retido_mensal: str,
    meses_retroativos: int,
    input_json: Path | None,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia isenção de IRPF por moléstia grave (Lei nº 7.713/88 + Súmulas 598/627 STJ)."""
    ref_date = _parse_optional_date(reference_date_str)
    payload: dict[str, Any] = {
        "condicao_medica": condicao,
        "tipo_rendimento": tipo_rendimento,
        "possui_laudo_medico_oficial": laudo_oficial,
        "possui_laudo_medico_particular": not sem_laudo_particular,
        "doenca_em_remissao_sem_sintomas": em_remissao,
        "ir_retido_mensal_medio": _parse_decimal(ir_retido_mensal, label="ir-retido-mensal"),
        "meses_desde_diagnostico_com_ir": meses_retroativos,
    }
    model = _load_or_build_model(input_json, IrDoencaGraveInput, payload)
    result = run_ir_doenca_grave(model, reference_date=ref_date)
    _emit_result("Isenção de IRPF por Doença Grave", result, as_json=as_json)


@tributario_group.command("irpf-anual")
@click.option("--rendimentos", default="84000.00", show_default=True)
@click.option("--previdencia-oficial", default="0.00", show_default=True)
@click.option("--dependentes", type=int, default=0, show_default=True)
@click.option("--despesas-medicas", default="0.00", show_default=True)
@click.option("--despesas-educacao", default="0.00", show_default=True)
@click.option("--pessoas-educacao", type=int, default=1, show_default=True)
@click.option("--pgbl", default="0.00", show_default=True)
@click.option("--pensao-judicial", default="0.00", show_default=True)
@click.option("--irrf-retido", default="0.00", show_default=True)
@click.option("--aposentado-65-mais", is_flag=True, default=False)
@click.option("--outros-rendimentos", default="0.00", show_default=True)
@click.option("--input-json", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--date", "reference_date_str", default=None, help="Data normativa (YYYY-MM-DD).")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def tributario_irpf_anual_cmd(
    rendimentos: str,
    previdencia_oficial: str,
    dependentes: int,
    despesas_medicas: str,
    despesas_educacao: str,
    pessoas_educacao: int,
    pgbl: str,
    pensao_judicial: str,
    irrf_retido: str,
    aposentado_65_mais: bool,
    outros_rendimentos: str,
    input_json: Path | None,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Compara Declaração Simplificada x Completa com a redução da Lei nº 15.270/2025."""
    ref_date = _parse_optional_date(reference_date_str)
    payload: dict[str, Any] = {
        "rendimentos_tributaveis_anuais": _parse_decimal(rendimentos, label="rendimentos"),
        "contribuicao_previdencia_oficial": _parse_decimal(
            previdencia_oficial, label="previdencia-oficial"
        ),
        "numero_dependentes": dependentes,
        "despesas_medicas_anuais": _parse_decimal(despesas_medicas, label="despesas-medicas"),
        "despesas_educacao_anuais": _parse_decimal(despesas_educacao, label="despesas-educacao"),
        "qtd_pessoas_educacao": pessoas_educacao,
        "contribuicao_pgbl_anual": _parse_decimal(pgbl, label="pgbl"),
        "pensao_alimenticia_judicial_anual": _parse_decimal(
            pensao_judicial, label="pensao-judicial"
        ),
        "irrf_retido_ou_carne_leao_anual": _parse_decimal(irrf_retido, label="irrf-retido"),
        "aposentado_65_mais": aposentado_65_mais,
        "outros_rendimentos_isentos_ou_exclusivos_anuais": _parse_decimal(
            outros_rendimentos, label="outros-rendimentos"
        ),
    }
    model = _load_or_build_model(input_json, IrpfAnualInput, payload)
    result = run_irpf_anual(model, reference_date=ref_date)
    _emit_result("Comparativo IRPF Anual (Simplificado x Completa)", result, as_json=as_json)


@tributario_group.command("cashback")
@click.option("--cadunico/--sem-cadunico", default=True, show_default=True)
@click.option("--cpf-regular/--cpf-irregular", default=True, show_default=True)
@click.option("--reside-brasil/--exterior", default=True, show_default=True)
@click.option("--renda-familiar", default="1621.00", show_default=True)
@click.option("--membros", type=int, default=3, show_default=True)
@click.option("--energia", default="150.00", show_default=True)
@click.option("--agua", default="90.00", show_default=True)
@click.option("--gas", default="110.00", show_default=True)
@click.option("--telecom", default="80.00", show_default=True)
@click.option("--demais-gastos", default="400.00", show_default=True)
@click.option("--input-json", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--date", "reference_date_str", default=None, help="Data normativa (YYYY-MM-DD).")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def tributario_cashback_cmd(
    cadunico: bool,
    cpf_regular: bool,
    reside_brasil: bool,
    renda_familiar: str,
    membros: int,
    energia: str,
    agua: str,
    gas: str,
    telecom: str,
    demais_gastos: str,
    input_json: Path | None,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Simula Cashback de CBS/IBS da Reforma Tributária (LC nº 214/2025)."""
    ref_date = _parse_optional_date(reference_date_str)
    payload: dict[str, Any] = {
        "inscrito_cadunico": cadunico,
        "cpf_regular": cpf_regular,
        "reside_no_brasil": reside_brasil,
        "renda_familiar_mensal": _parse_decimal(renda_familiar, label="renda-familiar"),
        "membros_familia": membros,
        "gasto_mensal_energia": _parse_decimal(energia, label="energia"),
        "gasto_mensal_agua_esgoto": _parse_decimal(agua, label="agua"),
        "gasto_mensal_gas_botijao_ou_canalizado": _parse_decimal(gas, label="gas"),
        "gasto_mensal_telecom": _parse_decimal(telecom, label="telecom"),
        "gasto_mensal_demais_itens_tributados": _parse_decimal(
            demais_gastos, label="demais-gastos"
        ),
    }
    model = _load_or_build_model(input_json, CashbackReformaInput, payload)
    result = run_cashback_reforma(model, reference_date=ref_date)
    _emit_result("Cashback da Reforma Tributária (LC nº 214/2025)", result, as_json=as_json)


__all__ = ["tributario_group"]
