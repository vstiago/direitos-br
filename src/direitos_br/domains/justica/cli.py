"""Subgrupo CLI Click do domínio `justica` (Gratuidade, Defensoria, Juizados e Pensão)."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, cast

import click
from pydantic import BaseModel, ValidationError

from direitos_br.domains.justica.engine import (
    run_gratuidade_acesso,
    run_pensao_alimenticia,
)
from direitos_br.domains.justica.models import (
    GratuidadeAcessoInput,
    PensaoAlimenticiaInput,
)
from direitos_br.domains.justica.params import (
    list_justica_parameter_versions,
    load_justica_params,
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


def _render_justica_text(title: str, result: BaseModel) -> str:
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
        click.echo(_render_justica_text(title, result))


@click.group("justica")
def justica_group() -> None:
    """Acesso à Justiça & Pensão (Gratuidade CPC, DPU/DPE, Juizados e Alimentos)."""


@justica_group.command("params")
@click.option("--date", "reference_date_str", default=None, help="Data normativa (YYYY-MM-DD).")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def justica_params_cmd(reference_date_str: str | None, as_json: bool) -> None:
    """Lista tabelas normativas vigentes e histórico do domínio `justica`."""
    ref_date = _parse_optional_date(reference_date_str)
    try:
        active = load_justica_params(ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    versions = list_justica_parameter_versions()
    if as_json:
        payload = {
            "vigente": active.model_dump(mode="json"),
            "versoes_disponiveis": [v.model_dump(mode="json") for v in versions],
        }
        click.echo(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    sm = active.gratuidade_acesso.salario_minimo
    click.echo(f"Justiça vigente: {active.meta.version} (SM base R$ {sm})")
    for ver in versions:
        flag = " [provisória]" if ver.provisional else ""
        click.echo(f"  - {ver.version} (desde {ver.effective_from.isoformat()}){flag}")


@justica_group.command("gratuidade")
@click.option(
    "--tipo-causa",
    type=click.Choice(
        [
            "civel_consumidor_particular",
            "familia_pensao_guarda",
            "federal_inss_caixa_rfb",
            "saude_sus_federal",
            "saude_sus_estadual_municipal",
            "fazenda_estadual_municipal",
            "trabalhista_clt",
        ]
    ),
    default="civel_consumidor_particular",
    show_default=True,
)
@click.option("--valor-causa", default="15000.00", show_default=True)
@click.option("--renda-familiar", default="2500.00", show_default=True)
@click.option("--gastos-saude", default="0.00", show_default=True)
@click.option("--membros", type=int, default=3, show_default=True)
@click.option("--bf-bpc", is_flag=True, default=False)
@click.option("--idoso-1sm", is_flag=True, default=False)
@click.option("--pericia-complexa", is_flag=True, default=False)
@click.option("--input-json", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--date", "reference_date_str", default=None, help="Data normativa (YYYY-MM-DD).")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def justica_gratuidade_cmd(
    tipo_causa: str,
    valor_causa: str,
    renda_familiar: str,
    gastos_saude: str,
    membros: int,
    bf_bpc: bool,
    idoso_1sm: bool,
    pericia_complexa: bool,
    input_json: Path | None,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia Gratuidade de Justiça (CPC), DPU/DPE e Juizado Especial competente."""
    ref_date = _parse_optional_date(reference_date_str)
    payload: dict[str, Any] = {
        "tipo_causa": tipo_causa,
        "valor_causa": _parse_decimal(valor_causa, label="valor-causa"),
        "renda_familiar_mensal": _parse_decimal(renda_familiar, label="renda-familiar"),
        "gastos_saude_ou_extraordinarios_mensais": _parse_decimal(
            gastos_saude, label="gastos-saude"
        ),
        "membros_familia": membros,
        "recebe_bolsa_familia_ou_bpc": bf_bpc,
        "idoso_renda_ate_1sm": idoso_1sm,
        "demanda_pericia_complexa": pericia_complexa,
    }
    model = _load_or_build_model(input_json, GratuidadeAcessoInput, payload)
    result = run_gratuidade_acesso(model, reference_date=ref_date)
    _emit_result("Gratuidade de Justiça & Juizados", result, as_json=as_json)


@justica_group.command("pensao")
@click.option(
    "--cenario",
    type=click.Choice(
        ["execucao_atraso", "reajuste_anual", "maioridade_exoneracao", "revisao_valor"]
    ),
    default="execucao_atraso",
    show_default=True,
)
@click.option("--titulo-judicial/--acordo-verbal", default=True, show_default=True)
@click.option("--valor-parcela", default="500.00", show_default=True)
@click.option("--parcelas-atrasadas", type=int, default=0, show_default=True)
@click.option("--ganhos-liquidos", default="0.00", show_default=True)
@click.option(
    "--base-reajuste",
    type=click.Choice(["salario_minimo", "percentual_indice"]),
    default="salario_minimo",
    show_default=True,
)
@click.option("--pct-sm", default="30.00", show_default=True)
@click.option("--indice-pct", default="0.00", show_default=True)
@click.option("--idade", type=int, default=10, show_default=True)
@click.option("--estudante", is_flag=True, default=False)
@click.option("--renda-propria", is_flag=True, default=False)
@click.option("--input-json", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--date", "reference_date_str", default=None, help="Data normativa (YYYY-MM-DD).")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def justica_pensao_cmd(
    cenario: str,
    titulo_judicial: bool,
    valor_parcela: str,
    parcelas_atrasadas: int,
    ganhos_liquidos: str,
    base_reajuste: str,
    pct_sm: str,
    indice_pct: str,
    idade: int,
    estudante: bool,
    renda_propria: bool,
    input_json: Path | None,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia Pensão Alimentícia (Execução CPC 528, Reajuste e Súmula 358 STJ)."""
    ref_date = _parse_optional_date(reference_date_str)
    payload: dict[str, Any] = {
        "cenario": cenario,
        "possui_titulo_judicial_ou_acordo_homologado": titulo_judicial,
        "valor_parcela_mensal": _parse_decimal(valor_parcela, label="valor-parcela"),
        "parcelas_atrasadas_total": parcelas_atrasadas,
        "ganhos_liquidos_alimentante": _parse_decimal(ganhos_liquidos, label="ganhos-liquidos"),
        "base_reajuste": base_reajuste,
        "percentual_salario_minimo": _parse_decimal(pct_sm, label="pct-sm"),
        "indice_reajuste_pct": _parse_decimal(indice_pct, label="indice-pct"),
        "idade_alimentando": idade,
        "alimentando_estudante_tecnico_ou_superior": estudante,
        "alimentando_tem_renda_propria_suficiente": renda_propria,
    }
    model = _load_or_build_model(input_json, PensaoAlimenticiaInput, payload)
    result = run_pensao_alimenticia(model, reference_date=ref_date)
    _emit_result("Pensão Alimentícia (Execução, Reajuste e Maioridade)", result, as_json=as_json)


__all__ = ["justica_group"]
