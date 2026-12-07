"""Interface de linha de comando (Click) para o motor direitos-br."""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

import click
from pydantic import BaseModel, ValidationError

from direitos_br.bot.engine import ChatEngine
from direitos_br.bot.telegram import (
    TELEGRAM_COMMANDS,
    TelegramBotClient,
    TelegramConfig,
    run_telegram_polling,
)
from direitos_br.domains.consumidor.cli import consumidor_group
from direitos_br.domains.financeiro.cli import financeiro_group
from direitos_br.domains.justica.cli import justica_group
from direitos_br.domains.saude.catalog.cli import data_group
from direitos_br.domains.saude.cli import saude_group
from direitos_br.domains.tributario.cli import tributario_group
from direitos_br.engine import (
    run_abono_salarial,
    run_acredita,
    run_adicionais_clt,
    run_checkup,
    run_cnh_social,
    run_comparador_clt_pj,
    run_decimo_terceiro,
    run_distrato_imovel,
    run_empregado_domestico,
    run_ferias,
    run_fgts_saque_aniversario,
    run_incapacidade_temporaria,
    run_inquilinato,
    run_inss_retirement,
    run_isencao_veiculo_pcd,
    run_mcmv,
    run_mei,
    run_move_brasil,
    run_onibus_antt,
    run_paa,
    run_passe_livre_pcd,
    run_pe_de_meia_licenciaturas,
    run_pensao_morte,
    run_prioridades_meia_entrada,
    run_pronaf,
    run_prouni_fies,
    run_reforma_casa_brasil,
    run_rescisao_clt,
    run_salario_liquido,
    run_salario_maternidade,
    run_seguro_defeso,
    run_seguro_desemprego,
    run_transito_ctb,
)
from direitos_br.http_app import run_http
from direitos_br.mcp_server import resolve_domains, run_stdio
from direitos_br.models import (
    AbonoSalarialInput,
    AcreditaInput,
    AdicionaisCltInput,
    CheckupReport,
    CnhSocialInput,
    ComparadorCltPjInput,
    DecimoTerceiroInput,
    DistratoImovelInput,
    EmpregadoDomesticoInput,
    FeriasInput,
    FgtsSaqueAniversarioInput,
    HouseholdProfile,
    IncapacidadeTemporariaInput,
    InquilinatoInput,
    InssProfile,
    IsencaoVeiculoPcdInput,
    McmvInput,
    MeiInput,
    MoveBrasilInput,
    OnibusAnttInput,
    PaaInput,
    PasseLivrePcdInput,
    PeDeMeiaLicenciaturasInput,
    PensaoMorteInput,
    PersonProfile,
    PrioridadesMeiaEntradaInput,
    PronafProfile,
    ProuniFiesInput,
    ReformaCasaBrasilInput,
    RescisaoCltInput,
    SalarioLiquidoInput,
    SalarioMaternidadeInput,
    SeguroDefesoInput,
    SeguroDesempregoInput,
    TransitoCtbInput,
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
    "--input",
    "input_path",
    default=None,
    help="Arquivo JSON com McmvInput anônimo (ou '-' para stdin).",
)
@click.option("--area", type=click.Choice(["urbana", "rural"]), default="urbana", show_default=True)
@click.option(
    "--regiao",
    type=click.Choice(["norte", "nordeste", "centro_oeste", "sudeste", "sul"]),
    default="sudeste",
    show_default=True,
)
@click.option("--renda", "renda_str", default=None, help="Renda familiar bruta mensal em R$.")
@click.option(
    "--imovel", "imovel_str", default="220000.00", show_default=True, help="Valor do imóvel."
)
@click.option(
    "--entrada", "entrada_str", default="20000.00", show_default=True, help="Entrada + FGTS."
)
@click.option("--prazo", default=360, type=int, show_default=True, help="Prazo em meses (12-420).")
@click.option("--cotista", is_flag=True, help="Cotista FGTS há 36+ meses (-0,5 p.p. juros).")
@click.option("--bf-bpc", is_flag=True, help="Recebe Bolsa Família ou BPC (isenção Faixa 1).")
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def mcmv(
    input_path: str | None,
    area: str,
    regiao: str,
    renda_str: str | None,
    imovel_str: str,
    entrada_str: str,
    prazo: int,
    cotista: bool,
    bf_bpc: bool,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Simula enquadramento, subsídio, juros FGTS e parcelas no Minha Casa, Minha Vida."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, McmvInput)
    else:
        if renda_str is None and not bf_bpc:
            raise click.UsageError("Informe --input <arquivo.json> ou --renda <valor>.")
        try:
            payload = {
                "area": area,
                "regiao": regiao,
                "renda_familiar_bruta_mensal": Decimal(renda_str or "0.00"),
                "possui_bolsa_familia_ou_bpc": bf_bpc,
                "cotista_fgts_36_meses": cotista,
                "valor_imovel": Decimal(imovel_str),
                "valor_entrada_e_fgts": Decimal(entrada_str),
                "prazo_meses": prazo,
            }
            profile = McmvInput.model_validate(payload)
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_mcmv(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(
            f"[{res.status.value.upper()}] MCMV — {res.faixa_descricao} "
            f"({res.versao_parametros}{tag})"
        )
        click.echo(res.resumo)
        if res.subsidio_maximo_regiao > Decimal("0.00"):
            click.echo(
                f"  Subsídio FGTS teto na região: até {format_brl(res.subsidio_maximo_regiao)}"
            )
        if res.parcela_price is not None and res.primeira_parcela_sac is not None:
            click.echo(
                f"  Price: {format_brl(res.parcela_price)}/mês | "
                f"1ª SAC: {format_brl(res.primeira_parcela_sac)}/mês | "
                f"Limite 30%: {format_brl(res.parcela_maxima_renda_30)}/mês"
            )
        for alerta in res.alertas:
            click.echo(f"  [ALERTA] {alerta}")


@main.command("salario-liquido")
@click.option(
    "--input",
    "input_path",
    default=None,
    help="Arquivo JSON com SalarioLiquidoInput anônimo (ou '-' para stdin).",
)
@click.option("--bruto", "bruto_str", default=None, help="Salário bruto mensal em R$.")
@click.option(
    "--dependentes",
    default=0,
    type=int,
    show_default=True,
    help="Quantidade de dependentes legais no IRRF.",
)
@click.option(
    "--pensao",
    "pensao_str",
    default="0.00",
    show_default=True,
    help="Pensão alimentícia dedutível (R$/mês).",
)
@click.option(
    "--outras-deducoes",
    "outras_deducoes_str",
    default="0.00",
    show_default=True,
    help="Outras deduções legais admitidas no IRRF (R$/mês).",
)
@click.option(
    "--outros-descontos",
    "outros_descontos_str",
    default="0.00",
    show_default=True,
    help="Outros descontos em folha não dedutíveis do IRRF (R$/mês).",
)
@click.option(
    "--dependentes-sf",
    "dependentes_sf",
    default=0,
    type=int,
    show_default=True,
    help="Filhos ou equiparados até 14 anos ou inválidos para Salário-Família.",
)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def salario_liquido_cmd(
    input_path: str | None,
    bruto_str: str | None,
    dependentes: int,
    pensao_str: str,
    outras_deducoes_str: str,
    outros_descontos_str: str,
    dependentes_sf: int,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Calcula INSS progressivo, IRRF (Lei nº 15.270/2025), FGTS e salário líquido CLT."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, SalarioLiquidoInput)
    else:
        if bruto_str is None:
            raise click.UsageError("Informe --input <arquivo.json> ou --bruto <valor>.")
        try:
            payload = {
                "salario_bruto": Decimal(bruto_str),
                "numero_dependentes": dependentes,
                "pensao_alimenticia": Decimal(pensao_str),
                "outras_deducoes_legais": Decimal(outras_deducoes_str),
                "outros_descontos_folha": Decimal(outros_descontos_str),
                "dependentes_salario_familia": dependentes_sf,
            }
            profile = SalarioLiquidoInput.model_validate(payload)
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_salario_liquido(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(
            f"Salário Líquido CLT ({res.parameter_version}{tag}) | "
            f"Bruto: {format_brl(res.salario_bruto)} -> Líquido: {format_brl(res.salario_liquido)}"
        )
        click.echo(
            f"  INSS: {format_brl(res.inss_descontado)} "
            f"({res.inss_aliquota_efetiva_percentual}%) | "
            f"IRRF: {format_brl(res.irrf_devido)} ({res.irrf_aliquota_efetiva_percentual}%) | "
            f"Redução Lei 15.270: {format_brl(res.reducao_lei_15270_aplicada)} | "
            f"FGTS (8%): {format_brl(res.fgts_deposito_empregador)}"
        )
        if res.salario_familia_elegivel:
            click.echo(
                f"  Salário-Família ({res.salario_familia_cotas} cota(s)): "
                f"+{format_brl(res.salario_familia_valor)}"
            )
        for alerta in res.alerts:
            click.echo(f"  [INFO] {alerta}")


@main.command("rescisao")
@click.option(
    "--input",
    "input_path",
    default=None,
    help="Arquivo JSON com RescisaoCltInput anônimo (ou '-' para stdin).",
)
@click.option("--bruto", "bruto_str", default=None, help="Salário bruto mensal em R$.")
@click.option(
    "--tipo",
    "tipo_rescisao",
    type=click.Choice(
        [
            "sem_justa_causa",
            "pedido_demissao",
            "justa_causa",
            "acordo_mutuo",
            "termino_contrato_prazo",
        ]
    ),
    default="sem_justa_causa",
    show_default=True,
    help="Modalidade do desligamento CLT.",
)
@click.option(
    "--aviso",
    "aviso_previo",
    type=click.Choice(["indenizado", "trabalhado", "dispensado", "nao_cumprido"]),
    default="indenizado",
    show_default=True,
    help="Regime de cumprimento do aviso prévio.",
)
@click.option("--dias", "dias_trabalhados", default=15, type=int, show_default=True)
@click.option("--anos", "anos_empresa", default=2, type=int, show_default=True)
@click.option("--meses-13", "meses_13", default=6, type=int, show_default=True)
@click.option("--ferias-vencidas", "ferias_vencidas", default=0, type=int, show_default=True)
@click.option("--meses-ferias", "meses_ferias", default=6, type=int, show_default=True)
@click.option("--saldo-fgts", "saldo_fgts_str", default="0.00", show_default=True)
@click.option("--dependentes", default=0, type=int, show_default=True)
@click.option("--pensao", "pensao_str", default="0.00", show_default=True)
@click.option("--adiantamento-13", "adiantamento_13_str", default="0.00", show_default=True)
@click.option(
    "--sem-projecao-aviso",
    is_flag=True,
    help="Não projeta aviso prévio indenizado em avos de 13º e férias (OJ 82 TST).",
)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def rescisao_cmd(
    input_path: str | None,
    bruto_str: str | None,
    tipo_rescisao: str,
    aviso_previo: str,
    dias_trabalhados: int,
    anos_empresa: int,
    meses_13: int,
    ferias_vencidas: int,
    meses_ferias: int,
    saldo_fgts_str: str,
    dependentes: int,
    pensao_str: str,
    adiantamento_13_str: str,
    sem_projecao_aviso: bool,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Simula verbas rescisórias CLT, tributos (INSS/IRRF) e multa/saque de FGTS."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, RescisaoCltInput)
    else:
        if bruto_str is None:
            raise click.UsageError("Informe --input <arquivo.json> ou --bruto <valor>.")
        try:
            payload = {
                "salario_bruto": Decimal(bruto_str),
                "tipo_rescisao": tipo_rescisao,
                "aviso_previo": aviso_previo,
                "dias_trabalhados_no_mes": dias_trabalhados,
                "anos_completos_empresa": anos_empresa,
                "meses_trabalhados_no_ano": meses_13,
                "ferias_vencidas_periodos": ferias_vencidas,
                "meses_ferias_proporcionais": meses_ferias,
                "saldo_fgts": Decimal(saldo_fgts_str),
                "numero_dependentes": dependentes,
                "pensao_alimenticia": Decimal(pensao_str),
                "adiantamento_13_recebido": Decimal(adiantamento_13_str),
                "incluir_projecao_aviso_previo": not sem_projecao_aviso,
            }
            profile = RescisaoCltInput.model_validate(payload)
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_rescisao_clt(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(
            f"Rescisão CLT ({res.parameter_version}{tag}) | Tipo: {res.tipo_rescisao} | "
            f"Líquido TRCT: {format_brl(res.liquido_rescisao_trct)} | "
            f"Total c/ FGTS: {format_brl(res.total_geral_com_fgts)}"
        )
        click.echo(
            f"  Proventos TRCT: {format_brl(res.total_proventos_trct)} | "
            f"Descontos TRCT: {format_brl(res.total_descontos_trct)} | "
            f"Multa FGTS ({res.fgts_multa_aliquota_percentual}%): "
            f"{format_brl(res.fgts_multa_rescisoria)} | "
            f"Saque FGTS est.: {format_brl(res.fgts_total_estimado_saque)}"
        )
        for alerta in res.alerts:
            click.echo(f"  [INFO] {alerta}")


@main.command("ferias")
@click.option(
    "--input",
    "input_path",
    default=None,
    help="Arquivo JSON com FeriasInput anônimo (ou '-' para stdin).",
)
@click.option("--bruto", "bruto_str", default=None, help="Salário bruto mensal em R$.")
@click.option("--variaveis", "variaveis_str", default="0.00", show_default=True)
@click.option("--dias-gozo", default=30, type=int, show_default=True)
@click.option("--abono", "dias_abono", default=0, type=int, show_default=True)
@click.option("--adiantar-13", is_flag=True, help="Adianta 50% da 1ª parcela do 13º.")
@click.option("--dependentes", default=0, type=int, show_default=True)
@click.option("--pensao", "pensao_str", default="0.00", show_default=True)
@click.option("--outras-deducoes", "outras_deducoes_str", default="0.00", show_default=True)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def ferias_cmd(
    input_path: str | None,
    bruto_str: str | None,
    variaveis_str: str,
    dias_gozo: int,
    dias_abono: int,
    adiantar_13: bool,
    dependentes: int,
    pensao_str: str,
    outras_deducoes_str: str,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Calcula recibo de férias CLT, abono pecuniário isento, INSS e IRRF 2026."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, FeriasInput)
    else:
        if bruto_str is None:
            raise click.UsageError("Informe --input <arquivo.json> ou --bruto <valor>.")
        try:
            payload = {
                "salario_bruto": Decimal(bruto_str),
                "media_variaveis": Decimal(variaveis_str),
                "dias_gozo": dias_gozo,
                "dias_abono_pecuniario": dias_abono,
                "adiantar_primeira_parcela_13": adiantar_13,
                "numero_dependentes": dependentes,
                "pensao_alimenticia": Decimal(pensao_str),
                "outras_deducoes_legais": Decimal(outras_deducoes_str),
            }
            profile = FeriasInput.model_validate(payload)
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_ferias(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(
            f"Férias CLT ({res.parameter_version}{tag}) | "
            f"Base: {format_brl(res.remuneracao_base)} | Líquido: {format_brl(res.valor_liquido)}"
        )
        click.echo(
            f"  Férias + 1/3: {format_brl(res.base_tributavel)} | "
            f"Abono isento: {format_brl(res.total_abono_isento)} | "
            f"Adianto 13º: {format_brl(res.adiantamento_primeira_parcela_13)} | "
            f"INSS: {format_brl(res.inss_descontado)} | IRRF: {format_brl(res.irrf_devido)}"
        )
        for alerta in res.alerts:
            click.echo(f"  [INFO] {alerta}")


@main.command("decimo-terceiro")
@click.option(
    "--input",
    "input_path",
    default=None,
    help="Arquivo JSON com DecimoTerceiroInput anônimo (ou '-' para stdin).",
)
@click.option("--bruto", "bruto_str", default=None, help="Salário bruto mensal em R$.")
@click.option("--variaveis", "variaveis_str", default="0.00", show_default=True)
@click.option("--meses", default=12, type=int, show_default=True)
@click.option("--dependentes", default=0, type=int, show_default=True)
@click.option("--pensao", "pensao_str", default="0.00", show_default=True)
@click.option("--outras-deducoes", "outras_deducoes_str", default="0.00", show_default=True)
@click.option("--adiantamento", "adiantamento_str", default=None)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def decimo_terceiro_cmd(
    input_path: str | None,
    bruto_str: str | None,
    variaveis_str: str,
    meses: int,
    dependentes: int,
    pensao_str: str,
    outras_deducoes_str: str,
    adiantamento_str: str | None,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Calcula 1ª e 2ª parcelas do 13º salário com tributação exclusiva e Lei 15.270/2025."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, DecimoTerceiroInput)
    else:
        if bruto_str is None:
            raise click.UsageError("Informe --input <arquivo.json> ou --bruto <valor>.")
        try:
            payload: dict[str, object] = {
                "salario_bruto": Decimal(bruto_str),
                "media_variaveis": Decimal(variaveis_str),
                "meses_trabalhados": meses,
                "numero_dependentes": dependentes,
                "pensao_alimenticia": Decimal(pensao_str),
                "outras_deducoes_legais": Decimal(outras_deducoes_str),
            }
            if adiantamento_str is not None:
                payload["adiantamento_ja_recebido"] = Decimal(adiantamento_str)
            profile = DecimoTerceiroInput.model_validate(payload)
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_decimo_terceiro(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(
            f"13º Salário CLT ({res.parameter_version}{tag}) | "
            f"{res.meses_trabalhados}/12 avos | "
            f"Bruto: {format_brl(res.valor_bruto_total)} -> "
            f"Líquido total: {format_brl(res.valor_liquido_total)}"
        )
        click.echo(
            f"  1ª parcela: {format_brl(res.primeira_parcela)} | "
            f"2ª parcela líquida: {format_brl(res.segunda_parcela_liquida)} | "
            f"INSS: {format_brl(res.inss_descontado)} | "
            f"IRRF: {format_brl(res.irrf_devido)} | "
            f"FGTS: {format_brl(res.fgts_total_empregador)}"
        )
        for alerta in res.alerts:
            click.echo(f"  [INFO] {alerta}")


@main.command("mei")
@click.option(
    "--input",
    "input_path",
    default=None,
    help="Arquivo JSON com MeiInput anônimo (ou '-' para stdin).",
)
@click.option(
    "--categoria",
    type=click.Choice(
        [
            "comercio_industria",
            "servicos",
            "comercio_e_servicos",
            "caminhoneiro_icms",
            "caminhoneiro_iss",
            "caminhoneiro_ambos",
        ]
    ),
    default="servicos",
    show_default=True,
)
@click.option("--faturamento", "faturamento_str", default="0.00", show_default=True)
@click.option("--meses", default=12, type=int, show_default=True)
@click.option("--despesas", "despesas_str", default="0.00", show_default=True)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def mei_cmd(
    input_path: str | None,
    categoria: str,
    faturamento_str: str,
    meses: int,
    despesas_str: str,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Calcula DAS-MEI, limite proporcional (2026/2027 LC 238), excesso e IRPF."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, MeiInput)
    else:
        try:
            profile = MeiInput.model_validate(
                {
                    "categoria": categoria,
                    "faturamento_anual_acumulado": Decimal(faturamento_str),
                    "meses_atividade_no_ano": meses,
                    "despesas_comprovadas_anuais": Decimal(despesas_str),
                }
            )
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_mei(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(
            f"MEI ({res.parameter_version}{tag}) | Categoria: {res.categoria} | "
            f"DAS mensal: {format_brl(res.das_mensal_total)} | "
            f"Status: {res.enquadramento_status}"
        )
        click.echo(
            f"  Limite proporcional: {format_brl(res.limite_proporcional)} "
            f"(tolerância +20%: {format_brl(res.limite_tolerancia_20_porcento)}) | "
            f"Isento IRPF: {format_brl(res.parcela_isenta_irpf)} | "
            f"Tributável IRPF: {format_brl(res.parcela_tributavel_irpf)}"
        )
        for alerta in res.alerts:
            click.echo(f"  [INFO] {alerta}")


@main.command("clt-vs-pj")
@click.option(
    "--input",
    "input_path",
    default=None,
    help="Arquivo JSON com ComparadorCltPjInput anônimo (ou '-' para stdin).",
)
@click.option("--clt-bruto", "clt_bruto_str", default=None, help="Salário bruto CLT mensal (R$).")
@click.option("--beneficios-clt", "beneficios_str", default="0.00", show_default=True)
@click.option("--pj-faturamento", "pj_fat_str", default=None, help="Faturamento mensal PJ (R$).")
@click.option(
    "--regime",
    "regime_pj",
    type=click.Choice(["simples_fator_r", "simples_anexo_3", "simples_anexo_5", "mei"]),
    default="simples_fator_r",
    show_default=True,
)
@click.option("--custos-pj", "custos_str", default="300.00", show_default=True)
@click.option("--dependentes", default=0, type=int, show_default=True)
@click.option("--pensao", "pensao_str", default="0.00", show_default=True)
@click.option("--pro-labore", "pro_labore_str", default=None)
@click.option("--sem-fgts", is_flag=True, help="Desconsidera FGTS 8% no comparativo CLT.")
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def clt_vs_pj_cmd(
    input_path: str | None,
    clt_bruto_str: str | None,
    beneficios_str: str,
    pj_fat_str: str | None,
    regime_pj: str,
    custos_str: str,
    dependentes: int,
    pensao_str: str,
    pro_labore_str: str | None,
    sem_fgts: bool,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Compara remuneração líquida equivalente CLT (c/ 13º, férias e FGTS) vs. PJ."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, ComparadorCltPjInput)
    else:
        if clt_bruto_str is None or pj_fat_str is None:
            raise click.UsageError(
                "Informe --input <arquivo.json> ou --clt-bruto e --pj-faturamento."
            )
        try:
            payload: dict[str, object] = {
                "salario_clt_bruto": Decimal(clt_bruto_str),
                "beneficios_clt_mensais": Decimal(beneficios_str),
                "faturamento_pj_mensal": Decimal(pj_fat_str),
                "regime_pj": regime_pj,
                "custos_fixos_pj_mensais": Decimal(custos_str),
                "numero_dependentes": dependentes,
                "pensao_alimenticia": Decimal(pensao_str),
                "incluir_fgts_no_comparativo": not sem_fgts,
            }
            if pro_labore_str is not None:
                payload["pro_labore_mensal"] = Decimal(pro_labore_str)
            profile = ComparadorCltPjInput.model_validate(payload)
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_comparador_clt_pj(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(
            f"Comparador CLT vs PJ ({res.parameter_version}{tag}) | "
            f"Vantagem: {res.regime_mais_vantajoso.upper()} | "
            f"CLT equiv.: {format_brl(res.clt_equivalente_mensal)}/mês | "
            f"PJ líq.: {format_brl(res.pj_liquido_mensal)}/mês"
        )
        click.echo(
            f"  PJ {res.pj_anexo_aplicado} (Fator R {res.pj_fator_r_percentual}%): "
            f"DAS {format_brl(res.pj_das_mensal)} ({res.pj_aliquota_efetiva_das_percentual}%) | "
            f"INSS PL {format_brl(res.pj_inss_pro_labore_mensal)} | "
            f"IRRF PL {format_brl(res.pj_irrf_pro_labore_mensal)} | "
            f"Diferença anual: {format_brl(res.diferenca_anual_pj_menos_clt)}"
        )
        for alerta in res.alerts:
            click.echo(f"  [INFO] {alerta}")


@main.command("incapacidade")
@click.option(
    "--input",
    "input_path",
    default=None,
    help="Arquivo JSON com IncapacidadeTemporariaInput anônimo (ou '-' para stdin).",
)
@click.option("--media", "media_str", default=None, help="Média dos salários de contribuição.")
@click.option("--media-12", "media_12_str", default=None, help="Média dos últimos 12 salários.")
@click.option("--carencia", default=12, type=int, show_default=True)
@click.option("--dias", "dias_afastamento", default=30, type=int, show_default=True)
@click.option(
    "--categoria",
    "categoria_segurado",
    type=click.Choice(
        [
            "empregado_clt",
            "domestico",
            "avulso",
            "contribuinte_individual_mei",
            "facultativo",
            "segurado_especial",
        ]
    ),
    default="empregado_clt",
    show_default=True,
)
@click.option("--acidente", is_flag=True, help="Isento de carência por acidente/doença grave.")
@click.option("--sem-qualidade", is_flag=True, help="Indica perda de qualidade de segurado.")
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def incapacidade_cmd(
    input_path: str | None,
    media_str: str | None,
    media_12_str: str | None,
    carencia: int,
    dias_afastamento: int,
    categoria_segurado: str,
    acidente: bool,
    sem_qualidade: bool,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Calcula Auxílio por Incapacidade Temporária INSS (91% e trava das 12 últimas)."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, IncapacidadeTemporariaInput)
    else:
        if media_str is None:
            raise click.UsageError("Informe --input <arquivo.json> ou --media <valor>.")
        try:
            payload: dict[str, object] = {
                "media_salarios_contribuicao": Decimal(media_str),
                "contribuicoes_carencia_meses": carencia,
                "mantem_qualidade_segurado": not sem_qualidade,
                "acidente_ou_doenca_grave_isenta_carencia": acidente,
                "categoria_segurado": categoria_segurado,
                "dias_afastamento": dias_afastamento,
            }
            if media_12_str is not None:
                payload["media_ultimos_12_salarios"] = Decimal(media_12_str)
            profile = IncapacidadeTemporariaInput.model_validate(payload)
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_incapacidade_temporaria(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        status_txt = "Elegível" if res.elegivel else "Inelegível"
        click.echo(
            f"Auxílio Incapacidade ({res.parameter_version}{tag}) | {status_txt} | "
            f"RMI: {format_brl(res.rmi_mensal)} | "
            f"INSS ({res.dias_pagos_inss}d): {format_brl(res.valor_estimado_inss_periodo)}"
        )
        for motivo in res.motivos_inelegibilidade:
            click.echo(f"  [MOTIVO] {motivo}")
        for alerta in res.alerts:
            click.echo(f"  [INFO] {alerta}")


@main.command("salario-maternidade")
@click.option(
    "--input",
    "input_path",
    default=None,
    help="Arquivo JSON com SalarioMaternidadeInput anônimo (ou '-' para stdin).",
)
@click.option(
    "--categoria",
    "categoria_segurada",
    type=click.Choice(
        [
            "empregada_clt",
            "domestica",
            "avulsa",
            "contribuinte_individual",
            "mei",
            "facultativa",
            "segurada_especial",
            "desempregada_periodo_graca",
        ]
    ),
    default="empregada_clt",
    show_default=True,
)
@click.option(
    "--evento",
    type=click.Choice(["parto", "adocao_guarda", "natimorto", "aborto_nao_criminoso"]),
    default="parto",
    show_default=True,
)
@click.option("--remuneracao", "rem_str", default="1621.00", show_default=True)
@click.option("--contribuicoes", default=12, type=int, show_default=True)
@click.option("--empresa-cidada", is_flag=True, help="Prorrogação 180 dias (CLT).")
@click.option("--sem-qualidade", is_flag=True, help="Sem qualidade de segurada.")
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def salario_maternidade_cmd(
    input_path: str | None,
    categoria_segurada: str,
    evento: str,
    rem_str: str,
    contribuicoes: int,
    empresa_cidada: bool,
    sem_qualidade: bool,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Calcula Salário-Maternidade (120/180 dias, ADI 2.110 MEI/CI e rural)."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, SalarioMaternidadeInput)
    else:
        try:
            profile = SalarioMaternidadeInput.model_validate(
                {
                    "categoria_segurada": categoria_segurada,
                    "evento": evento,
                    "remuneracao_ou_media_mensal": Decimal(rem_str),
                    "contribuicoes_meses": contribuicoes,
                    "mantem_qualidade_segurada": not sem_qualidade,
                    "empresa_cidada": empresa_cidada,
                }
            )
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_salario_maternidade(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        status_txt = "Elegível" if res.elegivel else "Inelegível"
        click.echo(
            f"Salário-Maternidade ({res.parameter_version}{tag}) | {status_txt} | "
            f"{res.duracao_dias}d | RMI: {format_brl(res.rmi_mensal)} | "
            f"Total: {format_brl(res.valor_total_estimado)}"
        )
        for motivo in res.motivos_inelegibilidade:
            click.echo(f"  [MOTIVO] {motivo}")
        for alerta in res.alerts:
            click.echo(f"  [INFO] {alerta}")


@main.command("pensao-morte")
@click.option(
    "--input",
    "input_path",
    default=None,
    help="Arquivo JSON com PensaoMorteInput anônimo (ou '-' para stdin).",
)
@click.option("--base", "base_str", default=None, help="Aposentadoria/base do instituidor (R$).")
@click.option("--dependentes", default=1, type=int, show_default=True)
@click.option("--idade-conjuge", "idade_conjuge", default=None, type=int)
@click.option("--meses-uniao", default=24, type=int, show_default=True)
@click.option("--contribuicoes", default=18, type=int, show_default=True)
@click.option("--pcd-grave", is_flag=True, help="Cota 100% por dependente inválido/PcD grave.")
@click.option("--outra-renda", is_flag=True, help="Permite cota < 1 SM (outra renda formal).")
@click.option("--sem-conjuge", is_flag=True, help="Sem cônjuge/companheiro incluído.")
@click.option("--acidente", is_flag=True, help="Óbito por acidente/doença do trabalho.")
@click.option("--sem-qualidade", is_flag=True, help="Instituidor sem qualidade de segurado.")
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def pensao_morte_cmd(
    input_path: str | None,
    base_str: str | None,
    dependentes: int,
    idade_conjuge: int | None,
    meses_uniao: int,
    contribuicoes: int,
    pcd_grave: bool,
    outra_renda: bool,
    sem_conjuge: bool,
    acidente: bool,
    sem_qualidade: bool,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Calcula Pensão por Morte INSS (cotas EC 103/2019 e duração Portaria 424/2020)."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, PensaoMorteInput)
    else:
        if base_str is None:
            raise click.UsageError("Informe --input <arquivo.json> ou --base <valor>.")
        try:
            profile = PensaoMorteInput.model_validate(
                {
                    "valor_aposentadoria_ou_base_instituidor": Decimal(base_str),
                    "numero_dependentes": dependentes,
                    "existe_dependente_invalido_ou_pcd_grave": pcd_grave,
                    "unica_fonte_renda_formal": not outra_renda,
                    "inclui_conjuge_ou_companheiro": not sem_conjuge,
                    "idade_conjuge_no_obito": idade_conjuge,
                    "meses_casamento_ou_uniao": meses_uniao,
                    "contribuicoes_instituidor_meses": contribuicoes,
                    "obito_acidente_ou_doenca_trabalho": acidente,
                    "mantem_qualidade_segurado_no_obito": not sem_qualidade,
                }
            )
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_pensao_morte(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(
            f"Pensão por Morte ({res.parameter_version}{tag}) | Cota: {res.cota_percentual}% | "
            f"Total: {format_brl(res.valor_mensal_total)}/mês | "
            f"Duração cônjuge: {res.duracao_conjuge_descricao}"
        )
        for motivo in res.motivos_inelegibilidade:
            click.echo(f"  [MOTIVO] {motivo}")
        for alerta in res.alerts:
            click.echo(f"  [INFO] {alerta}")


@main.command("prouni-fies")
@click.option(
    "--input",
    "input_path",
    default=None,
    help="Arquivo JSON com ProuniFiesInput anônimo (ou '-' para stdin).",
)
@click.option("--renda-familiar", "renda_str", default="2000.00", show_default=True)
@click.option("--membros", default=3, type=int, show_default=True)
@click.option("--media-enem", "media_enem_str", default="580.00", show_default=True)
@click.option("--redacao", "redacao_str", default="640.00", show_default=True)
@click.option("--ano-enem", default=2025, type=int, show_default=True)
@click.option("--treineiro", is_flag=True)
@click.option(
    "--perfil-prouni",
    type=click.Choice(
        [
            "escola_publica_integral",
            "particular_bolsa_integral",
            "particular_bolsa_parcial",
            "particular_sem_bolsa",
            "misto_publica_particular",
            "pcd",
            "professor_rede_publica",
        ]
    ),
    default="escola_publica_integral",
    show_default=True,
)
@click.option("--licenciatura", is_flag=True)
@click.option("--diploma-superior", is_flag=True)
@click.option("--cadunico", is_flag=True)
@click.option("--fies-aberto", is_flag=True)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def prouni_fies_cmd(
    input_path: str | None,
    renda_str: str,
    membros: int,
    media_enem_str: str,
    redacao_str: str,
    ano_enem: int,
    treineiro: bool,
    perfil_prouni: str,
    licenciatura: bool,
    diploma_superior: bool,
    cadunico: bool,
    fies_aberto: bool,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia elegibilidade conjunta ao ProUni (100%/50%) e FIES / FIES Social."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, ProuniFiesInput)
    else:
        try:
            profile = ProuniFiesInput.model_validate(
                {
                    "renda_familiar_bruta_mensal": Decimal(renda_str),
                    "numero_membros_familia": membros,
                    "media_enem": Decimal(media_enem_str),
                    "nota_redacao": Decimal(redacao_str),
                    "ano_enem": ano_enem,
                    "participou_como_treineiro": treineiro,
                    "perfil_escolar_prouni": perfil_prouni,
                    "curso_licenciatura_ou_pedagogia": licenciatura,
                    "possui_diploma_superior": diploma_superior,
                    "cadunico_ativo": cadunico,
                    "possui_contrato_fies_em_aberto": fies_aberto,
                }
            )
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_prouni_fies(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(
            f"ProUni & FIES ({res.parameter_version}{tag}) | Renda per capita: "
            f"{format_brl(res.renda_per_capita)} | "
            f"ProUni: {res.prouni_status.value} ({res.prouni_bolsa_percentual}%) | "
            f"FIES: {res.fies_status.value} ({res.fies_modalidade})"
        )
        for motivo in res.prouni_motivos:
            click.echo(f"  [PROUNI] {motivo}")
        for motivo in res.fies_motivos:
            click.echo(f"  [FIES] {motivo}")
        for alerta in res.alerts:
            click.echo(f"  [INFO] {alerta}")


@main.command("pe-de-meia-licenciaturas")
@click.option(
    "--input",
    "input_path",
    default=None,
    help="Arquivo JSON com PeDeMeiaLicenciaturasInput anônimo (ou '-' para stdin).",
)
@click.option("--media-enem", "media_enem_str", default="680.00", show_default=True)
@click.option("--redacao", "redacao_str", default="720.00", show_default=True)
@click.option("--treineiro", is_flag=True)
@click.option(
    "--ingresso",
    type=click.Choice(["sisu", "prouni", "fies", "outro"]),
    default="sisu",
    show_default=True,
)
@click.option("--presencial/--ead", default=True, show_default=True)
@click.option("--duracao-meses", default=48, type=int, show_default=True)
@click.option("--ies-habilitada/--ies-nao-habilitada", default=True, show_default=True)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def pe_de_meia_licenciaturas_cmd(
    input_path: str | None,
    media_enem_str: str,
    redacao_str: str,
    treineiro: bool,
    ingresso: str,
    presencial: bool,
    duracao_meses: int,
    ies_habilitada: bool,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Simula elegibilidade e valores acumulados do Pé-de-Meia Licenciaturas (CAPES)."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, PeDeMeiaLicenciaturasInput)
    else:
        try:
            profile = PeDeMeiaLicenciaturasInput.model_validate(
                {
                    "media_enem": Decimal(media_enem_str),
                    "nota_redacao": Decimal(redacao_str),
                    "participou_como_treineiro": treineiro,
                    "forma_ingresso": ingresso,
                    "curso_licenciatura_presencial": presencial,
                    "duracao_curso_meses": duracao_meses,
                    "instituicao_habilitada_mec": ies_habilitada,
                }
            )
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_pe_de_meia_licenciaturas(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(
            f"Pé-de-Meia Licenciaturas ({res.parameter_version}{tag}) | "
            f"Status: {res.status.value} | Mensal: {format_brl(res.total_mensal)} "
            f"({format_brl(res.bolsa_mensal_saque_livre)} bolsa + "
            f"{format_brl(res.poupanca_mensal_retida)} poupança) | "
            f"Total ({res.meses_beneficio_considerados}m): {format_brl(res.total_acumulado_curso)}"
        )
        for motivo in res.motivos_inelegibilidade:
            click.echo(f"  [MOTIVO] {motivo}")
        for alerta in res.alerts:
            click.echo(f"  [INFO] {alerta}")


@main.command("paa")
@click.option(
    "--input",
    "input_path",
    default=None,
    help="Arquivo JSON com PaaInput anônimo (ou '-' para stdin).",
)
@click.option(
    "--modalidade",
    type=click.Choice(
        [
            "compra_doacao_simultanea",
            "compra_direta",
            "formacao_estoques",
            "paa_leite",
            "compra_institucional",
        ]
    ),
    default="compra_doacao_simultanea",
    show_default=True,
)
@click.option(
    "--perfil",
    type=click.Choice(["unidade_familiar", "organizacao_fornecedora"]),
    default="unidade_familiar",
    show_default=True,
)
@click.option("--caf/--sem-caf", default=True, show_default=True)
@click.option("--dupla-cds", is_flag=True)
@click.option("--emergencial", is_flag=True)
@click.option("--primeira-estoques", is_flag=True)
@click.option("--orgaos", default=1, type=int, show_default=True)
@click.option("--vendido-ano", "vendido_str", default="0.00", show_default=True)
@click.option("--organico", is_flag=True)
@click.option("--mulher", is_flag=True)
@click.option("--jovem", is_flag=True)
@click.option("--indigena-tradicional", is_flag=True)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def paa_cmd(
    input_path: str | None,
    modalidade: str,
    perfil: str,
    caf: bool,
    dupla_cds: bool,
    emergencial: bool,
    primeira_estoques: bool,
    orgaos: int,
    vendido_str: str,
    organico: bool,
    mulher: bool,
    jovem: bool,
    indigena_tradicional: bool,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia modalidades, limites anuais e prioridades do PAA (Agricultura Familiar)."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, PaaInput)
    else:
        try:
            profile = PaaInput.model_validate(
                {
                    "modalidade": modalidade,
                    "perfil_fornecedor": perfil,
                    "possui_caf_ativo": caf,
                    "participacao_dupla_cds": dupla_cds,
                    "situacao_emergencial_ou_especial": emergencial,
                    "primeira_operacao_estoques": primeira_estoques,
                    "numero_orgaos_compradores": orgaos,
                    "valor_ja_vendido_ano": Decimal(vendido_str),
                    "producao_organica_ou_agroecologica": organico,
                    "mulher_agricultora": mulher,
                    "jovem_rural_18_29": jovem,
                    "povo_indigena_ou_comunidade_tradicional": indigena_tradicional,
                }
            )
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_paa(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(
            f"PAA ({res.parameter_version}{tag}) | Status: {res.status.value} | "
            f"Modalidade: {res.modalidade} | Limite: {format_brl(res.limite_anual_aplicavel)} | "
            f"Saldo no ano: {format_brl(res.saldo_disponivel_ano)}"
        )
        for pend in res.pendencias:
            click.echo(f"  [PENDÊNCIA] {pend}")
        for alerta in res.alerts:
            click.echo(f"  [INFO] {alerta}")


@main.command("acredita")
@click.option(
    "--input",
    "input_path",
    default=None,
    help="Arquivo JSON com AcreditaInput anônimo (ou '-' para stdin).",
)
@click.option(
    "--perfil",
    type=click.Choice(["informal_pf", "mei", "microempresa", "epp_ou_maior"]),
    default="mei",
    show_default=True,
)
@click.option("--idade", default=32, type=int, show_default=True)
@click.option("--cadunico", is_flag=True)
@click.option("--bolsa-familia", is_flag=True)
@click.option("--faturamento", "faturamento_str", default="60000.00", show_default=True)
@click.option("--mulher-lideranca", is_flag=True)
@click.option("--selic", "selic_str", default=None)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def acredita_cmd(
    input_path: str | None,
    perfil: str,
    idade: int,
    cadunico: bool,
    bolsa_familia: bool,
    faturamento_str: str,
    mulher_lideranca: bool,
    selic_str: str | None,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Roteia entre Acredita no Primeiro Passo (CadÚnico) e ProCred 360 (MEI/ME)."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, AcreditaInput)
    else:
        try:
            profile = AcreditaInput.model_validate(
                {
                    "perfil_empreendedor": perfil,
                    "idade": idade,
                    "cadunico_ativo": cadunico,
                    "beneficiario_bolsa_familia": bolsa_familia,
                    "faturamento_bruto_anual_anterior": Decimal(faturamento_str),
                    "empresa_liderada_por_mulher": mulher_lideranca,
                    "taxa_selic_referencia_aa_pct": (
                        Decimal(selic_str) if selic_str is not None else None
                    ),
                }
            )
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_acredita(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(
            f"Programa Acredita ({res.parameter_version}{tag}) | Recomendação: "
            f"{res.linha_recomendada} | Primeiro Passo: {res.primeiro_passo_status.value} "
            f"(até {format_brl(res.primeiro_passo_valor_max)}) | "
            f"ProCred 360: {res.procred360_status.value} "
            f"({format_brl(res.procred360_limite_credito_estimado)})"
        )
        click.echo(f"  [AVISO] {res.aviso_analise_bancaria}")


@main.command("move-brasil")
@click.option(
    "--input",
    "input_path",
    default=None,
    help="Arquivo JSON com MoveBrasilInput anônimo (ou '-' para stdin).",
)
@click.option(
    "--modalidade",
    type=click.Choice(["caminhoes_onibus", "aplicativos_taxistas", "entregadores_motoapps"]),
    default="aplicativos_taxistas",
    show_default=True,
)
@click.option(
    "--perfil",
    type=click.Choice(
        [
            "caminhoneiro_autonomo",
            "cooperativado_carga",
            "empresa_transporte",
            "motorista_aplicativo",
            "taxista",
            "cooperativa_taxi",
            "entregador_aplicativo",
            "entregador_clt",
        ]
    ),
    default="motorista_aplicativo",
    show_default=True,
)
@click.option("--mulher", is_flag=True)
@click.option("--meses-atividade", default=12, type=int, show_default=True)
@click.option("--viagens", default=150, type=int, show_default=True)
@click.option("--valor-veiculo", "valor_str", default="100000.00", show_default=True)
@click.option("--novo/--seminovo", default=True, show_default=True)
@click.option("--bike-eletrica", is_flag=True)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def move_brasil_cmd(
    input_path: str | None,
    modalidade: str,
    perfil: str,
    mulher: bool,
    meses_atividade: int,
    viagens: int,
    valor_str: str,
    novo: bool,
    bike_eletrica: bool,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia elegibilidade, condições e checklist documental do Programa Move Brasil."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, MoveBrasilInput)
    else:
        try:
            profile = MoveBrasilInput.model_validate(
                {
                    "modalidade": modalidade,
                    "perfil": perfil,
                    "mulher_condutora": mulher,
                    "meses_atividade_mesma_plataforma_ou_empresa": meses_atividade,
                    "corridas_ou_entregas_periodo": viagens,
                    "valor_veiculo": Decimal(valor_str),
                    "veiculo_novo": novo,
                    "bicicleta_eletrica_ate_1000w": bike_eletrica,
                }
            )
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_move_brasil(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        teto_str = (
            format_brl(res.teto_financiamento_referencia)
            if res.teto_financiamento_referencia is not None
            else "Lista MDIC"
        )
        click.echo(
            f"Move Brasil ({res.parameter_version}{tag}) | Status: {res.status.value} | "
            f"Modalidade: {res.modalidade} | Teto: {teto_str} | "
            f"Prazo: {res.prazo_max_meses}m | Taxa máx.: {res.taxa_juros_max_aa_pct}% a.a."
        )
        click.echo(f"  [AVISO] {res.aviso_analise_bancaria}")


@main.command("reforma-casa-brasil")
@click.option(
    "--input",
    "input_path",
    default=None,
    help="Arquivo JSON com ReformaCasaBrasilInput anônimo (ou '-' para stdin).",
)
@click.option("--renda", "renda_str", default="4500.00", show_default=True)
@click.option("--credito", "credito_str", default="20000.00", show_default=True)
@click.option("--prazo", default=60, type=int, show_default=True)
@click.option("--idade", default=38, type=int, show_default=True)
@click.option(
    "--amortizacao",
    type=click.Choice(["price", "sac"]),
    default="price",
    show_default=True,
)
@click.option(
    "--canal",
    type=click.Choice(["digital_caixa_tem", "agencia_caixa"]),
    default="digital_caixa_tem",
    show_default=True,
)
@click.option("--composicao-renda", is_flag=True)
@click.option("--sem-matricula", is_flag=True)
@click.option("--alugado-terceiros", is_flag=True)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def reforma_casa_brasil_cmd(
    input_path: str | None,
    renda_str: str,
    credito_str: str,
    prazo: int,
    idade: int,
    amortizacao: str,
    canal: str,
    composicao_renda: bool,
    sem_matricula: bool,
    alugado_terceiros: bool,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Simula enquadramento, juros e parcelas Price/SAC do Reforma Casa Brasil."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, ReformaCasaBrasilInput)
    else:
        try:
            profile = ReformaCasaBrasilInput.model_validate(
                {
                    "renda_familiar_bruta_mensal": Decimal(renda_str),
                    "valor_credito_solicitado": Decimal(credito_str),
                    "prazo_meses": prazo,
                    "idade_anos": idade,
                    "sistema_amortizacao": amortizacao,
                    "canal_solicitacao": canal,
                    "composicao_renda_familiar": composicao_renda,
                    "possui_matricula_registro": not sem_matricula,
                    "imovel_alugado_para_terceiros": alugado_terceiros,
                }
            )
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_reforma_casa_brasil(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        parc = (
            format_brl(res.parcela_referencia_sistema)
            if res.parcela_referencia_sistema is not None
            else "N/A"
        )
        taxa = f"{res.taxa_mensal_pct}% a.m." if res.taxa_mensal_pct is not None else "N/A"
        click.echo(
            f"Reforma Casa Brasil ({res.parameter_version}{tag}) | Status: {res.status.value} | "
            f"{res.faixa_descricao} | Taxa: {taxa} | Parcela ({res.sistema_amortizacao}): {parc}"
        )
        click.echo(f"  [AVISO] {res.aviso_analise_bancaria}")


@main.command("fgts-saque-aniversario")
@click.option(
    "--input",
    "input_path",
    default=None,
    help="Arquivo JSON com FgtsSaqueAniversarioInput anônimo (ou '-' para stdin).",
)
@click.option("--saldo", "saldo_str", default="10000.00", show_default=True)
@click.option("--mes-aniversario", default=6, type=int, show_default=True)
@click.option(
    "--modalidade",
    type=click.Choice(["saque_rescisao", "saque_aniversario"]),
    default="saque_aniversario",
    show_default=True,
)
@click.option(
    "--demissao",
    type=click.Choice(["sem_justa_causa", "acordo_mutuo", "pedido_demissao", "justa_causa"]),
    default="sem_justa_causa",
    show_default=True,
)
@click.option("--antecipacao-ativa", is_flag=True)
@click.option("--bloqueado", "bloqueado_str", default="0.00", show_default=True)
@click.option("--dias-adesao", default=120, type=int, show_default=True)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def fgts_saque_aniversario_cmd(
    input_path: str | None,
    saldo_str: str,
    mes_aniversario: int,
    modalidade: str,
    demissao: str,
    antecipacao_ativa: bool,
    bloqueado_str: str,
    dias_adesao: int,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Compara FGTS Saque-Aniversário vs. Saque-Rescisão e calcula retorno de 25 meses."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, FgtsSaqueAniversarioInput)
    else:
        try:
            profile = FgtsSaqueAniversarioInput.model_validate(
                {
                    "saldo_fgts_total": Decimal(saldo_str),
                    "mes_aniversario": mes_aniversario,
                    "modalidade_atual": modalidade,
                    "cenario_demissao": demissao,
                    "possui_antecipacao_ativa": antecipacao_ativa,
                    "valor_bloqueado_antecipacao": Decimal(bloqueado_str),
                    "dias_desde_adesao_saque_aniversario": dias_adesao,
                }
            )
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_fgts_saque_aniversario(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(
            f"FGTS Saque-Aniversário ({res.parameter_version}{tag}) | Cota anual: "
            f"{format_brl(res.valor_saque_aniversario_anual)} | "
            f"Janela: {res.janela_saque_descricao}"
        )
        click.echo(
            f"  Demissão ({res.cenario_demissao}): Rescisão "
            f"{format_brl(res.total_no_saque_rescisao)} vs. Aniversário "
            f"{format_brl(res.total_no_saque_aniversario)} | Retorno 25º mês: "
            f"{res.data_efetivacao_retorno_rescisao.isoformat()}"
        )


@main.command("passe-livre-pcd")
@click.option(
    "--input",
    "input_path",
    type=click.Path(exists=True, dir_okay=False),
    default=None,
    help="JSON de entrada zero-PII (PasseLivrePcdInput).",
)
@click.option("--renda-familiar", "renda_str", default="1400.00", show_default=True)
@click.option("--membros", default=2, type=int, show_default=True)
@click.option(
    "--modal",
    "modal_viagem",
    type=click.Choice(["rodoviario", "ferroviario", "aquaviario"]),
    default="rodoviario",
    show_default=True,
)
@click.option("--cadunico/--sem-cadunico", default=True, show_default=True)
@click.option("--api-inss-1sm/--sem-api-inss", default=False, show_default=True)
@click.option("--registro-pcd/--sem-registro-pcd", default=True, show_default=True)
@click.option("--acompanhante/--sem-acompanhante", default=False, show_default=True)
@click.option("--atestado-cfm/--sem-atestado-cfm", default=False, show_default=True)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def passe_livre_pcd_cmd(
    input_path: str | None,
    renda_str: str,
    membros: int,
    modal_viagem: str,
    cadunico: bool,
    api_inss_1sm: bool,
    registro_pcd: bool,
    acompanhante: bool,
    atestado_cfm: bool,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia Passe Livre Interestadual Digital PcD (Lei nº 8.899/1994 e Portarias 2026)."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        raw = Path(input_path).read_text(encoding="utf-8")
        try:
            profile = PasseLivrePcdInput.model_validate_json(raw)
        except ValidationError as exc:
            raise click.ClickException(f"JSON inválido: {exc}") from exc
    else:
        try:
            profile = PasseLivrePcdInput.model_validate(
                {
                    "renda_familiar_bruta_mensal": Decimal(renda_str),
                    "membros_familia": membros,
                    "modal_viagem": modal_viagem,
                    "cadunico_ativo": cadunico,
                    "consta_api_renda_inss_ate_1sm": api_inss_1sm,
                    "registro_referencia_pcd": registro_pcd,
                    "precisa_acompanhante": acompanhante,
                    "atestado_acompanhante_medico_cfm": atestado_cfm,
                }
            )
        except (InvalidOperation, ValidationError) as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_passe_livre_pcd(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(
            f"Passe Livre Digital PcD ({res.parameter_version}{tag}) | Status: "
            f"{res.status.value} | Per capita: {format_brl(res.renda_per_capita_estimada)} / "
            f"Limite: {format_brl(res.limite_renda_per_capita)}"
        )
        click.echo(
            f"  Modal: {res.modal_viagem} | Análise: até {res.prazo_analise_dias} dias | "
            f"Portal: {res.portal_solicitacao}"
        )


@main.command("isencao-veiculo-pcd")
@click.option(
    "--input",
    "input_path",
    type=click.Path(exists=True, dir_okay=False),
    default=None,
    help="JSON de entrada zero-PII (IsencaoVeiculoPcdInput).",
)
@click.option("--preco", "preco_str", default="140000.00", show_default=True)
@click.option("--adaptacao", "adaptacao_str", default="0.00", show_default=True)
@click.option(
    "--deficiencia",
    "tipo_deficiencia",
    type=click.Choice(
        ["fisica", "visual_total", "visual_monocular", "auditiva", "intelectual_mental", "tea"]
    ),
    default="fisica",
    show_default=True,
)
@click.option("--grau-leve-tea1/--sem-grau-leve", default=False, show_default=True)
@click.option("--financiamento/--a-vista", default=False, show_default=True)
@click.option("--potencia-cv", default=110, type=int, show_default=True)
@click.option("--portas", default=4, type=int, show_default=True)
@click.option("--nacional/--importado", default=True, show_default=True)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def isencao_veiculo_pcd_cmd(
    input_path: str | None,
    preco_str: str,
    adaptacao_str: str,
    tipo_deficiencia: str,
    grau_leve_tea1: bool,
    financiamento: bool,
    potencia_cv: int,
    portas: int,
    nacional: bool,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Simula isenção federal de veículo PcD (IPI / LC nº 214/2025 + IOF) e alerta ICMS UF."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        raw = Path(input_path).read_text(encoding="utf-8")
        try:
            profile = IsencaoVeiculoPcdInput.model_validate_json(raw)
        except ValidationError as exc:
            raise click.ClickException(f"JSON inválido: {exc}") from exc
    else:
        try:
            profile = IsencaoVeiculoPcdInput.model_validate(
                {
                    "preco_publico_veiculo": Decimal(preco_str),
                    "custo_adaptacao_veicular": Decimal(adaptacao_str),
                    "tipo_deficiencia": tipo_deficiencia,
                    "grau_leve_ou_tea_nivel_1": grau_leve_tea1,
                    "financiamento_bancario": financiamento,
                    "potencia_cv": potencia_cv,
                    "numero_portas": portas,
                    "fabricacao_nacional": nacional,
                }
            )
        except (InvalidOperation, ValidationError) as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_isencao_veiculo_pcd(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(
            f"Isenção Veículo PcD ({res.parameter_version}{tag} - {res.regime_federal}) | "
            f"Status: {res.status.value} | Tributo: {res.tributo_federal_principal}"
        )
        click.echo(
            f"  Base federal isenta: {format_brl(res.parcela_base_beneficio_federal_isenta)} | "
            f"IOF: {'sim' if res.elegivel_isencao_iof else 'não'} | "
            f"Ref. ICMS: {res.icms_referencia_enquadramento}"
        )


@main.command("cnh-social")
@click.option(
    "--input",
    "input_path",
    type=click.Path(exists=True, dir_okay=False),
    default=None,
    help="JSON de entrada zero-PII (CnhSocialInput).",
)
@click.option("--idade", default=22, type=int, show_default=True)
@click.option("--renda-familiar", "renda_str", default="1200.00", show_default=True)
@click.option("--membros", default=3, type=int, show_default=True)
@click.option("--cadunico/--sem-cadunico", default=True, show_default=True)
@click.option("--toxicologico-ok/--toxicologico-inapto", default=True, show_default=True)
@click.option("--edital-uf-aberto/--sem-edital-uf", default=False, show_default=True)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def cnh_social_cmd(
    input_path: str | None,
    idade: int,
    renda_str: str,
    membros: int,
    cadunico: bool,
    toxicologico_ok: bool,
    edital_uf_aberto: bool,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia piso federal da CNH Social (Lei nº 15.153/2025) com ressalva de edital Detran."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        raw = Path(input_path).read_text(encoding="utf-8")
        try:
            profile = CnhSocialInput.model_validate_json(raw)
        except ValidationError as exc:
            raise click.ClickException(f"JSON inválido: {exc}") from exc
    else:
        try:
            profile = CnhSocialInput.model_validate(
                {
                    "idade": idade,
                    "renda_familiar_bruta_mensal": Decimal(renda_str),
                    "membros_familia": membros,
                    "cadunico_ativo": cadunico,
                    "apto_exame_toxicologico": toxicologico_ok,
                    "edital_detran_uf_aberto": edital_uf_aberto,
                }
            )
        except (InvalidOperation, ValidationError) as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_cnh_social(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(
            f"CNH Social ({res.parameter_version}{tag}) | Status: {res.status.value} | "
            f"Piso federal: {'atendido' if res.elegivel_criterio_federal_base else 'não atendido'}"
        )
        click.echo(f"  [UF] {res.aviso_execucao_estadual}")


@main.command("seguro-defeso")
@click.option(
    "--input",
    "input_path",
    type=click.Path(exists=True, dir_okay=False),
    default=None,
    help="JSON de entrada zero-PII (SeguroDefesoInput).",
)
@click.option("--rgp-meses", default=18, type=int, show_default=True)
@click.option("--meses-vendas", default=8, type=int, show_default=True)
@click.option("--duracao-meses", default=4, type=int, show_default=True)
@click.option("--cadunico/--sem-cadunico", default=True, show_default=True)
@click.option("--calendario-uf-confirmado/--sem-calendario-uf", default=False, show_default=True)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def seguro_defeso_cmd(
    input_path: str | None,
    rgp_meses: int,
    meses_vendas: int,
    duracao_meses: int,
    cadunico: bool,
    calendario_uf_confirmado: bool,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia Seguro-Defeso ao pescador artesanal (Lei 10.779/2003, 15.265/2025 e 15.399/2026)."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        raw = Path(input_path).read_text(encoding="utf-8")
        try:
            profile = SeguroDefesoInput.model_validate_json(raw)
        except ValidationError as exc:
            raise click.ClickException(f"JSON inválido: {exc}") from exc
    else:
        try:
            profile = SeguroDefesoInput.model_validate(
                {
                    "rgp_ativo_homologado_meses": rgp_meses,
                    "meses_comprovacao_venda_ou_gps_12m": meses_vendas,
                    "meses_duracao_defeso_estimada": duracao_meses,
                    "cadunico_ativo": cadunico,
                    "calendario_defeso_uf_confirmado": calendario_uf_confirmado,
                }
            )
        except (InvalidOperation, ValidationError) as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    try:
        res = run_seguro_defeso(profile, reference_date=ref_date)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        tag = " [PROVISÓRIO]" if res.provisional else ""
        click.echo(
            f"Seguro-Defeso ({res.parameter_version}{tag}) | Status: {res.status.value} | "
            f"Parcela: {format_brl(res.valor_parcela_mensal)} x {res.parcelas_estimadas} = "
            f"{format_brl(res.valor_total_estimado)}"
        )
        click.echo(f"  [REGIONAL] {res.aviso_calendario_regional}")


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
@click.option(
    "--domains",
    default=None,
    envvar="DIREITOS_BR_DOMAINS",
    help="Domínios MCP a expor (ex.: 'social,trabalho' ou 'all'). Padrão: all.",
)
def serve(transport: str, host: str, port: int, domains: str | None) -> None:
    """Inicia o servidor MCP via stdio ou servidor HTTP (Cloud Run + MCP + REST)."""
    try:
        selected = resolve_domains(domains)
    except ValueError as exc:
        raise click.BadParameter(str(exc), param_hint="'--domains'") from exc

    if transport.lower() == "http":
        run_http(host=host, port=port, domains=selected)
    else:
        run_stdio(domains=selected)


@main.group()
def telegram() -> None:
    """Executa e administra o bot zero-PII no Telegram (polling $0/mês ou webhook)."""


@telegram.command("poll")
@click.option(
    "--token",
    envvar="TELEGRAM_BOT_TOKEN",
    required=True,
    help="Token do @BotFather (ou variável TELEGRAM_BOT_TOKEN).",
)
@click.option(
    "--date",
    "reference_date_str",
    default=None,
    help="Data normativa fixa opcional (YYYY-MM-DD).",
)
@click.option(
    "--clear-webhook/--keep-webhook",
    default=True,
    show_default=True,
    help="Remove webhook antigo antes de iniciar getUpdates.",
)
def telegram_poll(
    token: str,
    reference_date_str: str | None,
    clear_webhook: bool,
) -> None:
    """Inicia o bot do Telegram em modo long polling (sem precisar de HTTPS ou servidor público)."""
    ref_date = _parse_optional_date(reference_date_str)
    cfg = TelegramConfig(bot_token=token.strip())
    engine = ChatEngine(reference_date_provider=(lambda: ref_date) if ref_date else None)

    async def _run() -> None:
        async with TelegramBotClient(cfg) as client:
            if clear_webhook:
                await client.delete_webhook(drop_pending_updates=False)
            click.echo("Bot Telegram zero-PII em execução via long polling (Ctrl+C para encerrar).")
            await run_telegram_polling(cfg, engine=engine, client=client)

    try:
        asyncio.run(_run())
    except KeyboardInterrupt:
        click.echo("\nPolling encerrado.")


@telegram.command("set-webhook")
@click.option(
    "--token",
    envvar="TELEGRAM_BOT_TOKEN",
    required=True,
    help="Token do @BotFather (ou variável TELEGRAM_BOT_TOKEN).",
)
@click.option(
    "--url",
    required=True,
    help="URL HTTPS pública completa (ex.: https://<cloud-run>/webhooks/telegram).",
)
@click.option(
    "--secret",
    envvar="TELEGRAM_WEBHOOK_SECRET",
    default=None,
    help="Segredo opcional para X-Telegram-Bot-Api-Secret-Token.",
)
def telegram_set_webhook(token: str, url: str, secret: str | None) -> None:
    """Configura webhook HTTPS e lista de comandos do bot no Telegram."""
    cfg = TelegramConfig(bot_token=token.strip(), webhook_secret=secret)

    async def _run() -> None:
        async with TelegramBotClient(cfg) as client:
            await client.set_my_commands()
            await client.set_webhook(url.strip(), secret_token=secret)

    try:
        asyncio.run(_run())
    except RuntimeError as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(f"Webhook configurado em {url.strip()} e comandos registrados.")


@telegram.command("set-commands")
@click.option(
    "--token",
    envvar="TELEGRAM_BOT_TOKEN",
    required=True,
    help="Token do @BotFather (ou variável TELEGRAM_BOT_TOKEN).",
)
def telegram_set_commands(token: str) -> None:
    """Atualiza apenas a lista de comandos (/) do bot no Telegram sem alterar o webhook."""
    cfg = TelegramConfig(bot_token=token.strip())

    async def _run() -> None:
        async with TelegramBotClient(cfg) as client:
            await client.set_my_commands()

    try:
        asyncio.run(_run())
    except RuntimeError as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(f"{len(TELEGRAM_COMMANDS)} comandos registrados no Telegram.")


@telegram.command("webhook-info")
@click.option(
    "--token",
    envvar="TELEGRAM_BOT_TOKEN",
    required=True,
    help="Token do @BotFather (ou variável TELEGRAM_BOT_TOKEN).",
)
@click.option("--json", "as_json", is_flag=True, help="Exibe resposta em JSON.")
def telegram_webhook_info(token: str, as_json: bool) -> None:
    """Consulta getWebhookInfo do bot no Telegram."""
    cfg = TelegramConfig(bot_token=token.strip())

    async def _run() -> dict[str, object]:
        async with TelegramBotClient(cfg) as client:
            return await client.get_webhook_info()

    try:
        info = asyncio.run(_run())
    except RuntimeError as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps(info, ensure_ascii=False, indent=2))
    else:
        click.echo(f"Webhook URL: {info.get('url') or '(nenhum — pronto para polling)'}")
        click.echo(f"Pendentes: {info.get('pending_update_count', 0)}")


@main.command("inquilinato")
@click.option(
    "--input", "input_path", default=None, help="Arquivo JSON anônimo (ou '-' para stdin)."
)
@click.option(
    "--cenario",
    type=click.Choice(
        [
            "rescisao_multa_proporcional",
            "garantia_caucao",
            "despesas_condominio",
            "prazo_retomada_despejo",
        ]
    ),
    default="rescisao_multa_proporcional",
    show_default=True,
)
@click.option("--aluguel", "aluguel_str", default="2000.00", show_default=True)
@click.option("--prazo-meses", default=30, type=int, show_default=True)
@click.option("--meses-cumpridos", default=10, type=int, show_default=True)
@click.option("--multa-alugueis", default="3.00", show_default=True)
@click.option("--prazo-indeterminado", is_flag=True)
@click.option("--transferencia-empregador", is_flag=True)
@click.option("--garantias", default=1, type=int, show_default=True)
@click.option("--caucao-meses", default="3.00", show_default=True)
@click.option(
    "--tipo-despesa",
    type=click.Choice(
        [
            "extraordinaria_obra_estrutura_fundo_reserva",
            "ordinaria_manutencao_consumo",
            "iptu_sem_previsao_contratual",
            "iptu_previsto_em_contrato",
        ]
    ),
    default="extraordinaria_obra_estrutura_fundo_reserva",
    show_default=True,
)
@click.option("--valor-despesa", default="0.00", show_default=True)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def inquilinato_cmd(
    input_path: str | None,
    cenario: str,
    aluguel_str: str,
    prazo_meses: int,
    meses_cumpridos: int,
    multa_alugueis: str,
    prazo_indeterminado: bool,
    transferencia_empregador: bool,
    garantias: int,
    caucao_meses: str,
    tipo_despesa: str,
    valor_despesa: str,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia multa proporcional, garantias, condomínio e retomada na Lei do Inquilinato."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, InquilinatoInput)
    else:
        try:
            profile = InquilinatoInput.model_validate(
                {
                    "cenario": cenario,
                    "valor_aluguel": Decimal(aluguel_str),
                    "prazo_contrato_meses": prazo_meses,
                    "meses_cumpridos": meses_cumpridos,
                    "multa_contratual_alugueis": Decimal(multa_alugueis),
                    "contrato_prazo_indeterminado": prazo_indeterminado,
                    "transferencia_empregador_com_aviso_30d": transferencia_empregador,
                    "numero_garantias_exigidas": garantias,
                    "caucao_dinheiro_meses": Decimal(caucao_meses),
                    "tipo_despesa": tipo_despesa,
                    "valor_despesa_questionada": Decimal(valor_despesa),
                }
            )
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    res = run_inquilinato(profile, reference_date=ref_date)
    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        click.echo(f"Inquilinato ({res.parameter_version}) | Status: {res.status} | {res.resumo}")


@main.command("distrato-imovel")
@click.option(
    "--input", "input_path", default=None, help="Arquivo JSON anônimo (ou '-' para stdin)."
)
@click.option(
    "--tipo",
    type=click.Choice(["incorporacao_sem_afetacao", "incorporacao_com_afetacao", "loteamento"]),
    default="incorporacao_sem_afetacao",
    show_default=True,
)
@click.option(
    "--motivo",
    type=click.Choice(
        ["desistencia_comprador", "arrependimento_estande_7d", "atraso_obra_construtora"]
    ),
    default="desistencia_comprador",
    show_default=True,
)
@click.option("--valor-contrato", default="400000.00", show_default=True)
@click.option("--valor-pago", default="100000.00", show_default=True)
@click.option("--corretagem", default="0.00", show_default=True)
@click.option("--multa-pct", default="25.00", show_default=True)
@click.option("--dias-atraso", default=0, type=int, show_default=True)
@click.option(
    "--opcao-atraso",
    type=click.Choice(["desfazer_contrato", "manter_contrato_indenizacao"]),
    default="desfazer_contrato",
    show_default=True,
)
@click.option("--fruicao", is_flag=True)
@click.option("--meses-fruicao", default=0, type=int, show_default=True)
@click.option("--revendida", is_flag=True)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def distrato_imovel_cmd(
    input_path: str | None,
    tipo: str,
    motivo: str,
    valor_contrato: str,
    valor_pago: str,
    corretagem: str,
    multa_pct: str,
    dias_atraso: int,
    opcao_atraso: str,
    fruicao: bool,
    meses_fruicao: int,
    revendida: bool,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Simula Distrato Imobiliário (Lei nº 13.786/2018), tolerância 180d e loteamento."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, DistratoImovelInput)
    else:
        try:
            profile = DistratoImovelInput.model_validate(
                {
                    "tipo_empreendimento": tipo,
                    "motivo_rescisao": motivo,
                    "valor_total_contrato": Decimal(valor_contrato),
                    "valor_efetivamente_pago": Decimal(valor_pago),
                    "comissao_corretagem_destacada": Decimal(corretagem),
                    "percentual_multa_contratual": Decimal(multa_pct),
                    "dias_atraso_obra": dias_atraso,
                    "opcao_comprador_atraso": opcao_atraso,
                    "houve_entrega_chaves_fruicao": fruicao,
                    "meses_fruicao": meses_fruicao,
                    "unidade_revendida": revendida,
                }
            )
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    res = run_distrato_imovel(profile, reference_date=ref_date)
    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        click.echo(
            f"Distrato Imóvel ({res.parameter_version}) | Status: {res.status} | {res.resumo}"
        )


@main.command("empregado-domestico")
@click.option(
    "--input", "input_path", default=None, help="Arquivo JSON anônimo (ou '-' para stdin)."
)
@click.option("--salario", default="1621.00", show_default=True)
@click.option("--dias-semana", default=5, type=int, show_default=True)
@click.option("--dependentes-irrf", default=0, type=int, show_default=True)
@click.option("--dependentes-sf", default=0, type=int, show_default=True)
@click.option("--pensao", default="0.00", show_default=True)
@click.option("--vt", is_flag=True)
@click.option("--valor-vt", default="0.00", show_default=True)
@click.option("--sem-provisao", is_flag=True)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def empregado_domestico_cmd(
    input_path: str | None,
    salario: str,
    dias_semana: int,
    dependentes_irrf: int,
    dependentes_sf: int,
    pensao: str,
    vt: bool,
    valor_vt: str,
    sem_provisao: bool,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Calcula Guia DAE mensal do Empregado Doméstico (LC nº 150/2015) e custo total."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, EmpregadoDomesticoInput)
    else:
        try:
            profile = EmpregadoDomesticoInput.model_validate(
                {
                    "salario_bruto": Decimal(salario),
                    "dias_trabalhados_semana": dias_semana,
                    "dependentes_irrf": dependentes_irrf,
                    "dependentes_salario_familia": dependentes_sf,
                    "pensao_alimenticia": Decimal(pensao),
                    "recebe_vale_transporte": vt,
                    "valor_vale_transporte_mensal": Decimal(valor_vt),
                    "incluir_provisao_mensal_ferias_13": not sem_provisao,
                }
            )
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    res = run_empregado_domestico(profile, reference_date=ref_date)
    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        click.echo(
            f"Empregado Doméstico ({res.parameter_version}) | Status: {res.status} | {res.resumo}"
        )


@main.command("adicionais-clt")
@click.option(
    "--input", "input_path", default=None, help="Arquivo JSON anônimo (ou '-' para stdin)."
)
@click.option("--salario", default="2500.00", show_default=True)
@click.option("--divisor", default=220, type=int, show_default=True)
@click.option("--he50", default="0.00", show_default=True)
@click.option("--he100", default="0.00", show_default=True)
@click.option("--horas-noturnas", default="0.00", show_default=True)
@click.option(
    "--regime-noturno",
    type=click.Choice(["urbano_22h_5h", "rural_lavoura_21h_5h", "rural_pecuaria_20h_4h"]),
    default="urbano_22h_5h",
    show_default=True,
)
@click.option(
    "--insalubridade",
    type=click.Choice(["nenhum", "minimo_10", "medio_20", "maximo_40"]),
    default="nenhum",
    show_default=True,
)
@click.option("--periculosidade", is_flag=True)
@click.option("--dias-uteis", default=25, type=int, show_default=True)
@click.option("--domingos-feriados", default=5, type=int, show_default=True)
@click.option(
    "--estabilidade",
    type=click.Choice(
        [
            "nenhuma",
            "gestante",
            "acidente_trabalho_b91",
            "cipa_eleito",
            "dirigente_sindical",
            "pre_aposentadoria_cct",
        ]
    ),
    default="nenhuma",
    show_default=True,
)
@click.option("--meses-estabilidade", default=0, type=int, show_default=True)
@click.option("--date", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Exibe saída em formato JSON.")
def adicionais_clt_cmd(
    input_path: str | None,
    salario: str,
    divisor: int,
    he50: str,
    he100: str,
    horas_noturnas: str,
    regime_noturno: str,
    insalubridade: str,
    periculosidade: bool,
    dias_uteis: int,
    domingos_feriados: int,
    estabilidade: str,
    meses_estabilidade: int,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Calcula horas extras, noturno, risco (Tema 17 TST), DSR e estabilidades CLT."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, AdicionaisCltInput)
    else:
        try:
            profile = AdicionaisCltInput.model_validate(
                {
                    "salario_base": Decimal(salario),
                    "divisor_mensal": divisor,
                    "horas_extras_50": Decimal(he50),
                    "horas_extras_100": Decimal(he100),
                    "horas_noturnas_relogio": Decimal(horas_noturnas),
                    "regime_noturno": regime_noturno,
                    "grau_insalubridade": insalubridade,
                    "exposto_periculosidade": periculosidade,
                    "dias_uteis_mes": dias_uteis,
                    "domingos_feriados_mes": domingos_feriados,
                    "situacao_estabilidade": estabilidade,
                    "meses_restantes_estabilidade": meses_estabilidade,
                }
            )
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    res = run_adicionais_clt(profile, reference_date=ref_date)
    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        click.echo(
            f"Adicionais CLT ({res.parameter_version}) | Status: {res.status} | {res.resumo}"
        )


@main.command("onibus-antt")
@click.option(
    "--input",
    "input_path",
    default=None,
    help="Arquivo JSON anônimo (ou '-' para stdin) com OnibusAnttInput.",
)
@click.option(
    "--cenario",
    type=click.Choice(
        ["gratuidade_desconto", "cancelamento_remarcacao", "atraso_interrupcao", "bagagem"]
    ),
    default="gratuidade_desconto",
)
@click.option("--tarifa", default="180.00", help="Valor da tarifa convencional (R$).")
@click.option(
    "--perfil",
    type=click.Choice(["geral", "idoso_60_mais", "id_jovem", "pcd_passe_livre", "crianca_ate_5"]),
    default="idoso_60_mais",
)
@click.option("--idade", type=int, default=65, help="Idade em anos completos.")
@click.option("--renda", default="1621.00", help="Renda mensal de referencia (R$).")
@click.option("--sem-cadunico", is_flag=True, help="Indica ausencia de CadUnico ativo.")
@click.option("--nao-convencional", is_flag=True, help="Linha nao e servico convencional.")
@click.option(
    "--vagas-gratuitas-esgotadas",
    is_flag=True,
    help="As 2 vagas gratuitas ja foram ocupadas.",
)
@click.option("--horas-antes", default="6.0", help="Antecedencia do pedido antes da partida (h).")
@click.option("--compra-online-7d", is_flag=True, help="Compra online realizada ha ate 7 dias.")
@click.option("--horas-atraso", default="0.0", help="Horas de atraso na partida/viagem.")
@click.option("--pernoite", is_flag=True, help="Viagem inviabilizada no mesmo dia exige pernoite.")
@click.option("--peso-bagageiro", default="20.0", help="Peso da bagagem despachada (kg).")
@click.option("--peso-mao", default="4.0", help="Peso no porta-embrulhos (kg).")
@click.option(
    "--ocorrencia-bagagem",
    type=click.Choice(["nenhuma", "dano_parcial", "dano_integral_extravio"]),
    default="nenhuma",
)
@click.option("--valor-declarado", default="0.00", help="Valor declarado da bagagem (R$).")
@click.option("--equipamento-pcd", is_flag=True, help="Transporta equipamento de locomocao PcD.")
@click.option("--data-referencia", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Emite JSON estruturado.")
def onibus_antt_cmd(
    input_path: str | None,
    cenario: str,
    tarifa: str,
    perfil: str,
    idade: int,
    renda: str,
    sem_cadunico: bool,
    nao_convencional: bool,
    vagas_gratuitas_esgotadas: bool,
    horas_antes: str,
    compra_online_7d: bool,
    horas_atraso: str,
    pernoite: bool,
    peso_bagageiro: str,
    peso_mao: str,
    ocorrencia_bagagem: str,
    valor_declarado: str,
    equipamento_pcd: bool,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia direitos do passageiro rodoviario interestadual (ANTT Res. 6.033/2023)."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, OnibusAnttInput)
    else:
        try:
            profile = OnibusAnttInput.model_validate(
                {
                    "cenario": cenario,
                    "valor_tarifa": Decimal(tarifa),
                    "perfil_passageiro": perfil,
                    "idade_anos": idade,
                    "renda_referencia_mensal": Decimal(renda),
                    "cadunico_ativo": not sem_cadunico,
                    "servico_convencional": not nao_convencional,
                    "vagas_gratuitas_esgotadas": vagas_gratuitas_esgotadas,
                    "horas_antes_embarque": Decimal(horas_antes),
                    "compra_online_ate_7d": compra_online_7d,
                    "horas_atraso": Decimal(horas_atraso),
                    "pernoite_necessario": pernoite,
                    "peso_bagageiro_kg": Decimal(peso_bagageiro),
                    "peso_porta_embrulhos_kg": Decimal(peso_mao),
                    "ocorrencia_bagagem": ocorrencia_bagagem,
                    "valor_bagagem_declarado": Decimal(valor_declarado),
                    "equipamento_locomocao_pcd": equipamento_pcd,
                }
            )
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    res = run_onibus_antt(profile, reference_date=ref_date)
    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        click.echo(
            f"Onibus ANTT ({res.versao_parametros}) | {res.status_enquadramento} | {res.resumo}"
        )


@main.command("transito-ctb")
@click.option(
    "--input",
    "input_path",
    default=None,
    help="Arquivo JSON anônimo (ou '-' para stdin) com TransitoCtbInput.",
)
@click.option(
    "--gravidade",
    type=click.Choice(["leve", "media", "grave", "gravissima"]),
    default="media",
)
@click.option("--multiplicador", type=int, default=1, help="Fator agravante (1,2,3,5,10,20,60).")
@click.option("--autossuspensiva", is_flag=True, help="Infracao autossuspensiva da CNH.")
@click.option("--pontos-12m", type=int, default=12, help="Pontos ja acumulados em 12 meses.")
@click.option("--gravissimas-12m", type=int, default=0, help="Gravissimas anteriores em 12m.")
@click.option("--medias-12m", type=int, default=0, help="Medias anteriores em 12m (PPD).")
@click.option("--ear", is_flag=True, help="CNH possui EAR (Exerce Atividade Remunerada).")
@click.option("--ppd", is_flag=True, help="CNH Provisoria (PPD - 1o ano).")
@click.option("--sem-outras-12m", is_flag=True, help="Nenhuma infracao nos 12m anteriores.")
@click.option("--sem-sne", is_flag=True, help="Condutor nao aderiu ao SNE (CDT).")
@click.option("--orgao-sem-sne", is_flag=True, help="Orgao autuador nao integra o SNE.")
@click.option("--dias-na", type=int, default=15, help="Dias ate expedicao da NA.")
@click.option("--defesa-previa", is_flag=True, help="Houve apresentacao de defesa previa.")
@click.option("--dias-np", type=int, default=None, help="Dias ate expedicao da NP.")
@click.option("--data-referencia", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Emite JSON estruturado.")
def transito_ctb_cmd(
    input_path: str | None,
    gravidade: str,
    multiplicador: int,
    autossuspensiva: bool,
    pontos_12m: int,
    gravissimas_12m: int,
    medias_12m: int,
    ear: bool,
    ppd: bool,
    sem_outras_12m: bool,
    sem_sne: bool,
    orgao_sem_sne: bool,
    dias_na: int,
    defesa_previa: bool,
    dias_np: int | None,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia multa CTB, SNE 40%, teto de pontos CNH 20/30/40, art. 267 e decadencia."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, TransitoCtbInput)
    else:
        try:
            profile = TransitoCtbInput.model_validate(
                {
                    "gravidade_infracao": gravidade,
                    "fator_multiplicador": multiplicador,
                    "infracao_autossuspensiva": autossuspensiva,
                    "pontos_acumulados_12m": pontos_12m,
                    "qtd_gravissimas_12m": gravissimas_12m,
                    "qtd_medias_12m": medias_12m,
                    "exerce_atividade_remunerada_ear": ear,
                    "cnh_provisoria_ppd": ppd,
                    "sem_outras_infracoes_12m": sem_outras_12m,
                    "adesao_sne_cdt": not sem_sne,
                    "orgao_autuador_aderente_sne": not orgao_sem_sne,
                    "dias_expedicao_na": dias_na,
                    "apresentou_defesa_previa": defesa_previa,
                    "dias_expedicao_np": dias_np,
                }
            )
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    res = run_transito_ctb(profile, reference_date=ref_date)
    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        click.echo(f"Transito CTB ({res.versao_parametros}) | {res.resumo}")


@main.command("prioridades-meia-entrada")
@click.option(
    "--input",
    "input_path",
    default=None,
    help="Arquivo JSON anônimo (ou '-' para stdin) com PrioridadesMeiaEntradaInput.",
)
@click.option("--idade", type=int, default=65, help="Idade em anos completos.")
@click.option("--pcd", is_flag=True, help="Pessoa com deficiencia (PcD).")
@click.option("--tea", is_flag=True, help="Pessoa com TEA (autismo).")
@click.option("--gestante", is_flag=True, help="Gestante.")
@click.option("--lactante", is_flag=True, help="Lactante.")
@click.option("--crianca-colo", is_flag=True, help="Acompanhada por crianca de colo.")
@click.option("--obesidade", is_flag=True, help="Pessoa obesa.")
@click.option("--mobilidade-reduzida", is_flag=True, help="Mobilidade reduzida.")
@click.option("--doador-sangue", is_flag=True, help="Doador de sangue com comprovante.")
@click.option("--dias-doacao", type=int, default=30, help="Dias desde a doacao de sangue.")
@click.option("--doenca-grave", is_flag=True, help="Portador de doenca grave (CPC 1.048).")
@click.option("--violencia-domestica", is_flag=True, help="Vitima de violencia domestica.")
@click.option("--estudante-cie", is_flag=True, help="Estudante portador de CIE.")
@click.option("--cadunico", is_flag=True, help="CadUnico ativo (ID Jovem).")
@click.option("--renda-familiar", default="2000.00", help="Renda familiar bruta mensal (R$).")
@click.option("--acompanhante", is_flag=True, help="PcD/TEA necessita de acompanhante.")
@click.option("--ingresso-inteira", default="100.00", help="Valor do ingresso inteiro (R$).")
@click.option("--data-referencia", "reference_date_str", default=None, help="Data YYYY-MM-DD.")
@click.option("--json", "as_json", is_flag=True, help="Emite JSON estruturado.")
def prioridades_meia_entrada_cmd(
    input_path: str | None,
    idade: int,
    pcd: bool,
    tea: bool,
    gestante: bool,
    lactante: bool,
    crianca_colo: bool,
    obesidade: bool,
    mobilidade_reduzida: bool,
    doador_sangue: bool,
    dias_doacao: int,
    doenca_grave: bool,
    violencia_domestica: bool,
    estudante_cie: bool,
    cadunico: bool,
    renda_familiar: str,
    acompanhante: bool,
    ingresso_inteira: str,
    reference_date_str: str | None,
    as_json: bool,
) -> None:
    """Avalia prioridade presencial, superprioridade 80+, meia-entrada e tramitacao (PAPI)."""
    ref_date = _parse_optional_date(reference_date_str)
    if input_path is not None:
        profile = _load_json_input(input_path, PrioridadesMeiaEntradaInput)
    else:
        try:
            profile = PrioridadesMeiaEntradaInput.model_validate(
                {
                    "idade_anos": idade,
                    "pcd": pcd,
                    "tea_autismo": tea,
                    "gestante": gestante,
                    "lactante": lactante,
                    "crianca_de_colo": crianca_colo,
                    "obesidade": obesidade,
                    "mobilidade_reduzida": mobilidade_reduzida,
                    "doador_sangue": doador_sangue,
                    "dias_desde_doacao_sangue": dias_doacao,
                    "doenca_grave_lei_7713": doenca_grave,
                    "vitima_violencia_domestica": violencia_domestica,
                    "estudante_com_cie": estudante_cie,
                    "cadunico_ativo": cadunico,
                    "renda_familiar_mensal": Decimal(renda_familiar),
                    "precisa_acompanhante": acompanhante,
                    "valor_ingresso_inteira": Decimal(ingresso_inteira),
                }
            )
        except Exception as exc:
            raise click.ClickException(f"Entrada inválida: {exc}") from exc

    res = run_prioridades_meia_entrada(profile, reference_date=ref_date)
    if as_json:
        click.echo(json.dumps(res.model_dump(mode="json"), ensure_ascii=False, indent=2))
    else:
        click.echo(f"Prioridades & Meia-Entrada ({res.versao_parametros}) | {res.resumo}")


main.add_command(consumidor_group)
main.add_command(data_group)
main.add_command(financeiro_group)
main.add_command(justica_group)
main.add_command(saude_group)
main.add_command(tributario_group)


if __name__ == "__main__":
    main()
