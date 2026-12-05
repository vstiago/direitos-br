"""Interface de linha de comando (Click) para o motor direitos-br."""

from __future__ import annotations

import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import click
from pydantic import BaseModel, ValidationError

from direitos_br.engine import (
    run_abono_salarial,
    run_checkup,
    run_inss_retirement,
    run_pronaf,
    run_seguro_desemprego,
)
from direitos_br.http_app import run_http
from direitos_br.mcp_server import run_stdio
from direitos_br.models import (
    AbonoSalarialInput,
    CheckupReport,
    HouseholdProfile,
    InssProfile,
    PersonProfile,
    PronafProfile,
    SeguroDesempregoInput,
)
from direitos_br.params import list_parameter_versions, load_params
from direitos_br.rules.bolsa_familia import simulate_bolsa_familia_job_transition
from direitos_br.rules.common import format_brl


def _parse_optional_date(raw_date: str | None) -> date | None:
    if raw_date is None:
        return None
    try:
        return date.fromisoformat(raw_date)
    except ValueError as exc:
        raise click.ClickException(
            f"Data inválida '{raw_date}'. Utilize o formato YYYY-MM-DD."
        ) from exc


def _render_report_text(report: CheckupReport) -> str:
    lines: list[str] = [
        f"Check-up direitos-br | Versão: {report.versao_parametros} | "
        f"Data ref.: {report.data_referencia.isoformat()} | "
        f"SM: {format_brl(report.salario_minimo)}",
        f"Composição: {report.total_membros} membro(s) | "
        f"Renda CadÚnico: {format_brl(report.renda_familiar_cadunico)} "
        f"({format_brl(report.renda_per_capita_cadunico)}/pessoa)",
        f"Resumo: {report.total_elegiveis} elegível(is) | "
        f"{report.total_ja_recebidos} já recebido(s) | "
        f"{report.total_pendentes_cadunico} pendência(s) CadÚnico | "
        f"{report.total_via_judicial} via judicial",
        f"Estimativa monetária direta: {format_brl(report.total_mensal_estimado)}/mês "
        f"({format_brl(report.total_anual_estimado)}/ano)",
        "-" * 78,
    ]
    for prog in report.programas:
        valor_str = (
            f" | {format_brl(prog.valor_mensal_estimado)}/mês"
            if prog.valor_mensal_estimado is not None and prog.valor_mensal_estimado > Decimal("0")
            else ""
        )
        lines.append(f"[{prog.status.value.upper()}] {prog.nome}{valor_str}")
        lines.append(f"  {prog.resumo}")
        if prog.pendencias:
            lines.append(f"  Pendências: {'; '.join(prog.pendencias)}")
    lines.append("-" * 78)
    lines.append(report.aviso_legal)
    return "\n".join(lines)


def _demo_cases() -> list[tuple[str, HouseholdProfile, Decimal | None]]:
    caso_1 = HouseholdProfile(
        membros=[
            PersonProfile(idade=31, renda_mensal=Decimal("400.00"), pessoa_que_menstrua=True),
            PersonProfile(
                idade=17,
                estudante_ensino_medio_publico=True,
                modalidade_ensino_medio="regular",
                ano_ensino_medio=3,
            ),
            PersonProfile(idade=4),
            PersonProfile(idade=0, idade_meses=4),
        ],
        cadunico_inscrito=True,
        cadunico_meses_desde_atualizacao=6,
        consumo_energia_kwh_mes=75,
        consumo_agua_m3_mes=12,
    )

    caso_2 = HouseholdProfile(
        membros=[
            PersonProfile(idade=67, renda_mensal=Decimal("0.00")),
            PersonProfile(idade=35, renda_mensal=Decimal("650.00")),
            PersonProfile(idade=10, renda_mensal=Decimal("0.00")),
        ],
        cadunico_inscrito=True,
        cadunico_meses_desde_atualizacao=10,
        recebe_bolsa_familia_atualmente=True,
        bolsa_familia_valor_atual=Decimal("749.00"),
        despesas_medicas_continuas_nao_supridas=Decimal("250.00"),
    )

    caso_3 = HouseholdProfile(
        membros=[
            PersonProfile(
                idade=28,
                pcd=True,
                recebe_bpc=True,
                proposta_emprego_formal_salario=Decimal("1900.00"),
            ),
            PersonProfile(idade=26, renda_mensal=Decimal("0.00")),
            PersonProfile(idade=5),
        ],
        cadunico_inscrito=True,
        cadunico_meses_desde_atualizacao=3,
        recebe_bolsa_familia_atualmente=True,
        bolsa_familia_valor_atual=Decimal("691.00"),
    )

    return [
        (
            "Caso 1 — Mãe + adolescente 3º ano EM + 2 crianças "
            "(Bolsa Família, Pé-de-Meia, Gás e Tarifas)",
            caso_1,
            None,
        ),
        (
            "Caso 2 — Pessoa idosa 67+ com Bolsa Família e gasto médico (BPC trilha dupla)",
            caso_2,
            None,
        ),
        (
            "Caso 3 — PcD titular de BPC com oferta formal de R$ 1.900 + simulação de emprego",
            caso_3,
            Decimal("1900.00"),
        ),
    ]


@click.group()
def main() -> None:
    """CLI determinística e zero-PII para direitos sociais federais do Brasil."""


@main.command()
@click.option(
    "--date",
    "reference_date_str",
    default=None,
    help="Data de referência no formato YYYY-MM-DD (padrão: hoje).",
)
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def demo(reference_date_str: str | None, as_json: bool) -> None:
    """Executa cenários demonstrativos anônimos (zero-PII)."""
    ref_date = _parse_optional_date(reference_date_str)
    try:
        params = load_params(ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    cases = _demo_cases()
    if as_json:
        payload: list[dict[str, object]] = []
        for title, profile, job_salary in cases:
            report_data = run_checkup(profile, reference_date=ref_date).model_dump(mode="json")
            entry: dict[str, object] = {"cenario": title, "checkup": report_data}
            if job_salary is not None:
                sim_data = simulate_bolsa_familia_job_transition(
                    profile=profile,
                    salario_bruto_proposto=job_salary,
                    params=params,
                ).model_dump(mode="json")
                entry["simulacao_emprego"] = sim_data
            payload.append(entry)
        click.echo(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    for idx, (title, profile, job_salary) in enumerate(cases, start=1):
        click.echo(f"\n=== {title} ===")
        report = run_checkup(profile, reference_date=ref_date)
        click.echo(_render_report_text(report))
        if job_salary is not None:
            sim = simulate_bolsa_familia_job_transition(
                profile=profile,
                salario_bruto_proposto=job_salary,
                params=params,
            )
            click.echo(f"[SIMULAÇÃO EMPREGO {format_brl(job_salary)}] {sim.resumo}")
        if idx < len(cases):
            click.echo("")


def _load_json_input[ModelT: BaseModel](input_path: str, model_cls: type[ModelT]) -> ModelT:
    try:
        raw_text = (
            sys.stdin.read() if input_path == "-" else Path(input_path).read_text(encoding="utf-8")
        )
        raw_data = json.loads(raw_text)
        return model_cls.model_validate(raw_data)
    except OSError as exc:
        raise click.ClickException(f"Falha ao ler arquivo '{input_path}': {exc}") from exc
    except json.JSONDecodeError as exc:
        raise click.ClickException(f"JSON inválido: {exc}") from exc
    except (ValidationError, ValueError) as exc:
        raise click.ClickException(f"Erro de validação (zero-PII/esquema): {exc}") from exc


@main.command()
@click.option(
    "--input",
    "input_path",
    required=True,
    help="Caminho do arquivo JSON com HouseholdProfile anônimo (ou '-' para stdin).",
)
@click.option(
    "--date",
    "reference_date_str",
    default=None,
    help="Data de referência no formato YYYY-MM-DD (padrão: hoje).",
)
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def checkup(input_path: str, reference_date_str: str | None, as_json: bool) -> None:
    """Executa o check-up completo a partir de um JSON anônimo (rejeita PII)."""
    ref_date = _parse_optional_date(reference_date_str)
    profile = _load_json_input(input_path, HouseholdProfile)
    try:
        report = run_checkup(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(report.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        click.echo(_render_report_text(report))


@main.command("seguro-desemprego")
@click.option(
    "--input",
    "input_path",
    required=True,
    help="Arquivo JSON com SeguroDesempregoInput anônimo (ou '-' para stdin).",
)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def seguro_desemprego_cmd(
    input_path: str,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Calcula parcelas e valor do Seguro-Desemprego a partir de um JSON anônimo."""
    ref_date = _parse_optional_date(reference_date_str)
    profile = _load_json_input(input_path, SeguroDesempregoInput)
    try:
        res = run_seguro_desemprego(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(f"[{res.status.value.upper()}] Seguro-Desemprego ({res.versao_parametros}{tag})")
        click.echo(res.resumo)
        for passo in res.proximos_passos:
            click.echo(f"  -> {passo}")


@main.command("abono-salarial")
@click.option(
    "--input",
    "input_path",
    required=True,
    help="Arquivo JSON com AbonoSalarialInput anônimo (ou '-' para stdin).",
)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def abono_salarial_cmd(
    input_path: str,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Verifica elegibilidade e valor do Abono Salarial PIS/PASEP."""
    ref_date = _parse_optional_date(reference_date_str)
    profile = _load_json_input(input_path, AbonoSalarialInput)
    try:
        res = run_abono_salarial(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(
            f"[{res.status.value.upper()}] Abono Salarial PIS/PASEP ({res.versao_parametros}{tag})"
        )
        click.echo(res.resumo)
        for pend in res.pendencias:
            click.echo(f"  Pendência: {pend}")


@main.command()
@click.option(
    "--input",
    "input_path",
    required=True,
    help="Arquivo JSON com InssProfile anônimo (ou '-' para stdin).",
)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def inss(input_path: str, reference_date_str: str | None, as_json: bool) -> None:
    """Simula regras de transição e gerais de aposentadoria do INSS."""
    ref_date = _parse_optional_date(reference_date_str)
    profile = _load_json_input(input_path, InssProfile)
    try:
        res = run_inss_retirement(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(f"Simulação INSS ({res.versao_parametros}{tag}) | Pontos: {res.pontos_atuais}")
        click.echo(res.resumo)
        for regra in res.regras:
            estado = "ELEGÍVEL" if regra.elegivel else "PENDENTE"
            rmi_str = f" | RMI: {format_brl(regra.rmi_estimada)}" if regra.rmi_estimada else ""
            click.echo(f"  [{estado}] {regra.nome}{rmi_str}")


@main.command()
@click.option(
    "--input",
    "input_path",
    required=True,
    help="Arquivo JSON com PronafProfile anônimo (ou '-' para stdin).",
)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def pronaf(input_path: str, reference_date_str: str | None, as_json: bool) -> None:
    """Avalia enquadramento e linhas do PRONAF (Plano Safra da Agricultura Familiar)."""
    ref_date = _parse_optional_date(reference_date_str)
    profile = _load_json_input(input_path, PronafProfile)
    try:
        res = run_pronaf(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(f"[{res.status.value.upper()}] PRONAF ({res.versao_parametros}{tag})")
        click.echo(res.resumo)
        for linha in res.linhas_elegiveis:
            click.echo(f"  - {linha.nome} ({linha.taxa_juros_anual}% a.a.)")


@main.command()
@click.option(
    "--date",
    "reference_date_str",
    default=None,
    help="Data de referência no formato YYYY-MM-DD (padrão: hoje).",
)
@click.option("--list", "list_all", is_flag=True, help="Lista todas as versões normativas.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def params(reference_date_str: str | None, list_all: bool, as_json: bool) -> None:
    """Exibe os parâmetros legais vigentes ou lista versões disponíveis."""
    if list_all:
        versions = list_parameter_versions()
        if as_json:
            click.echo(
                json.dumps(
                    [v.model_dump(mode="json") for v in versions],
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return
        for v in versions:
            tag = " [PROVISÓRIO]" if v.provisional else ""
            click.echo(
                f"{v.version}{tag} (vigência >= {v.effective_from.isoformat()}): {v.description}"
            )
        return

    ref_date = _parse_optional_date(reference_date_str)
    try:
        active = load_params(ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(active.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if active.meta.provisional else ""
        click.echo(
            f"Versão ativa: {active.meta.version}{tag} "
            f"(desde {active.meta.effective_from.isoformat()})"
        )
        click.echo(active.meta.description)
        click.echo(
            f"Salário Mínimo: {format_brl(active.salario_minimo.valor)} | "
            f"1/4 SM: {format_brl(active.salario_minimo.um_quarto)} | "
            f"1/2 SM: {format_brl(active.salario_minimo.meio)} | "
            f"Teto INSS: {format_brl(active.inss_aposentadoria.teto)}"
        )
        click.echo(
            f"Bolsa Família: BRC {format_brl(active.bolsa_familia.brc_por_pessoa)} | "
            f"Piso {format_brl(active.bolsa_familia.piso_familiar)} | "
            f"BPI {format_brl(active.bolsa_familia.bpi_menor_7_anos)} | "
            f"BVF {format_brl(active.bolsa_familia.bvf_7_a_17_gestante_nutriz)}"
        )


@main.command()
@click.option(
    "--transport",
    type=click.Choice(["stdio", "http"], case_sensitive=False),
    default="stdio",
    show_default=True,
    help="Transporte do servidor ('stdio' local ou 'http' para Cloud Run/REST+MCP).",
)
@click.option(
    "--host",
    default="127.0.0.1",
    envvar="HOST",
    show_default=True,
    help="Endereço de bind quando --transport=http.",
)
@click.option(
    "--port",
    default=8080,
    type=int,
    envvar="PORT",
    show_default=True,
    help="Porta HTTP quando --transport=http (ou variável PORT).",
)
def serve(transport: str, host: str, port: int) -> None:
    """Inicia o servidor MCP via stdio ou servidor HTTP (Cloud Run + MCP + REST)."""
    if transport.lower() == "http":
        run_http(host=host, port=port)
    else:
        run_stdio()


if __name__ == "__main__":
    main()
